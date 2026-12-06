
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
