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

    def crear_estructura(self):

        conn = self.conectar()

        try:
            with conn.cursor() as cur:

                # 1. Identidad de cada negocio
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS negocios (
                        usuario_id BIGINT PRIMARY KEY,
                        fecha_registro TIMESTAMPTZ
                            NOT NULL DEFAULT NOW(),
                        configuracion JSONB
                            NOT NULL DEFAULT '{}'::jsonb
                    )
                """)

                # 2. Acontecimientos del negocio
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS acontecimientos (
                        id BIGSERIAL PRIMARY KEY,
                        usuario_id BIGINT NOT NULL
                            REFERENCES negocios(usuario_id),
                        tipo TEXT NOT NULL,
                        fuente TEXT,
                        entidad_tipo TEXT,
                        entidad_id TEXT,
                        datos JSONB NOT NULL DEFAULT '{}'::jsonb,
                        fecha_evento TIMESTAMPTZ,
                        fecha_registro TIMESTAMPTZ
                            NOT NULL DEFAULT NOW(),
                        UNIQUE (usuario_id, id)
                    )
                """)

                
                # Identificador del acontecimiento en su sistema de origen.
                cur.execute("""
                    ALTER TABLE acontecimientos
                    ADD COLUMN IF NOT EXISTS fuente_evento_id TEXT
                """)

                # Evitar acontecimientos duplicados.
                cur.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS
                    idx_acontecimientos_origen_unico
                    ON acontecimientos(
                        usuario_id,
                        fuente,
                        fuente_evento_id
                    )
                    WHERE fuente_evento_id IS NOT NULL
                """)


                # 3. Conocimientos individuales
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS conocimientos (
                        id BIGSERIAL PRIMARY KEY,
                        usuario_id BIGINT NOT NULL
                            REFERENCES negocios(usuario_id),
                        concepto TEXT NOT NULL,
                        descripcion TEXT,
                        propiedades JSONB
                            NOT NULL DEFAULT '{}'::jsonb,
                        relaciones JSONB
                            NOT NULL DEFAULT '[]'::jsonb,
                        fuente TEXT,
                        confianza NUMERIC(5,4),
                        estado TEXT NOT NULL DEFAULT 'pendiente',
                        fecha_creacion TIMESTAMPTZ
                            NOT NULL DEFAULT NOW(),
                        fecha_actualizacion TIMESTAMPTZ
                            NOT NULL DEFAULT NOW(),
                        UNIQUE (usuario_id, id)
                    )
                """)

                # 4. Investigaciones
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS investigaciones (
                        id BIGSERIAL PRIMARY KEY,
                        usuario_id BIGINT NOT NULL
                            REFERENCES negocios(usuario_id),
                        pregunta TEXT NOT NULL,
                        motivo TEXT,
                        contexto JSONB
                            NOT NULL DEFAULT '{}'::jsonb,
                        prioridad TEXT NOT NULL DEFAULT 'normal',
                        estado TEXT NOT NULL DEFAULT 'abierta',
                        fecha_inicio TIMESTAMPTZ
                            NOT NULL DEFAULT NOW(),
                        fecha_cierre TIMESTAMPTZ,
                        UNIQUE (usuario_id, id)
                    )
                """)

                # 5. Hipótesis y evidencias
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS hipotesis (
                        id BIGSERIAL PRIMARY KEY,
                        usuario_id BIGINT NOT NULL,
                        investigacion_id BIGINT NOT NULL,
                        explicacion TEXT NOT NULL,
                        evidencias_favor JSONB
                            NOT NULL DEFAULT '[]'::jsonb,
                        evidencias_contra JSONB
                            NOT NULL DEFAULT '[]'::jsonb,
                        supuestos JSONB
                            NOT NULL DEFAULT '[]'::jsonb,
                        confianza NUMERIC(5,4),
                        estado TEXT NOT NULL DEFAULT 'pendiente',
                        fecha_creacion TIMESTAMPTZ
                            NOT NULL DEFAULT NOW(),

                        FOREIGN KEY (usuario_id)
                            REFERENCES negocios(usuario_id),

                        FOREIGN KEY (usuario_id, investigacion_id)
                            REFERENCES investigaciones(usuario_id, id),

                        UNIQUE (usuario_id, id)
                    )
                """)

                # 6. Decisiones y soluciones
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS decisiones (
                        id BIGSERIAL PRIMARY KEY,
                        usuario_id BIGINT NOT NULL,
                        investigacion_id BIGINT,
                        hipotesis_id BIGINT,
                        descripcion TEXT NOT NULL,
                        justificacion JSONB
                            NOT NULL DEFAULT '{}'::jsonb,
                        consecuencias_previstas JSONB
                            NOT NULL DEFAULT '[]'::jsonb,
                        estado TEXT NOT NULL DEFAULT 'propuesta',
                        fecha_creacion TIMESTAMPTZ
                            NOT NULL DEFAULT NOW(),

                        FOREIGN KEY (usuario_id)
                            REFERENCES negocios(usuario_id),

                        FOREIGN KEY (usuario_id, investigacion_id)
                            REFERENCES investigaciones(usuario_id, id),

                        FOREIGN KEY (usuario_id, hipotesis_id)
                            REFERENCES hipotesis(usuario_id, id),

                        UNIQUE (usuario_id, id)
                    )
                """)

                # 7. Resultados y aprendizaje posterior
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS resultados (
                        id BIGSERIAL PRIMARY KEY,
                        usuario_id BIGINT NOT NULL,
                        decision_id BIGINT,
                        investigacion_id BIGINT,
                        descripcion TEXT NOT NULL,
                        datos_observados JSONB
                            NOT NULL DEFAULT '{}'::jsonb,
                        evaluacion TEXT,
                        aprendizaje JSONB
                            NOT NULL DEFAULT '{}'::jsonb,
                        fecha_observacion TIMESTAMPTZ
                            NOT NULL DEFAULT NOW(),

                        FOREIGN KEY (usuario_id)
                            REFERENCES negocios(usuario_id),

                        FOREIGN KEY (usuario_id, decision_id)
                            REFERENCES decisiones(usuario_id, id),

                        FOREIGN KEY (usuario_id, investigacion_id)
                            REFERENCES investigaciones(usuario_id, id)
                    )
                """)

                # 8. Pesos persistentes de la red neuronal
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS bia_ai_pesos (
                        id SMALLINT PRIMARY KEY CHECK (id = 1),
                        arquitectura JSONB NOT NULL,
                        pesos JSONB NOT NULL,
                        fecha_actualizacion TIMESTAMPTZ
                            NOT NULL DEFAULT NOW()
                    )
                """)

                # Índices para recuperar información por negocio
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_acontecimientos_negocio_fecha
                    ON acontecimientos(usuario_id, fecha_evento)
                """)

                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_conocimientos_negocio_estado
                    ON conocimientos(usuario_id, estado)
                """)

                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_investigaciones_negocio_estado
                    ON investigaciones(usuario_id, estado)
                """)

                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_hipotesis_investigacion
                    ON hipotesis(usuario_id, investigacion_id)
                """)

                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_decisiones_investigacion
                    ON decisiones(usuario_id, investigacion_id)
                """)

                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_resultados_decision
                    ON resultados(usuario_id, decision_id)
                """)

            conn.commit()

            return {
                "ok": True,
                "mensaje": "Estructura de memoria creada correctamente"
            }

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()


    def registrar_negocio(self, usuario_id):
        if not isinstance(usuario_id, int) or isinstance(usuario_id, bool) or usuario_id <= 0:
            return {"ok": False, "error": "ID de negocio inválido"}

        conexion = None

        try:
            conexion = self.conectar()        
            with conexion.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO negocios (usuario_id)
                    VALUES (%s)
                    ON CONFLICT (usuario_id) DO NOTHING
                    RETURNING usuario_id
                """, (usuario_id,))

                registrado = cursor.fetchone() is not None

            conexion.commit()
            return {
                "ok": True,
                "registrado": registrado,
                "usuario_id": usuario_id
            }

        except Exception as e:
            if conexion is not None:
                conexion.rollback()
            return {"ok": False, "error": str(e)}

        finally:
            if conexion is not None:
                conexion.close()


    def guardar_acontecimiento(
        self,
        usuario_id,
        tipo,
        datos,
        fuente,
        fuente_evento_id,
        entidad_tipo=None,
        entidad_id=None,
        fecha_evento=None
    ):
        import json
        from psycopg2.extras import Json

        if not isinstance(usuario_id, int) or isinstance(usuario_id, bool) or usuario_id <= 0:
            return {"ok": False, "error": "ID inválido"}

        if not all(isinstance(x, str) and x.strip() for x in
                   (tipo, fuente, fuente_evento_id)):
            return {"ok": False, "error": "Faltan datos obligatorios"}

        if not isinstance(datos, dict):
            return {"ok": False, "error": "Los datos deben ser un diccionario"}

        try:
            json.dumps(datos)
        except (TypeError, ValueError):
            return {"ok": False, "error": "Los datos no son JSON válidos"}

        conexion = None

        try:
            conexion = self.conectar() 
            with conexion.cursor() as cursor:
                cursor.execute("""
                    SELECT 1 FROM negocios
                    WHERE usuario_id = %s
                """, (usuario_id,))

                if not cursor.fetchone():
                    conexion.rollback()
                    return {"ok": False, "error": "Negocio no registrado"}

                cursor.execute("""
                    INSERT INTO acontecimientos (
                        usuario_id, tipo, fuente, entidad_tipo,
                        entidad_id, datos, fuente_evento_id, fecha_evento
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s,
                            COALESCE(%s, CURRENT_TIMESTAMP))
                    ON CONFLICT (usuario_id, fuente, fuente_evento_id)
                    WHERE fuente_evento_id IS NOT NULL
                    DO NOTHING
                    RETURNING id
                """, (
                    usuario_id, tipo, fuente, entidad_tipo,
                    entidad_id, Json(datos), fuente_evento_id,
                    fecha_evento
                ))

                resultado = cursor.fetchone()

            conexion.commit()

            if resultado:
                return {"ok": True, "id": resultado[0], "duplicado": False}

            return {"ok": True, "duplicado": True}

        except Exception as e:
            if conexion is not None:
                conexion.rollback()
            return {"ok": False, "error": str(e)}

        finally:
            if conexion is not None:
                conexion.close()


    def consultar_acontecimientos(self, usuario_id, limite=100, tipo=None):
        from psycopg2.extras import RealDictCursor

        if not isinstance(usuario_id, int) or isinstance(usuario_id, bool) or usuario_id <= 0:
            return []

        if not isinstance(limite, int) or isinstance(limite, bool):
            return []

        limite = max(1, min(limite, 500))

        conexion = None

        try:
            conexion = self.conectar()
            with conexion.cursor(cursor_factory=RealDictCursor) as cursor:
                if tipo:
                    cursor.execute("""
                        SELECT * FROM acontecimientos
                        WHERE usuario_id = %s AND tipo = %s
                        ORDER BY fecha_evento DESC NULLS LAST, id DESC
                        LIMIT %s
                    """, (usuario_id, tipo, limite))
                else:
                    cursor.execute("""
                        SELECT * FROM acontecimientos
                        WHERE usuario_id = %s
                        ORDER BY fecha_evento DESC NULLS LAST, id DESC
                        LIMIT %s
                    """, (usuario_id, limite))

                return [dict(fila) for fila in cursor.fetchall()]

        except Exception as error:
            print(f"Error consultando acontecimientos: {error}")
            return []

        finally:
            if conexion is not None:
                conexion.close()


    def consultar_ultimo_estado_producto(self, usuario_id, producto_id):
        from psycopg2.extras import RealDictCursor

        if (
            not isinstance(usuario_id, int)
            or isinstance(usuario_id, bool)
            or usuario_id <= 0
        ):
            return None

        if producto_id is None or str(producto_id).strip() == "":
            return None

        producto_id = str(producto_id).strip()

        conexion = None

        try:
            conexion = self.conectar()
            with conexion.cursor(
                cursor_factory=RealDictCursor
            ) as cursor:
                cursor.execute("""
                    SELECT datos, fecha_evento
                    FROM acontecimientos
                    WHERE usuario_id = %s
                      AND fuente = 'bialink_inventario'
                      AND entidad_tipo = 'producto'
                      AND entidad_id = %s
                    ORDER BY fecha_evento DESC NULLS LAST, id DESC
                    LIMIT 1
                """, (usuario_id, str(producto_id)))

                fila = cursor.fetchone()
                return dict(fila) if fila else None

        except Exception as error:
            print(f"Error consultando estado del producto: {error}")
            return None

        finally:
            if conexion is not None:
                conexion.close()

    def guardar_pesos(self, arquitectura, pesos):
        from psycopg2.extras import Json

        conexion = None

        try:
            conexion = self.conectar()  
            with conexion.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO bia_ai_pesos (
                        id, arquitectura, pesos, fecha_actualizacion
                    )
                    VALUES (1, %s, %s, NOW())
                    ON CONFLICT (id)
                    DO UPDATE SET
                        arquitectura = EXCLUDED.arquitectura,
                        pesos = EXCLUDED.pesos,
                        fecha_actualizacion = NOW()
                """, (Json(arquitectura), Json(pesos)))

            conexion.commit()

            return {"ok": True, "mensaje": "Pesos guardados en Neon"}

        except Exception as error:
            if conexion is not None:
                conexion.rollback()
            return {"ok": False, "error": str(error)}

        finally:
            if conexion is not None:
                conexion.close()

    def cargar_pesos(self):
        from psycopg2.extras import RealDictCursor

        conexion = None

        try:
            conexion = self.conectar()       
            with conexion.cursor(
                cursor_factory=RealDictCursor
            ) as cursor:
                cursor.execute("""
                    SELECT arquitectura, pesos
                    FROM bia_ai_pesos
                    WHERE id = 1
                """)

                fila = cursor.fetchone()

                if not fila:
                    return None

                return dict(fila)

        finally:
            if conexion is not None:
                conexion.close()


if __name__ == "__main__":

    memoria = MemoriaBIA()

    try:
        resultado = memoria.crear_estructura()
        print("BIA CORE:", resultado["mensaje"])

        conn = memoria.conectar()

        with conn.cursor() as cur:
            cur.execute("""
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public'
                ORDER BY tablename
            """)

            tablas = cur.fetchall()

        conn.close()

        print("\nTABLAS DE MEMORIA:")
        for tabla in tablas:
            print("-", tabla[0])

    except Exception as e:
        print("ERROR:", e)
