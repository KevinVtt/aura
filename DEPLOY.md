# Deploy gratis de AURA

| Parte | Dónde | Plan |
|-------|-------|------|
| frontend (React + Vite) | Vercel | Hobby (gratis) |
| backend (Spring Boot) | Render | Free (512 MB) |
| ia (FastAPI) | Render | Free (512 MB) |
| base de datos | Neon (PostgreSQL + pgvector) | Free |
| respuestas del chat | Groq | gratis |
| embeddings (búsqueda) | Gemini `gemini-embedding-001` | gratis |
| correo de aviso | Brevo (API HTTP) | gratis, 300 por día |

## Qué cambió para que entre gratis

- **Sin Ollama en la nube.** Los embeddings se piden a la API de Gemini (`EMBED_API_KEY`). No se carga ningún modelo en memoria: la IA usa unos 95 MB de RAM.
- **Documentos e historial en Neon.** En Render free el disco se borra cada vez que el servicio se duerme (a los 15 minutos sin uso) o se redeploya. Con ChromaDB y SQLite en disco, los documentos subidos se perdían. Con `DATABASE_URL`, la IA guarda los fragmentos en la tabla `ia_chunk` (pgvector) y el historial en `ia_historial`, en la misma base del backend. Las crea sola.
- **Backend sin `application.properties` en el repo.** El Dockerfile usa `application.properties.example`, que solo lee variables de entorno. Escucha en `$PORT`, con heap de 300 MB (mide unos 270 MB de RAM).
- **Correo.** Render free bloquea los puertos SMTP. Con `BREVO_API_KEY` el aviso de alta sale por la API de Brevo. Sin ella usa SMTP, ahora con timeout de 10 s para que no se cuelgue.
- En local todo sigue igual: sin `DATABASE_URL` ni `EMBED_API_KEY` usa ChromaDB + Ollama (`pip install -r requirements-local.txt`).

## Pasos, en este orden

Cada plataforma tiene su tabla (clave y valor) y abajo el mismo contenido en formato `.env`. Render y Vercel aceptan pegar ese bloque entero: en Render, **Environment → Add from .env**; en Vercel, pegarlo en el primer campo **Key** de **Environment Variables**. Reemplazá lo que está entre `< >`.

### 1. Neon (base de datos)

1. https://console.neon.tech → **New Project** → nombre `aura`, región **AWS US East (Ohio)** (la misma que Render Ohio, así las consultas son más rápidas).
2. En **Connect**, dejar marcada la opción **Connection pooling** y copiar la cadena. Se ve así:
   `postgresql://neondb_owner:CLAVE@ep-xxxx-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require`
3. De esa cadena salen estos valores (Neon no lleva variables, solo hay que copiarlos):

| Dato | De dónde sale | Ejemplo |
|------|---------------|---------|
| `HOST` | lo que está entre `@` y `/` | `ep-xxxx-pooler.us-east-2.aws.neon.tech` |
| `USUARIO` | lo que está entre `//` y `:` | `neondb_owner` |
| `CLAVE` | lo que está entre `:` y `@` | `npg_...` |
| `BASE` | lo que está entre `/` y `?` | `neondb` |

Las tablas se crean solas: las del backend al arrancar, y `ia_chunk` / `ia_historial` (con la extensión `vector`) la primera vez que la IA se conecta.

### 2. Claves gratis

| Para | Dónde se saca | Variable |
|------|---------------|----------|
| Respuestas del chat | https://console.groq.com/keys | `GROQ_API_KEY` |
| Embeddings | https://aistudio.google.com/apikey (sirve la misma de MailAutomation) | `EMBED_API_KEY` |
| Correo de aviso | https://app.brevo.com → SMTP & API → API Keys. Antes verificar el remitente en Senders | `BREVO_API_KEY` |
| Login con Google | Google Cloud Console → Credenciales → ID de cliente OAuth (el que ya usás en local) | `GOOGLE_CLIENT_ID` |

### 3. Render: servicio de IA

https://dashboard.render.com → **New → Blueprint** → elegir el repo `aura` y la rama. Render lee `render.yaml` y crea `aura-ia` y `aura-backend` en el plan Free. Si preferís crearlos a mano: **New → Web Service**, Language **Docker**, Root Directory `aura_chatbot`, Instance Type **Free**.

Servicio `aura-ia`:

| Clave | Valor |
|-------|-------|
| `GROQ_API_KEY` | `<clave de Groq>` |
| `EMBED_API_KEY` | `<clave de Gemini>` |
| `DATABASE_URL` | `postgresql://<USUARIO>:<CLAVE>@<HOST>/<BASE>?sslmode=require` (la cadena de Neon tal cual) |
| `IA_TOKEN` | lo genera el Blueprint. A mano: un texto largo al azar |

```env
GROQ_API_KEY=<clave de Groq>
EMBED_API_KEY=<clave de Gemini>
DATABASE_URL=postgresql://<USUARIO>:<CLAVE>@<HOST>/<BASE>?sslmode=require
IA_TOKEN=<texto largo al azar>
```

Cuando termine el deploy, copiá su URL de arriba a la izquierda (por ejemplo `https://aura-ia.onrender.com`). Abrirla tiene que mostrar `{"estado":"ok",...}`.

### 4. Render: backend

A mano: **New → Web Service**, Language **Docker**, Root Directory `backend/project-aura`, Instance Type **Free**.

Servicio `aura-backend`:

| Clave | Valor |
|-------|-------|
| `DB_URL` | `jdbc:postgresql://<HOST>/<BASE>?sslmode=require` |
| `DB_USER` | `<USUARIO>` |
| `DB_PASS` | `<CLAVE>` |
| `JWT_SECRET` | lo genera el Blueprint. A mano: un texto al azar de 64 caracteres o más |
| `ADMIN_EMAIL` | el mail del administrador, por ejemplo `admin@aura.com` |
| `ADMIN_PASSWORD` | la contraseña del administrador |
| `IA_SERVICE_URL` | la URL de `aura-ia`, por ejemplo `https://aura-ia.onrender.com` |
| `IA_TOKEN` | el mismo valor que en `aura-ia` (el Blueprint lo copia solo) |
| `ALLOWED_ORIGINS` | la URL de Vercel, sin `/` al final. Al principio podés poner `http://localhost:3000` y cambiarla en el paso 6 |
| `APP_URL` | la misma URL de Vercel |
| `GOOGLE_CLIENT_ID` | `<ID>.apps.googleusercontent.com` |
| `MAIL_FROM` | el remitente verificado en Brevo |
| `BREVO_API_KEY` | `<clave de Brevo>` (opcional: sin ella no sale el aviso por correo, el resto funciona) |
| `ALLOWED_EMAIL_DOMAINS` | opcional, vacío = cualquier dominio |

```env
DB_URL=jdbc:postgresql://<HOST>/<BASE>?sslmode=require
DB_USER=<USUARIO>
DB_PASS=<CLAVE>
JWT_SECRET=<texto al azar de 64 caracteres o más>
ADMIN_EMAIL=admin@aura.com
ADMIN_PASSWORD=<contraseña del admin>
IA_SERVICE_URL=https://aura-ia.onrender.com
IA_TOKEN=<el mismo de aura-ia>
ALLOWED_ORIGINS=https://<tu-app>.vercel.app
APP_URL=https://<tu-app>.vercel.app
GOOGLE_CLIENT_ID=<ID>.apps.googleusercontent.com
MAIL_FROM=<remitente verificado en Brevo>
BREVO_API_KEY=<clave de Brevo>
```

Para generar `JWT_SECRET` o `IA_TOKEN` en PowerShell: `[Convert]::ToBase64String((1..48 | ForEach-Object { Get-Random -Maximum 256 }))`

Copiá la URL del backend (por ejemplo `https://aura-backend.onrender.com`).

### 5. Vercel: frontend

https://vercel.com/new → importar el repo `aura` → **Root Directory**: `frontend/aura-frontend`. `vercel.json` ya define Vite, la carpeta `build` y el fallback de rutas, así que el resto queda como viene.

| Clave | Valor |
|-------|-------|
| `REACT_APP_API_URL` | la URL del backend, por ejemplo `https://aura-backend.onrender.com` |
| `REACT_APP_GOOGLE_CLIENT_ID` | el mismo `GOOGLE_CLIENT_ID` del backend |

```env
REACT_APP_API_URL=https://aura-backend.onrender.com
REACT_APP_GOOGLE_CLIENT_ID=<ID>.apps.googleusercontent.com
```

Si cambiás estas variables después, hay que hacer **Redeploy**: Vite las mete en el build.

### 6. Cerrar el círculo

1. En Render → `aura-backend` → Environment: poner la URL real de Vercel en `ALLOWED_ORIGINS` y `APP_URL` (guarda y redeploya solo).
2. Google Cloud Console → Credenciales → el ID de cliente OAuth → **Orígenes autorizados de JavaScript**: agregar la URL de Vercel.

### 7. Probar
1. Abrir la URL de Vercel y entrar con `ADMIN_EMAIL` / `ADMIN_PASSWORD`. La primera vez puede tardar un minuto: Render despierta los servicios.
2. Subir los documentos de nuevo: los de `chroma_db` se hicieron con Ollama y no son compatibles con Gemini.
3. Preguntar algo en el chat.

## A tener en cuenta
- Si nadie lo usa por 15 minutos, Render duerme los servicios: la primera pregunta tarda cerca de un minuto (despiertan backend e IA).
- Render da 750 horas gratis por mes por cuenta, compartidas con MailAutomation. Como los servicios se duermen, alcanza para una demo, pero no conviene tenerlos despiertos con un ping.
- Gemini gratis limita tokens por minuto. Un PDF grande puede tardar un par de minutos en subir: la IA reintenta sola cuando recibe 429.
