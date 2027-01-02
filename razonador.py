
import copy
from datetime import datetime

class RazonadorBIA:

    def __init__(self):
        self.ultima_investigacion = None

        self.motor_cognitivo = None
        self.generador_hipotesis = None
        self.evaluador_evidencias = None
        self.memoria = None
        self.generador_soluciones = None

        self.historial_razonamiento = []
        self.max_historial = 100

    def conectar_componentes(
        self,
        motor_cognitivo=None,
        generador_hipotesis=None,
        evaluador_evidencias=None,
        memoria=None,
        generador_soluciones=None
    ):
        componentes = {
            "motor_cognitivo": motor_cognitivo,
            "generador_hipotesis": generador_hipotesis,
            "evaluador_evidencias": evaluador_evidencias,
            "memoria": memoria,
            "generador_soluciones": generador_soluciones
        }


        metodos_requeridos = {
            "motor_cognitivo": ["explorar"],
            "generador_hipotesis": ["generar"],
            "evaluador_evidencias": ["evaluar"],
            "generador_soluciones": ["generar"],
            "memoria": ["consultar_acontecimientos"]
        }
        
        for nombre, componente in componentes.items():
 
            if componente is not None:
                for metodo in metodos_requeridos[nombre]:
                    if not callable(getattr(componente, metodo, None)):
                        raise TypeError(
                           f"{nombre} no implementa {metodo}"
                        )            

        for nombre, componente in componentes.items():

            if componente is not None:
                setattr(self, nombre, componente)
       
        return {
            "ok": True,
            "componentes_conectados": [
                 nombre
                 for nombre, componente in componentes.items()
                 if componente is not None
            ]
         }

    def _validar_componentes(self):

        requeridos = {
            "motor_cognitivo": "explorar",
            "generador_hipotesis": "generar",
            "evaluador_evidencias": "evaluar",
            "generador_soluciones": "generar"
        }

        faltantes = []

        for nombre, metodo in requeridos.items():

            componente = getattr(self, nombre, None)

            if componente is None:
                faltantes.append(nombre)
                continue

            if not callable(getattr(componente, metodo, None)):
                faltantes.append(nombre)

        return {
            "ok": len(faltantes) == 0,
            "faltantes": faltantes
        }

    def _validar_fuente(self, datos, nombre):

        if datos is None:
            return {}

        if not isinstance(datos, (dict, list)):
            raise ValueError(
                f"La fuente '{nombre}' debe ser un diccionario o una lista"
            )

        return copy.deepcopy(datos)

    def preparar_contexto(
        self,
        datos_actuales,
        historial,
        conocimientos_maestro
    ):

        actuales = self._validar_fuente(
            datos_actuales,
            "datos_actuales"
        )

        historicos = self._validar_fuente(
            historial,
            "historial"
        )

        conocimientos = self._validar_fuente(
            conocimientos_maestro,
            "conocimientos_maestro"
        )

        return {
            "datos_recibidos": {
                "contenido": actuales,
                "estado": "pendiente_de_verificacion"
            },

            "historial_recibido": {
                "contenido": historicos,
                "estado": "pendiente_de_analisis"
            },

            "conocimientos_maestro": {
                "contenido": conocimientos,
                "origen": "bia_maestro"
            },

            "interpretacion": {
                "observaciones": [],
                "hechos_verificados": [],
                "incertidumbres": []
            },

            "hipotesis": [],
            "evidencias": [],
            "conclusiones": []
        }

    def analizar(
        self,
        datos_actuales,
        historial,
        conocimientos_maestro
    ):

        validacion = self._validar_componentes()

        if not validacion["ok"]:
            return {
                "ok": False,
                "estado": "componentes_incompletos",
                "componentes_faltantes": validacion["faltantes"]
            }

        contexto = self.preparar_contexto(
            datos_actuales,
            historial,
            conocimientos_maestro
        )

        exploracion = self.motor_cognitivo.explorar(
            datos_actuales,
            historial
        )

        if not isinstance(exploracion, dict) or not exploracion.get("ok"):
            return {
                "ok": False,
                "estado": "error_en_exploracion",
                "detalle": exploracion
            }

        contexto["interpretacion"]["observaciones"] = (
            exploracion.get("observaciones", [])
        )

        contexto["interpretacion"]["incertidumbres"] = (
            exploracion.get("incertidumbres", [])
        )

        relaciones = exploracion.get("relaciones", [])

        conocimientos = contexto["conocimientos_maestro"]["contenido"]

        if isinstance(conocimientos, list):
            conocimientos = {
                "registros": conocimientos,
                "mecanismos_transformacion": [
                    x for x in conocimientos
                    if isinstance(x, dict) and (
                        "mecanismo" in str(x.get("tipo", "")).lower()
                        or "transformacion" in str(x.get("tipo", "")).lower()
                        or "intervencion" in str(x.get("tipo", "")).lower()
                    )
                ]
           }

        mecanismos_maestro = (
            conocimientos.get("mecanismos_transformacion", [])
            + conocimientos.get("mecanismos", [])
            + conocimientos.get("mecanismos_intervencion", [])
        )

        def normalizar_variable(nombre):
            nombre = str(nombre).strip().lower().split(".")[-1]
            nombre = nombre.split("[")[0]

            equivalencias = {
                "precio_producto": "precio",
                "costo_producto": "costo",
                "cantidad_producto": "cantidad",
                "stock": "cantidad",
                "inventario_total": "inventario",
                "inventario": "inventario",
                "ventas_dia": "ventas",
                "ventas_semana": "ventas",
                "ventas_mes": "ventas"
            }

            return equivalencias.get(nombre, nombre)

        relaciones_hipotesis = []

        for indice, relacion in enumerate(relaciones):

            if not isinstance(relacion, dict):
                continue

            variable_1 = relacion.get("variable_1")
            variable_2 = relacion.get("variable_2")

            if not variable_1 or not variable_2:
                continue

            adaptada = copy.deepcopy(relacion)

            relacion_id = (
                relacion.get("relacion_id")
                or relacion.get("id")
                or f"relacion-{indice}"
            )

            adaptada["id"] = relacion_id
            adaptada["relacion_id"] = relacion_id
            adaptada["variables"] = [variable_1, variable_2]

            candidatos = []

            variables_relacion = {
                normalizar_variable(variable_1),
                normalizar_variable(variable_2)
            }

            for mecanismo in mecanismos_maestro:

                if not isinstance(mecanismo, dict):
                    continue

                datos_mecanismo = mecanismo.get("datos", {})
                if not isinstance(datos_mecanismo, dict):
                    datos_mecanismo = {}

                objetivos = mecanismo.get(
                    "variables_objetivo",
                    datos_mecanismo.get("variables_objetivo", [])
                )

                if not isinstance(objetivos, list):
                    continue

                objetivos_normalizados = {
                    normalizar_variable(objetivo)
                    for objetivo in objetivos
                    if isinstance(objetivo, str) and objetivo.strip()
                }

                descripcion = (
                    mecanismo.get("descripcion")
                    or mecanismo.get("texto")
                )

                operacion = (
                    mecanismo.get("operacion")
                    or datos_mecanismo.get("operacion")
                )

                if (
                    variables_relacion.intersection(objetivos_normalizados)
                    and isinstance(descripcion, str)
                    and descripcion.strip()
                ):
                    candidato = copy.deepcopy(mecanismo)
                    candidato["descripcion"] = descripcion

                    if operacion:
                        candidato["operacion"] = operacion 
                        
                    candidato["relacion_id"] = relacion_id
                    candidatos.append(candidato)

            adaptada["mecanismos_candidatos"] = candidatos
            relaciones_hipotesis.append(adaptada)          

        contexto["relaciones"] = relaciones_hipotesis
        contexto["exploracion"] = exploracion

        historial = self._validar_fuente(historial, "historial")
       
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
                "datos": copy.deepcopy(datos_evento),
                "variables": list(datos_evento.keys()),
                "fecha": (
                    evento.get("fecha_evento")
                    or evento.get("fecha_registro")
                ),
                "contexto": {
                    "tipo_evento": evento.get("tipo"),
                    "fuente_evento_id": evento.get("fuente_evento_id")
                }
            })

        contexto["evidencias"] = evidencias  
        generacion = self.generador_hipotesis.generar(
            contexto["relaciones"],
            contexto
        )

        if not isinstance(generacion, dict) or not generacion.get("ok"):
            return {
                "ok": False,
                "estado": "error_en_generacion_hipotesis",
                "detalle": generacion
            }

        contexto["hipotesis"] = generacion.get("hipotesis", [])

        contexto["relaciones_sin_explicaciones"] = (
            generacion.get("relaciones_sin_explicaciones", [])
        )
      
        evaluaciones = []

        for hipotesis in contexto["hipotesis"]:

            relacion = hipotesis.get("relacion", {})
            entidad_id = str(relacion.get("entidad_id", ""))

            variables_hipotesis = {
                normalizar_variable(variable)
                for variable in relacion.get("variables", [])
            }

            evidencias_hipotesis = []

            for evidencia in evidencias:

                entidad_evidencia = str(
                    evidencia.get("entidad", {}).get("id", "")
                )

                variables_evidencia = {
                    normalizar_variable(variable)
                    for variable in evidencia.get("variables", [])
                }

                misma_entidad = (
                    entidad_id == "negocio"
                    or entidad_evidencia == entidad_id
                )

                mismas_variables = bool(
                    variables_hipotesis.intersection(variables_evidencia)
                )

                if misma_entidad and mismas_variables:
                    evidencias_hipotesis.append(evidencia)

            if entidad_id == "negocio":
                valores = dict(zip(
                    relacion.get("variables", []),
                    [relacion.get("valor_1"), relacion.get("valor_2")]
                ))

                if all(valor is not None for valor in valores.values()):
                    evidencias_hipotesis.append({
                        "id": f"observacion_actual_{hipotesis.get('id', '')}",
                        "fuente": "datos_actuales",
                        "entidad": {
                            "tipo": "negocio",
                            "id": "negocio"
                        },
                        "datos": valores,
                        "variables": list(valores.keys()),
                        "fecha": datetime.now().astimezone().isoformat(),
                        "contexto": {
                            "tipo_evento": "observacion_estado_actual",
                            "origen": "motor_cognitivo"
                        }
                    })

            evaluacion = self.evaluador_evidencias.evaluar(
                hipotesis,
                evidencias_hipotesis
            )

            if not isinstance(evaluacion, dict):
                return {
                    "ok": False,
                    "estado": "error_en_evaluacion",
                    "detalle": evaluacion
                }

            evaluaciones.append({
                "hipotesis_id": hipotesis.get("id"),
                "evaluacion": copy.deepcopy(evaluacion)
            })

            hipotesis["evaluacion"] = copy.deepcopy(evaluacion)

            nivel_respaldo = (
                evaluacion.get("respaldo", {}).get("nivel")
            )

            hipotesis["estado_evaluacion"] = (
                "pendiente_de_evidencias"
                if nivel_respaldo == "insuficiente"
                else "evaluada"
           )        

        contexto["evaluaciones"] = evaluaciones

        hipotesis_evaluadas = []

        for hipotesis in contexto["hipotesis"]:

            nivel = hipotesis.get(
                "evaluacion", {}
            ).get("respaldo", {}).get("nivel")

            if nivel in ("respaldo_documental", "parcial", "limitado"):
                
                hipotesis_evaluadas.append(
                    copy.deepcopy(hipotesis)
                )

        generacion_soluciones = {
            "ok": True,
            "total": 0,
            "soluciones": [],
            "estado": "sin_mecanismos_validos"
        }

        hay_mecanismos = any(
            isinstance(conocimientos.get(clave), list)
            and conocimientos.get(clave)
            for clave in (
                "mecanismos_transformacion",
                "mecanismos",
                "mecanismos_intervencion"
            )
        )

        if hipotesis_evaluadas:
            mecanismos_presentes = [
                h.get("mecanismo")
                for h in hipotesis_evaluadas
                if isinstance(h.get("mecanismo"), dict)
            ]

            if mecanismos_presentes:
                hay_mecanismos = True

        if hipotesis_evaluadas and hay_mecanismos:

            datos_negocio = (
                datos_actuales
                if isinstance(datos_actuales, dict)
                else {"registros": datos_actuales}
            )

            generacion_soluciones = self.generador_soluciones.generar(
                problema={
                    "exploracion": exploracion,
                    "investigacion": contexto
                },
                hipotesis=hipotesis_evaluadas,
                mecanismos_transformacion=(
                    conocimientos.get("mecanismos_transformacion", [])
                    + conocimientos.get("mecanismos", [])
                    + conocimientos.get("mecanismos_intervencion", [])
                ),
                datos_negocio=datos_negocio,
                conocimientos_maestro=conocimientos,
                relaciones=relaciones_hipotesis
            )

            if (
                not isinstance(generacion_soluciones, dict)
                or not generacion_soluciones.get("ok")
            ):
                return {
                    "ok": False,
                    "estado": "error_en_generacion_soluciones",
                    "detalle": generacion_soluciones
                }

        contexto["generacion_soluciones"] = generacion_soluciones

        resultado = {
            "ok": True,
            "estado": "analisis_completado",
            "contexto": contexto,
            "exploracion": exploracion,
            "relaciones": relaciones_hipotesis,
            "generacion_hipotesis": generacion,
            "hipotesis": contexto["hipotesis"],
            "evaluacion_evidencias": evaluaciones,
            "generacion_soluciones": generacion_soluciones,
            "investigaciones": [],
            "conclusiones": []
        }

        self.ultima_investigacion = resultado

        return resultado
