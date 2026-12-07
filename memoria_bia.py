
import os
import psycopg2

class MemoriaBIA:

    def __init__(self):
        self.database_url = os.environ.get(
            "BIA_CORE_DATABASE_URL"
        )

        if not self.database_url:
            raise RuntimeError(
                "BIA_CORE_DATABASE_URL no está configurada"
            )

    def conectar(self):
        return psycopg2.connect(
            self.database_url,
            connect_timeout=10
        )

if __name__ == "__main__":

    memoria = MemoriaBIA()

    try:
        conn = memoria.conectar()

        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    current_database(),
                    current_schema()
            """)

            resultado = cur.fetchone()

        print("CONEXIÓN EXITOSA")
        print("Base de datos:", resultado[0])
        print("Esquema:", resultado[1])

        conn.close()

    except Exception as e:
        print("ERROR DE CONEXIÓN:", e)
