
import os
import psycopg2

from psycopg2.extras import RealDictCursor


class ConectorBIALink:

    def __init__(self):
        self.database_url = os.environ.get("DATABASE_URL")

        if not self.database_url:
            raise RuntimeError(
                "DATABASE_URL no está configurada"
            )

    def _conectar(self):
        conn = psycopg2.connect(
            self.database_url,
            connect_timeout=10
        )

        # Este conector solamente puede leer información.
        conn.set_session(readonly=True)

        return conn

    def obtener_datos_negocio(
        self,
        usuario_id,
        limite_ventas=5000
    ):
        try:
            usuario_id = int(usuario_id)
            limite_ventas = int(limite_ventas)

            if usuario_id <= 0:
                raise ValueError("usuario_id inválido")

            if not 1 <= limite_ventas <= 20000:
                raise ValueError("Límite de ventas inválido")

        except (TypeError, ValueError):
            return {
                "ok": False,
                "error": "Parámetros inválidos"
            }

        conn = None

        try:
            conn = self._conectar()

            with conn.cursor(
                cursor_factory=RealDictCursor
            ) as cur:
                
                cur.execute("""
                    SELECT id
                    FROM usuarios
                    WHERE id = %s
                """, (usuario_id,))

                if cur.fetchone() is None:
                    return {
                        "ok": False,
                        "error": "El negocio no existe"
                    }

                # 1. Productos pertenecientes al negocio.
                cur.execute("""
                    SELECT
                        "identificación" AS producto_id,
                        usuario_id,
                        nombre,
                        precio,
                        costo,
                        cantidad,
                        created_at,
                        categoria_id
                    FROM productos
                    WHERE usuario_id = %s
                    ORDER BY "identificación"
                """, (usuario_id,))

                productos = cur.fetchall()

                # 2. Historial de ventas del negocio.
                # No exponemos el nombre de productos de otros usuarios.
                cur.execute("""
                    SELECT
                        v.id AS venta_id,
                        v.usuario_id,
                        v.producto_id,
                        v.cantidad,
                        v.precio_unitario,
                        v.costo_unitario,
                        v.total,
                        v.ganancia,
                        v.fecha,

                        p.usuario_id AS propietario_producto,

                        CASE
                            WHEN p.usuario_id = v.usuario_id
                            THEN p.nombre
                            ELSE NULL
                        END AS nombre_producto

                    FROM ventas v

                    LEFT JOIN productos p
                        ON p."identificación" = v.producto_id

                    WHERE v.usuario_id = %s

                    ORDER BY v.fecha ASC NULLS FIRST, v.id ASC

                    LIMIT %s
                """, (usuario_id, limite_ventas))

                ventas = cur.fetchall()

                # 3. Separar ventas confiables e incidencias.
                                # 3. Separar ventas confiables e incidencias.
                ventas_validas = []
                incidencias = []

                for venta in ventas:
                    propietario = venta["propietario_producto"]

                    if propietario is None:
                        incidencias.append({
                            "venta_id": venta["venta_id"],
                            "motivo": "producto_no_encontrado"
                        })
                        continue

                    if propietario != usuario_id:
                        incidencias.append({
                            "venta_id": venta["venta_id"],
                            "motivo": "producto_de_otro_usuario"
                        })
                        continue

                    venta.pop("propietario_producto", None)
                    ventas_validas.append(venta)

                ventas = ventas_validas

                # Quitamos el dato interno de validación.
                for venta in ventas:
                    venta.pop("propietario_producto", None)

                return {
                  "ok": True,
                  "usuario_id": usuario_id,

                  "productos": productos,
                  "ventas": ventas,

                  "integridad": {
                    "productos_encontrados": len(productos),
                    "ventas_consultadas": len(ventas) + len(incidencias),
                    "ventas_validas": len(ventas),
                    "ventas_excluidas": len(incidencias)
                  },

                  "incidencias": incidencias,
                  "solo_lectura": True
                }

        except Exception:
            return {
                "ok": False,
                "error": "No se pudieron consultar los datos"
            }

        finally:
            if conn is not None:
                conn.rollback()
                conn.close()
