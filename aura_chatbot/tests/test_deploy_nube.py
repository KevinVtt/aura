"""Tests del modo nube (Render): embeddings por API, chat sin Ollama, y
fragmentos + historial en PostgreSQL con pgvector.

Los de PostgreSQL usan una base real si PG_TEST_URL esta definida (por ejemplo
postgresql://postgres@localhost:5432/aura_test con la extension vector
disponible); si no, se saltean."""

import math
import os
import uuid

import pytest
from unittest.mock import MagicMock

PG_TEST_URL = os.environ.get("PG_TEST_URL", "")
requiere_pg = pytest.mark.skipif(not PG_TEST_URL, reason="PG_TEST_URL no definida")


def _respuesta_http(status, cuerpo=None, headers=None):
    resp = MagicMock()
    resp.status_code = status
    resp.headers = headers or {}
    resp.json.return_value = cuerpo or {}

    def raise_for_status():
        if status >= 400:
            raise RuntimeError(f"HTTP {status}")

    resp.raise_for_status.side_effect = raise_for_status
    return resp


def _cliente_falso(respuestas, llamadas):
    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, json=None, headers=None):
            llamadas.append({"url": url, "json": json, "headers": headers})
            return respuestas.pop(0)

    return FakeClient


@pytest.fixture
def modo_api(aura_modules, monkeypatch):
    llm = aura_modules.llm_service
    monkeypatch.setattr(llm, "EMBED_PROVIDER", "api")
    monkeypatch.setattr(llm, "EMBED_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(llm, "EMBED_MODEL", "gemini-embedding-001")
    monkeypatch.setattr(llm, "EMBED_DIM", 3)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    return llm


# ── Embeddings por API ───────────────────────────────────────────────────────

def test_recortar_deja_n_dimensiones_y_renormaliza(modo_api):
    vector = modo_api._recortar([3.0, 0.0, 4.0, 99.0, 99.0])
    assert len(vector) == 3
    assert math.isclose(math.sqrt(sum(v * v for v in vector)), 1.0)
    assert vector == pytest.approx([0.6, 0.0, 0.8])


def test_embeddings_api_en_lote_respeta_el_orden(modo_api, monkeypatch):
    llamadas = []
    cuerpo = {"data": [
        {"index": 1, "embedding": [0.0, 2.0, 0.0, 5.0]},
        {"index": 0, "embedding": [1.0, 0.0, 0.0, 5.0]},
    ]}
    monkeypatch.setattr(modo_api.httpx, "Client",
                        _cliente_falso([_respuesta_http(200, cuerpo)], llamadas))

    vectores = modo_api.generar_embeddings(["a", "b"])

    assert vectores == [pytest.approx([1.0, 0.0, 0.0]), pytest.approx([0.0, 1.0, 0.0])]
    assert llamadas[0]["url"] == modo_api.EMBED_API_URL
    assert llamadas[0]["json"] == {"model": "gemini-embedding-001", "input": ["a", "b"]}
    assert llamadas[0]["headers"]["Authorization"] == "Bearer clave-de-prueba"


def test_embedding_de_la_pregunta_usa_la_api(modo_api, monkeypatch):
    llamadas = []
    cuerpo = {"data": [{"index": 0, "embedding": [0.0, 0.0, 3.0]}]}
    monkeypatch.setattr(modo_api.httpx, "Client",
                        _cliente_falso([_respuesta_http(200, cuerpo)], llamadas))
    assert modo_api.generar_embedding("hola") == pytest.approx([0.0, 0.0, 1.0])
    assert llamadas[0]["json"]["input"] == ["hola"]


def test_embeddings_api_reintenta_ante_429(modo_api, monkeypatch):
    llamadas = []
    cuerpo = {"data": [{"index": 0, "embedding": [1.0, 0.0, 0.0]}]}
    respuestas = [_respuesta_http(429, headers={"retry-after": "1"}),
                  _respuesta_http(503), _respuesta_http(200, cuerpo)]
    monkeypatch.setattr(modo_api.httpx, "Client", _cliente_falso(respuestas, llamadas))

    assert modo_api.generar_embeddings(["x"]) == [pytest.approx([1.0, 0.0, 0.0])]
    assert len(llamadas) == 3


def test_embeddings_api_se_rinde_despues_de_varios_429(modo_api, monkeypatch):
    llamadas = []
    respuestas = [_respuesta_http(429) for _ in range(modo_api.EMBED_REINTENTOS)]
    monkeypatch.setattr(modo_api.httpx, "Client", _cliente_falso(respuestas, llamadas))
    with pytest.raises(RuntimeError):
        modo_api.generar_embeddings(["x"])
    assert len(llamadas) == modo_api.EMBED_REINTENTOS


def test_embeddings_api_sin_clave_da_error_claro(modo_api, monkeypatch):
    monkeypatch.setattr(modo_api, "EMBED_API_KEY", "")
    with pytest.raises(RuntimeError, match="EMBED_API_KEY"):
        modo_api.generar_embeddings(["x"])


# ── Chat sin Ollama ──────────────────────────────────────────────────────────

def test_sin_ollama_un_error_de_groq_se_propaga(aura_modules, monkeypatch):
    llm = aura_modules.llm_service
    monkeypatch.setattr(llm, "GROQ_API_KEY", "k")
    monkeypatch.setattr(llm, "ollama_client", None)
    monkeypatch.setattr(llm.httpx, "Client",
                        _cliente_falso([_respuesta_http(500)], []))
    with pytest.raises(RuntimeError, match="no hay Ollama"):
        llm.generar_respuesta("hola")


def test_sin_ollama_y_sin_groq_da_error_claro(aura_modules, monkeypatch):
    llm = aura_modules.llm_service
    monkeypatch.setattr(llm, "GROQ_API_KEY", None)
    monkeypatch.setattr(llm, "ollama_client", None)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        llm.generar_respuesta("hola")


# ── PostgreSQL + pgvector ────────────────────────────────────────────────────

def test_vector_se_serializa_como_literal_de_pgvector():
    from vector_store import _vector
    assert _vector([1, 0.5, -2]) == "[1.0,0.5,-2.0]"


def test_sin_database_url_se_usa_chroma(aura_modules):
    from vector_store import ColeccionPg
    assert not isinstance(aura_modules.document_processor.coleccion, ColeccionPg)


@pytest.fixture
def coleccion_pg():
    import psycopg
    from vector_store import ColeccionPg, TABLA

    with psycopg.connect(PG_TEST_URL, autocommit=True) as con:
        con.execute(f"DROP TABLE IF EXISTS {TABLA}")
    return ColeccionPg(PG_TEST_URL, 3)


@requiere_pg
def test_pg_add_query_get_delete(coleccion_pg):
    col = coleccion_pg
    col.add(
        ids=["a.pdf_chunk_0", "a.pdf_chunk_1", "b.docx_chunk_0"],
        embeddings=[[1, 0, 0], [0.9, 0.1, 0], [0, 0, 1]],
        documents=["uno", "dos", "tres"],
        metadatas=[{"fuente": "a.pdf", "chunk_index": 0},
                   {"fuente": "a.pdf", "chunk_index": 1},
                   {"fuente": "b.docx", "chunk_index": 0}],
    )

    res = col.query(query_embeddings=[[0, 0, 1]], n_results=10)
    assert res["documents"][0][0] == "tres"
    assert res["metadatas"][0][0] == {"fuente": "b.docx", "chunk_index": 0}
    assert res["distances"][0][0] == pytest.approx(0.0, abs=1e-6)
    assert len(res["documents"][0]) == 3

    assert col.fuentes() == ["a.pdf", "b.docx"]
    assert len(col.get(where={"fuente": "a.pdf"}, limit=1)["ids"]) == 1

    col.delete(where={"fuente": "a.pdf"})
    assert col.fuentes() == ["b.docx"]
    assert col.get(where={"fuente": "a.pdf"})["ids"] == []


@requiere_pg
def test_pg_resubir_reemplaza_sin_error(coleccion_pg):
    meta = [{"fuente": "a.pdf", "chunk_index": 0}]
    coleccion_pg.add(ids=["a.pdf_chunk_0"], embeddings=[[1, 0, 0]], documents=["viejo"], metadatas=meta)
    coleccion_pg.add(ids=["a.pdf_chunk_0"], embeddings=[[0, 1, 0]], documents=["nuevo"], metadatas=meta)
    res = coleccion_pg.query(query_embeddings=[[0, 1, 0]], n_results=5)
    assert res["documents"][0] == ["nuevo"]


@requiere_pg
def test_pg_flujo_completo_de_document_processor(aura_modules, coleccion_pg, monkeypatch):
    dp = aura_modules.document_processor
    monkeypatch.setattr(dp, "coleccion", coleccion_pg)
    monkeypatch.setattr(dp, "_extraer_texto", lambda ruta: "texto del reglamento")
    monkeypatch.setattr(dp, "generar_embeddings", lambda textos: [[1, 0, 0] for _ in textos])
    monkeypatch.setattr(dp, "generar_embedding", lambda texto: [1, 0, 0])

    dp.procesar_documento("x.pdf", "reglamento.pdf")

    assert dp.listar_documentos() == ["reglamento.pdf"]
    assert dp.buscar_chunks_relevantes("pregunta") == [
        {"texto": "texto del reglamento", "fuente": "reglamento.pdf"}
    ]
    dp.eliminar_documento("reglamento.pdf")
    assert dp.listar_documentos() == []


@requiere_pg
def test_pg_historial(aura_modules, monkeypatch):
    cs = aura_modules.chat_service
    monkeypatch.setattr(cs, "DATABASE_URL", PG_TEST_URL)
    cs._init_db()
    sid = str(uuid.uuid4())
    cs._guardar_mensaje(sid, "user", "¿cuándo rindo?")
    cs._guardar_mensaje(sid, "assistant", "El 3 de marzo.")
    cs._guardar_mensaje(sid, "user", "gracias")

    assert cs._obtener_historial_db(sid) == [
        {"rol": "user", "contenido": "¿cuándo rindo?"},
        {"rol": "assistant", "contenido": "El 3 de marzo."},
        {"rol": "user", "contenido": "gracias"},
    ]
    assert [m["contenido"] for m in cs._obtener_historial_db(sid, 2)] == ["El 3 de marzo.", "gracias"]
    cs.limpiar_historial(sid)
    assert cs._obtener_historial_db(sid) == []


# ── Varios usuarios a la vez: limite por minuto de Groq ──────────────────────

def test_groq_429_espera_y_reintenta(aura_modules, monkeypatch):
    llm = aura_modules.llm_service
    monkeypatch.setattr(llm, "GROQ_API_KEY", "k")
    esperas = []
    monkeypatch.setattr(llm.time, "sleep", esperas.append)
    ok = _respuesta_http(200, {"choices": [{"message": {"content": "hola"}}]})
    llamadas = []
    monkeypatch.setattr(llm.httpx, "Client", _cliente_falso(
        [_respuesta_http(429, headers={"retry-after": "3"}), _respuesta_http(429), ok], llamadas))

    assert llm.generar_respuesta("p") == "hola"
    assert len(llamadas) == 3
    assert esperas == [3.0, 4]


def test_groq_429_no_espera_mas_de_10_segundos(aura_modules, monkeypatch):
    llm = aura_modules.llm_service
    monkeypatch.setattr(llm, "GROQ_API_KEY", "k")
    esperas = []
    monkeypatch.setattr(llm.time, "sleep", esperas.append)
    ok = _respuesta_http(200, {"choices": [{"message": {"content": "ok"}}]})
    monkeypatch.setattr(llm.httpx, "Client", _cliente_falso(
        [_respuesta_http(429, headers={"retry-after": "60"}), ok], []))
    assert llm.generar_respuesta("p") == "ok"
    assert esperas == [10]


def test_groq_429_persistente_termina_en_error_claro(aura_modules, monkeypatch):
    llm = aura_modules.llm_service
    monkeypatch.setattr(llm, "GROQ_API_KEY", "k")
    monkeypatch.setattr(llm, "ollama_client", None)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    monkeypatch.setattr(llm.httpx, "Client", _cliente_falso(
        [_respuesta_http(429) for _ in range(llm.GROQ_REINTENTOS)], []))
    with pytest.raises(RuntimeError, match="no hay Ollama"):
        llm.generar_respuesta("p")
