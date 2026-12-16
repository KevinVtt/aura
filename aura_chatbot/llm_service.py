import math
import os
import time

from dotenv import load_dotenv
import httpx

# Ollama es opcional: solo se instala para desarrollo local
# (requirements-local.txt). En Render no existe y no hace falta.
try:
    import ollama
except ImportError:  # pragma: no cover - depende de lo instalado
    ollama = None

load_dotenv()

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_REINTENTOS = 3
GROQ_ESPERA_MAX = 10

ollama_host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
ollama_client = ollama.Client(host=ollama_host, timeout=30) if ollama else None

FALLBACK_CHAT_MODEL = "llama3.2:3b"
OLLAMA_EMBED_MODEL = "nomic-embed-text"

# ── Embeddings ─────────────────────────────────────────────────────
# "api": cualquier endpoint compatible con OpenAI (por defecto Gemini, gratis).
#        No carga ningun modelo en memoria: es lo que permite entrar en los
#        512 MB de Render free.
# "ollama": modelo local, para desarrollo sin internet.
# Sin EMBED_PROVIDER se usa la API si hay EMBED_API_KEY, y si no Ollama.
EMBED_API_KEY = os.environ.get("EMBED_API_KEY", "")
EMBED_PROVIDER = (
    os.environ.get("EMBED_PROVIDER") or ("api" if EMBED_API_KEY else "ollama")
).lower()
EMBED_API_URL = (
    os.environ.get("EMBED_API_URL")
    or "https://generativelanguage.googleapis.com/v1beta/openai/embeddings"
)
EMBED_MODEL = os.environ.get("EMBED_MODEL") or (
    "gemini-embedding-001" if EMBED_PROVIDER == "api" else OLLAMA_EMBED_MODEL
)
# gemini-embedding-001 devuelve 3072 dimensiones. Esta entrenado para que los
# primeros N valores sigan sirviendo (Matryoshka), asi que se recorta y se
# vuelve a normalizar: 768 alcanza de sobra y ocupa 4 veces menos en la base.
EMBED_DIM = int(os.environ.get("EMBED_DIM") or "768")
EMBED_REINTENTOS = 5

# Ollama descarga el modelo de la RAM a los 5 minutos de inactividad y cargarlo
# otra vez cuesta ~2 s: medido, la primera pregunta despues de una pausa pagaba
# 2040 ms de embedding en vez de 37 ms.
KEEP_ALIVE = "30m"


def _recortar(vector: list[float]) -> list[float]:
    """Deja las primeras EMBED_DIM dimensiones y renormaliza a largo 1."""
    if len(vector) > EMBED_DIM:
        vector = vector[:EMBED_DIM]
    norma = math.sqrt(sum(v * v for v in vector))
    return [v / norma for v in vector] if norma else vector


def _embeddings_api(textos: list[str]) -> list[list[float]]:
    """Pide los embeddings a la API. Reintenta ante 429/5xx: el plan gratis de
    Gemini limita tokens por minuto y un PDF largo lo supera."""
    if not EMBED_API_KEY:
        raise RuntimeError("Falta EMBED_API_KEY para generar embeddings por API.")
    headers = {"Authorization": f"Bearer {EMBED_API_KEY}"}
    payload = {"model": EMBED_MODEL, "input": textos}
    for intento in range(EMBED_REINTENTOS):
        with httpx.Client(timeout=60) as client:
            resp = client.post(EMBED_API_URL, json=payload, headers=headers)
        if resp.status_code == 429 or resp.status_code >= 500:
            if intento == EMBED_REINTENTOS - 1:
                resp.raise_for_status()
            espera = resp.headers.get("retry-after")
            segundos = float(espera) if espera and espera.isdigit() else min(60, 5 * 2 ** intento)
            print(f"   [embeddings] HTTP {resp.status_code}, reintento en {segundos:.0f} s")
            time.sleep(segundos)
            continue
        resp.raise_for_status()
        datos = sorted(resp.json()["data"], key=lambda d: d.get("index", 0))
        return [_recortar(d["embedding"]) for d in datos]
    raise RuntimeError("No se pudieron generar los embeddings.")  # pragma: no cover


def _ollama():
    if ollama_client is None:
        raise RuntimeError(
            "Ollama no esta instalado. Configura EMBED_API_KEY o instala requirements-local.txt."
        )
    return ollama_client


def generar_embedding(texto: str) -> list[float]:
    """Embedding de un solo texto (la pregunta del usuario)."""
    if EMBED_PROVIDER == "api":
        return _embeddings_api([texto])[0]
    response = _ollama().embeddings(
        model=EMBED_MODEL, prompt=texto, keep_alive=KEEP_ALIVE
    )
    return response["embedding"]


def generar_embeddings(textos: list[str]) -> list[list[float]]:
    """Embeddings de varios textos en un solo pedido.

    Uno por uno costaba ~0.55 s por chunk (medido con un PDF de 300 paginas:
    189 chunks = 104 s). En lote el costo por chunk baja mucho porque se paga
    un solo viaje HTTP y el proveedor procesa el lote de corrido.
    """
    if EMBED_PROVIDER == "api":
        return _embeddings_api(textos)
    response = _ollama().embed(
        model=EMBED_MODEL, input=textos, keep_alive=KEEP_ALIVE
    )
    return response["embeddings"]


def generar_respuesta(prompt: str) -> str:
    """Respuestas con Groq (rápido). Fallback a Ollama si esta instalado."""
    error_groq = None
    if GROQ_API_KEY:
        try:
            headers = {
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": os.environ.get("GROQ_MODEL") or GROQ_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                # 300 cortaba respuestas con tablas o listas a mitad de frase.
                # Groq gratis da 6000 tokens/min: 1200 de salida deja margen.
                "max_tokens": 1200,
                # gpt-oss es un modelo de razonamiento: en su nivel por defecto
                # gastaba ~107 de los 137 tokens de salida en "pensar" antes de
                # contestar. Con "low" la mediana bajo de 691 a 551 ms y el
                # consumo a un tercio. Ojo: no todos los modelos lo aceptan.
                "reasoning_effort": "low",
            }
            # Con varios usuarios a la vez se llega al limite por minuto de Groq
            # (429). Esperar unos segundos y reintentar es mejor que contestar
            # "la IA no esta disponible".
            with httpx.Client(timeout=30) as client:
                for intento in range(GROQ_REINTENTOS):
                    resp = client.post(GROQ_API_URL, json=payload, headers=headers)
                    if getattr(resp, "status_code", 200) == 429 and intento < GROQ_REINTENTOS - 1:
                        espera = resp.headers.get("retry-after", "")
                        try:
                            segundos = min(float(espera), GROQ_ESPERA_MAX)
                        except ValueError:
                            segundos = 2 * (intento + 1)
                        print(f"[Groq] 429, reintento en {segundos:.0f} s")
                        time.sleep(segundos)
                        continue
                    resp.raise_for_status()
                    return resp.json()["choices"][0]["message"]["content"]
        except Exception as e:
            error_groq = e
            print(f"[Groq error] {e}. Fallback a Ollama.")

    if ollama_client is None:
        # En la nube no hay Ollama: mejor un error claro que un "connection refused".
        raise RuntimeError(f"Groq no respondio y no hay Ollama local: {error_groq or 'falta GROQ_API_KEY'}")

    response = ollama_client.chat(
        model=FALLBACK_CHAT_MODEL,
        options={"temperature": 0.2, "num_predict": 1200},
        messages=[{"role": "user", "content": prompt}],
    )
    return response["message"]["content"]
