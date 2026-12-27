import os
import json
import sqlite3
from conector_maestro import ConectorMaestro
from razonador import RazonadorBIA
from memoria_bia import MemoriaBIA
from red_neuronal import RedNeuronal
from generador_hipotesis import GeneradorHipotesis
from generador_soluciones import GeneradorSoluciones
from evaluador_evidencias import EvaluadorEvidencias
from motor_cognitivo import MotorCognitivoBIA


class BIAAI:

    def __init__(self):
        self.maestro = ConectorMaestro()
        self.razonador = RazonadorBIA()
        self.memoria = MemoriaBIA()
        self.memoria.crear_estructura()
        
        self.componentes = {
            "maestro": self.maestro,
            "memoria": self.memoria,
            "razonador": self.razonador,
            "motor_cognitivo": MotorCognitivoBIA(),
            "red_neuronal": RedNeuronal(),
            "generador_hipotesis": GeneradorHipotesis(),
            "generador_soluciones": GeneradorSoluciones(),
            "evaluador_evidencias": EvaluadorEvidencias()
        }

        self.razonador.conectar_componentes(
            motor_cognitivo=self.componentes["motor_cognitivo"],
            generador_hipotesis=self.componentes["generador_hipotesis"],
            evaluador_evidencias=self.componentes["evaluador_evidencias"],
            generador_soluciones=self.componentes["generador_soluciones"]
        )           
        # Preparar la memoria de la red neuronal.
        self.archivo_pesos = os.environ.get(
            "BIA_AI_PESOS",
            "pesos_bia.json"
        )

        # Recuperar primero los pesos desde Neon.
        try:
            datos_neon = self.memoria.cargar_pesos()

            if datos_neon:
                datos_red = {
                    "arquitectura": datos_neon["arquitectura"],
                    **datos_neon["pesos"]
                }

                cargado = self.componentes[
                    "red_neuronal"
                ].cargar_desde_datos(datos_red)

                if not cargado:
                    print("Neon contiene pesos inválidos; se usará JSON.")
                    self.componentes["red_neuronal"].cargar(
                        self.archivo_pesos
                    )

            else:
                print("Neon todavía no tiene pesos guardados.")
                self.componentes["red_neuronal"].cargar(
                    self.archivo_pesos
                )

        except Exception as error:
            print(f"Error recuperando pesos de Neon: {error}")
            self.componentes["red_neuronal"].cargar(
                self.archivo_pesos
            )

        self.archivo_db = os.environ.get(
            "BIA_AI_DB",
            "bia_ai_memoria.sqlite3"
        )

        self._inicializar_memoria()
        self.conocimientos_maestro = self._cargar_memoria()

        sincronizacion = self.sincronizar_maestro()

        if not sincronizacion["ok"]:
            print("Error sincronizando Maestro:", sincronizacion["error"])     

    def guardar_red_neuronal(self):
        try:
            datos = self.componentes[
                "red_neuronal"
            ].obtener_datos()

            resultado_neon = self.memoria.guardar_pesos(
                arquitectura=datos["arquitectura"],
                pesos={
                    "oculta": datos["oculta"],
                    "salida": datos["salida"]
                }
            )

            if not resultado_neon["ok"]:
                return resultado_neon

            respaldo = self.componentes[
                "red_neuronal"
            ].guardar(self.archivo_pesos)

            return {
                "ok": True,
                "neon": True,
                "respaldo_local": respaldo
            }

        except Exception as error:
            return {
                "ok": False,
                "error": str(error)
            }

    def estado_componentes(self):
        return {
            nombre: componente is not None
            for nombre, componente in self.componentes.items()
        }

    def validar_componentes(self):
        faltantes = [
            nombre
            for nombre, componente in self.componentes.items()
            if componente is None
        ]

        return {
            "ok": len(faltantes) == 0,
            "componentes_faltantes": faltantes,
            "componentes_disponibles": [
                nombre
                for nombre, componente in self.componentes.items()
                if componente is not None
            ]
         }

    def inicializar_estructura(self):
        try:
            resultado = self.memoria.crear_estructura()

            if not resultado.get("ok"):
                return resultado

            estado = self.validar_componentes()

            return {
                "ok": estado["ok"],
                "estructura": "preparada",
                "memoria_neon": resultado,
                "componentes": estado["componentes_disponibles"],
                "pendientes": estado["componentes_faltantes"]
            }

        except Exception as error:
            return {
                "ok": False,
                "error": str(error)
            }

    def _conectar_db(self):
        conexion = sqlite3.connect(self.archivo_db, timeout=15)
        conexion.row_factory = sqlite3.Row
        return conexion

    def _inicializar_memoria(self):
        with self._conectar_db() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS conocimientos (
                    id_unico TEXT PRIMARY KEY,
                    id_numerico INTEGER,
                    texto TEXT NOT NULL,
                    tipo TEXT,
                    origen TEXT,
                    estado TEXT,
                    fecha TEXT,
                    datos_json TEXT NOT NULL
                )
            """)

    def _cargar_memoria(self):
        with self._conectar_db() as db:
            registros = db.execute("""
                SELECT datos_json
                FROM conocimientos
                ORDER BY id_numerico
            """).fetchall()

        return [
            json.loads(registro["datos_json"])
            for registro in registros
        ]

    def sincronizar_maestro(self):
        try:
            datos = self.maestro.obtener_todos()

            if not isinstance(datos, list):
                raise ValueError("Maestro devolvió una lista inválida")

            preparados = []
            identificadores = set()

            for registro in datos:
                if not isinstance(registro, dict):
                    raise ValueError("Registro inválido recibido")

                identificador = registro.get("id_unico")
                texto = registro.get("texto")

                if not isinstance(identificador, str) or not identificador:
                    raise ValueError("Conocimiento sin identificador válido")

                if not isinstance(texto, str):
                    raise ValueError("Conocimiento sin texto válido")

                if identificador in identificadores:
                    raise ValueError("Maestro devolvió identificadores duplicados")

                identificadores.add(identificador)

                preparados.append((
                    identificador,
                    registro.get("id_numerico"),
                    texto,
                    registro.get("tipo"),
                    registro.get("origen"),
                    registro.get("estado"),
                    registro.get("fecha"),
                    json.dumps(registro, ensure_ascii=False)
                ))

            with self._conectar_db() as db:
                db.executemany("""
                    INSERT INTO conocimientos (
                        id_unico, id_numerico, texto,
                        tipo, origen, estado, fecha, datos_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id_unico) DO UPDATE SET
                        id_numerico = excluded.id_numerico,
                        texto = excluded.texto,
                        tipo = excluded.tipo,
                        origen = excluded.origen,
                        estado = excluded.estado,
                        fecha = excluded.fecha,
                        datos_json = excluded.datos_json
                """, preparados)

            self.conocimientos_maestro = self._cargar_memoria()

            return {
                "ok": True,
                "recibidos": len(datos),
                "total": len(self.conocimientos_maestro)
            }

        except Exception as error:
            return {
                "ok": False,
                "error": str(error),
                "total": len(self.conocimientos_maestro)
            }

    def consultar_conocimientos(self):

        registros = list(self.conocimientos_maestro)

        resultado = {
            "registros": registros,
            "mecanismos_transformacion": [],
            "mecanismos": [],
            "mecanismos_intervencion": []
        }

        claves = (
            "mecanismos_transformacion",
            "mecanismos",
            "mecanismos_intervencion"
        )

        for registro in registros:

            if not isinstance(registro, dict):
                continue

            tipo = registro.get("tipo")

            claves_tipo = {
                "mecanismo_transformacion": "mecanismos_transformacion",
                "mecanismo": "mecanismos",
                "mecanismo_intervencion": "mecanismos_intervencion"
            }

            clave_tipo = claves_tipo.get(tipo)

            if clave_tipo:
                datos = registro.get("datos", {})

                if isinstance(datos, dict):
                    objetivos = datos.get("variables_objetivo", [])

                    if (
                        isinstance(objetivos, list)
                        and len(objetivos) >= 2
                        and isinstance(datos.get("operacion"), str)
                        and datos.get("operacion").strip()
                    ):
                        resultado[clave_tipo].append({
                            "id": registro.get("id_unico"),
                            "tipo": tipo,
                            "descripcion": registro.get("texto"),
                            "operacion": datos.get("operacion"),
                            "variables_objetivo": objetivos
                        })                            

            for clave in claves:

                encontrados = registro.get(clave, [])

                if isinstance(encontrados, list):
                    resultado[clave].extend(
                        mecanismo
                        for mecanismo in encontrados
                        if (
                            isinstance(mecanismo, dict)
                            and isinstance(mecanismo.get("operacion"), str)
                            and mecanismo.get("operacion").strip()
                            and isinstance(
                                mecanismo.get("variables_objetivo"),
                                list
                            )
                            and len(mecanismo["variables_objetivo"]) >= 2                  
                        )
                     
                    )              

        return resultado
   
    def analizar_negocio(self, usuario_id, datos_actuales, limite=100):

        if isinstance(usuario_id, bool) or not isinstance(usuario_id, int) or usuario_id <= 0:
            return {
                "ok": False,
                "error": "Identificador de negocio inválido"
            }

        if not isinstance(datos_actuales, (dict, list)):
            return {
                "ok": False,
                "error": "Los datos actuales son inválidos"
            }

        # 1. Sincronizar conocimientos de BIA Maestro.
        sincronizacion = self.sincronizar_maestro()

        if not sincronizacion["ok"]:
            return {
                "ok": False,
                "error": "No se pudieron recuperar los conocimientos de Maestro",
                "detalle": sincronizacion["error"]
            }

        # 2. Recuperar exclusivamente el historial de este negocio.
        try:
            historial = self.memoria.consultar_acontecimientos(
                usuario_id=usuario_id,
                limite=limite
            )

            # 3. Recuperar los conocimientos de Maestro.
            conocimientos = self.consultar_conocimientos()

            # 4. Preparar la investigación.
            investigacion = {
                "ok": True,
                "estado": "contexto_preparado",
                "contexto": self.razonador.preparar_contexto(
                    datos_actuales=datos_actuales,
                    historial=historial,
                    conocimientos_maestro=conocimientos
                ),
                "investigaciones": [],
                "conclusiones": []
            }                

            exploracion = self.componentes["motor_cognitivo"].explorar(
                datos_actuales=datos_actuales,
                historial=historial
            )

            relaciones = exploracion.get("relaciones", [])

            mecanismos_maestro = (
                conocimientos.get("mecanismos_transformacion", [])
                + conocimientos.get("mecanismos", [])
                + conocimientos.get("mecanismos_intervencion", [])
            )

            relaciones_hipotesis = []

            for indice, relacion in enumerate(relaciones):

                if not isinstance(relacion, dict):
                    continue

                variable_1 = relacion.get("variable_1")
                variable_2 = relacion.get("variable_2")

                if not variable_1 or not variable_2:
                    continue

                adaptada = dict(relacion)

                adaptada["id"] = f"relacion-{usuario_id}-{indice}"
                adaptada["variables"] = [variable_1, variable_2]
                adaptada["mecanismos_candidatos"] = []
  
                for mecanismo in mecanismos_maestro:

                    if not isinstance(mecanismo, dict):
                        continue

                    objetivos = mecanismo.get(
                        "variables_objetivo",
                        mecanismo.get("variables", [])
                    )

                    if not isinstance(objetivos, list):
                        continue

                    objetivos = [
                        str(objetivo).strip().lower()
                        for objetivo in objetivos
                        if isinstance(objetivo, str) and objetivo.strip()
                    ]

                    variables_relacion = {
                        str(variable_1).strip().lower().split(".")[-1],
                        str(variable_2).strip().lower().split(".")[-1]
                    }

                    if (
                        variables_relacion.issubset(set(objetivos))
                        and isinstance(mecanismo.get("descripcion"), str)
                        and mecanismo.get("descripcion").strip()
                    ):
                        candidato = dict(mecanismo)
                        candidato["relacion_id"] = adaptada["id"]

                        adaptada["mecanismos_candidatos"].append(candidato)                        
                        
                relaciones_hipotesis.append(adaptada)

            generacion_hipotesis = self.componentes[
                "generador_hipotesis"
            ].generar(
                relaciones=relaciones_hipotesis,
                contexto={
                    "usuario_id": usuario_id,
                    "datos_actuales": datos_actuales,
                    "exploracion": exploracion,
                    "investigacion": investigacion
                } 
             )

            hipotesis = generacion_hipotesis.get("hipotesis", [])

            evidencias = []

            for evento in historial:

                if not isinstance(evento, dict):
                    continue

                datos_evento = evento.get("datos", {})
 
                if not isinstance(datos_evento, dict):
                    continue

                evidencias.append({
                    "id": str(evento.get("id", "")),
                    "fuente": evento.get("fuente"),                     
                    "entidad": {
                        "tipo": evento.get("entidad_tipo"),
                        "id": evento.get("entidad_id")
                    },
                    "datos": datos_evento,
                    "variables": list(datos_evento.keys()),
                    "fecha": (
                        evento.get("fecha_evento")
                        or evento.get("fecha_registro")                   
                    ),
                    "contexto": {
                        "usuario_id": usuario_id,
                        "tipo_evento": evento.get("tipo"),
                        "fuente_evento_id": evento.get("fuente_evento_id"),                        
                    }
                })

            print("TIPO HIPOTESIS:", type(hipotesis), "CONTENIDO:", hipotesis)
            evaluacion_evidencias = [
                self.componentes["evaluador_evidencias"].evaluar(
                    hipotesis=h,
                    evidencias=evidencias
                )
                for h in hipotesis
                if isinstance(h, dict)
            ] 
            print("RESULTADO EVALUADOR:", evaluacion_evidencias)

            generacion_soluciones = {
                "ok": True,
                "total": 0,
                "soluciones": [],
                "estado": "sin_mecanismos_validos"             
            }

            hipotesis_evaluadas = [
                resultado["hipotesis"]
                for resultado in evaluacion_evidencias
                if resultado.get("respaldo", {}).get("nivel")
                in ("respaldo_documental", "parcial")
            ]              

            if hipotesis_evaluadas and (
                conocimientos.get("mecanismos_transformacion")
                or conocimientos.get("mecanismos")
                or conocimientos.get("mecanismos_intervencion")
            ):

                generacion_soluciones = self.componentes[
                    "generador_soluciones"
                ].generar(
                    problema={                                                                           
                       "exploracion": exploracion,
                       "investigacion": investigacion
                    },
                    hipotesis=hipotesis_evaluadas,
                    mecanismos_transformacion=conocimientos.get(
                        "mecanismos_transformacion", []
                    ),
                    datos_negocio=(
                        datos_actuales
                        if isinstance(datos_actuales, dict)
                        else {"registros": datos_actuales}
                    ),
                    conocimientos_maestro=conocimientos,
                    relaciones=relaciones_hipotesis
                 )
            return {
                "ok": True,
                "usuario_id": usuario_id,
                "historial_consultado": len(historial),
                "conocimientos_consultados": len(conocimientos["registros"]),
                "investigacion": investigacion,
                "exploracion": exploracion,
                "relaciones": relaciones_hipotesis,
                "generacion_hipotesis": generacion_hipotesis,
                "hipotesis": hipotesis,       
                "evaluacion_evidencias": evaluacion_evidencias,
                "generacion_soluciones": generacion_soluciones
            }      

        except Exception as error:
            return {
                "ok": False,
                "error": str(error)
            }

