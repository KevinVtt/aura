FROM python:3.11-slim
WORKDIR /app
# true = instala ChromaDB y Ollama (docker compose local). En Render queda en
# false: la imagen pesa menos y el servicio entra en 512 MB.
ARG LOCAL_DEPS=false
COPY requirements*.txt ./
RUN if [ "$LOCAL_DEPS" = "true" ]; then pip install --no-cache-dir -r requirements-local.txt; \
    else pip install --no-cache-dir -r requirements.txt; fi
COPY . .
RUN mkdir -p ./pdfs ./chroma_db ./data
EXPOSE 8000
# Render asigna el puerto en $PORT; en local queda 8000.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
