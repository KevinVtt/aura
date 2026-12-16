package com.project.aura.services;

import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.mail.MailException;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.stereotype.Service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.project.aura.exception.ApiException;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class MailService {

    static final String BREVO_URL = "https://api.brevo.com/v3/smtp/email";

    private final JavaMailSender mailSender;

    @Value("${aura.mail.from}")
    private String from;

    @Value("${aura.login-url}")
    private String loginUrl;

    // Render free bloquea los puertos SMTP (25, 465 y 587): ahi el correo se
    // manda por la API HTTP de Brevo (gratis, 300 por dia). Vacio = SMTP.
    @Value("${aura.mail.brevo-api-key:}")
    private String brevoApiKey = "";

    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(10))
        .build();

    public void enviarAprobado(String destino, String nombre) {
        String asunto = "Tu acceso a Aura fue aprobado";
        String texto =
            "Hola " + nombre + ",\n\n" +
            "Tu acceso a Aura ya está aprobado.\n\n" +
            "Entrá en " + loginUrl + " con «Continuar con Google» usando esta misma cuenta: " + destino + "\n";

        if (brevoApiKey != null && !brevoApiKey.isBlank()) {
            enviarPorBrevo(destino, nombre, asunto, texto);
            return;
        }

        SimpleMailMessage mensaje = new SimpleMailMessage();
        mensaje.setFrom("Aura <" + from + ">");
        mensaje.setTo(destino);
        mensaje.setSubject(asunto);
        mensaje.setText(texto);
        try {
            mailSender.send(mensaje);
        } catch (MailException e) {
            throw errorDeEnvio();
        }
    }

    private void enviarPorBrevo(String destino, String nombre, String asunto, String texto) {
        try {
            String cuerpo = new ObjectMapper().writeValueAsString(Map.of(
                "sender", Map.of("name", "Aura", "email", from),
                "to", List.of(Map.of("email", destino, "name", nombre)),
                "subject", asunto,
                "textContent", texto));
            HttpRequest pedido = HttpRequest.newBuilder(URI.create(BREVO_URL))
                .timeout(Duration.ofSeconds(15))
                .header("api-key", brevoApiKey)
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(cuerpo))
                .build();
            HttpResponse<String> respuesta = http.send(pedido, HttpResponse.BodyHandlers.ofString());
            if (respuesta.statusCode() / 100 != 2) {
                throw errorDeEnvio();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw errorDeEnvio();
        } catch (java.io.IOException e) {
            throw errorDeEnvio();
        }
    }

    private ApiException errorDeEnvio() {
        return new ApiException(HttpStatus.BAD_GATEWAY,
            "No se pudo enviar el correo. Usá «Reenviar aviso» para intentar de nuevo.");
    }
}
