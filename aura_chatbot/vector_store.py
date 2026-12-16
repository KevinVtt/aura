"""Donde se guardan los fragmentos y sus embeddings.

- Con DATABASE_URL: PostgreSQL + pgvector (Neon gratis). Es lo que se usa en
  Render, porque ahi el disco se borra en cada reinicio y cada vez que el
  servicio se duerme: con ChromaDB en disco los documentos subidos se perdian.
- Sin DATABASE_URL: ChromaDB en ./chroma_db, como siempre, para desarrollo.

`ColeccionPg` imita la parte de la API de Chroma que usa document_processor
(add, delete, query, get), asi el resto del codigo no cambia.
"""

import os

TABLA = "ia_chunk"


def _vector(valores: list[float]) -> str:
    """pgvector acepta el vector como texto '[1,2,3]': no hace falta otra libreria."""
    return "[" + ",".join(repr(float(v)) for v in valores) + "]"


class ColeccionPg:
    def __init__(self, url: str, dimensiones: int):
        self.url = url
        self.dimensiones = dimensiones
        self._lista = False

    def _conectar(self):
        import psycopg

        # prepare_threshold=None: el pooler de Neon (PgBouncer) no siempre acepta
        # sentencias preparadas.
        con = psycopg.connect(self.url, autocommit=True, prepare_threshold=None)
        if not self._lista:
            self._crear_tabla(con)
            self._lista = True
        return con

    def _crear_tabla(self, con):
        con.execute("CREATE EXTENSION IF NOT EXISTS vector")
        con.execute(
            f"""CREATE TABLE IF NOT EXISTS {TABLA} (
                id          TEXT PRIMARY KEY,
                fuente      TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                documento   TEXT NOT NULL,
                embedding   vector({self.dimensiones}) NOT NULL
            )"""
        )
        con.execute(f"CREATE INDEX IF NOT EXISTS {TABLA}_fuente_idx ON {TABLA} (fuente)")

    def add(self, ids, embeddings, documents, metadatas):
        filas = [
            (i, m["fuente"], m["chunk_index"], d, _vector(e))
            for i, e, d, m in zip(ids, embeddings, documents, metadatas)
        ]
        with self._conectar() as con, con.cursor() as cur:
            cur.executemany(
                f"""INSERT INTO {TABLA} (id, fuente, chunk_index, documento, embedding)
                    VALUES (%s, %s, %s, %s, %s::vector)
                    ON CONFLICT (id) DO UPDATE SET fuente = EXCLUDED.fuente,
                        chunk_index = EXCLUDED.chunk_index,
                        documento = EXCLUDED.documento,
                        embedding = EXCLUDED.embedding""",
                filas,
            )

    def delete(self, where):
        with self._conectar() as con:
            con.execute(f"DELETE FROM {TABLA} WHERE fuente = %s", (where["fuente"],))

    def query(self, query_embeddings, n_results, include=None):
        # Distancia coseno (0 = igual, 2 = opuesto): los embeddings ya vienen normalizados.
        with self._conectar() as con:
            filas = con.execute(
                f"""SELECT documento, fuente, chunk_index, embedding <=> %s::vector AS distancia
                    FROM {TABLA} ORDER BY distancia LIMIT %s""",
                (_vector(query_embeddings[0]), n_results),
            ).fetchall()
        return {
            "documents": [[f[0] for f in filas]],
            "metadatas": [[{"fuente": f[1], "chunk_index": f[2]} for f in filas]],
            "distances": [[float(f[3]) for f in filas]],
        }

    def get(self, where=None, include=None, limit=None):
        sql = f"SELECT id, fuente, chunk_index FROM {TABLA}"
        params: list = []
        if where:
            sql += " WHERE fuente = %s"
            params.append(where["fuente"])
        if limit:
            sql += " LIMIT %s"
            params.append(limit)
        with self._conectar() as con:
            filas = con.execute(sql, params).fetchall()
        return {
            "ids": [f[0] for f in filas],
            "metadatas": [{"fuente": f[1], "chunk_index": f[2]} for f in filas],
        }

    def fuentes(self) -> list[str]:
        """Nombres de documentos sin traer todas las filas."""
        with self._conectar() as con:
            filas = con.execute(f"SELECT DISTINCT fuente FROM {TABLA} ORDER BY fuente").fetchall()
        return [f[0] for f in filas]


def crear_coleccion():
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        from llm_service import EMBED_DIM

        return ColeccionPg(url, EMBED_DIM)

    import chromadb

    cliente = chromadb.PersistentClient(path="./chroma_db")
    return cliente.get_or_create_collection(name="documentos_pyme")
