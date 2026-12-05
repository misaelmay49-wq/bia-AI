import os
import psycopg2

conn = psycopg2.connect(os.environ["DATABASE_URL"])

with conn.cursor() as cur:
    cur.execute("""
        SELECT current_database(), current_schema()
    """)
    print("Base y esquema:", cur.fetchone())

    for tabla in ["usuarios", "productos", "ventas"]:
        cur.execute(
            f'SELECT COUNT(*) FROM public."{tabla}"'
        )
        print(f"{tabla}:", cur.fetchone()[0])

    for tabla in ["productos", "ventas"]:
        cur.execute(
            f'SELECT usuario_id, COUNT(*) '
            f'FROM public."{tabla}" '
            f'GROUP BY usuario_id ORDER BY usuario_id'
        )
        print(f"Registros por usuario en {tabla}:", cur.fetchall())

conn.close()
