
import copy
import itertools
import uuid


class GeneradorSoluciones:

    OPERACIONES_GENERALES = {
        "ajustar": {
            "descripcion": "Modificar gradualmente una variable.",
            "efecto": "Cambiar el comportamiento o nivel de la variable."
        },
        "redistribuir": {
            "descripcion": "Redistribuir los recursos o elementos relacionados.",
            "efecto": "Modificar cómo se distribuyen los elementos."
        },
        "sustituir": {
            "descripcion": "Examinar la sustitución de un elemento por otro.",
            "efecto": "Cambiar el elemento que participa en el proceso."
        },
        "separar": {
            "descripcion": "Separar elementos o procesos que interactúan.",
            "efecto": "Reducir o modificar la interacción entre elementos."
        },
        "combinar": {
            "descripcion": "Combinar elementos o procesos compatibles.",
            "efecto": "Crear una interacción entre elementos."
        },
        "secuenciar": {
            "descripcion": "Modificar el orden de ejecución de un proceso.",
            "efecto": "Cambiar cuándo ocurre cada actividad."
        },
        "sincronizar": {
            "descripcion": "Coordinar temporalmente procesos relacionados.",
            "efecto": "Modificar la coordinación entre actividades."
        },
        "limitar": {
            "descripcion": "Establecer límites sobre una variable.",
            "efecto": "Evitar que la variable supere determinados límites."
        },
        "ampliar": {
            "descripcion": "Examinar la posibilidad de ampliar una variable.",
            "efecto": "Aumentar la capacidad o disponibilidad."
        }
    }

    def __init__(
        self,
        max_mecanismos_por_solucion=3,        
        max_alternativas=20,
        max_mecanismos_derivados=10,
        max_soluciones_totales=100
    ):

        limites = [
            max_mecanismos_por_solucion,
            max_alternativas,
            max_mecanismos_derivados,
            max_soluciones_totales
        ]

        for limite in limites:
            if (
                not isinstance(limite, int)
                or isinstance(limite, bool)
                or limite < 1
            ):
                raise ValueError(
                    "Los límites deben ser enteros positivos."
                )

        self.max_soluciones_totales = max_soluciones_totales

        self.hipotesis_pendientes = []

        self.alternativas_pendientes = {}
                        

        self.max_mecanismos = max_mecanismos_por_solucion
        self.max_alternativas = max_alternativas
        self.max_mecanismos_derivados = max_mecanismos_derivados

        self.ultima_generacion = []
        self.ultimo_analisis = []
        self.ultimos_mecanismos_derivados = []

    def _validar_lista(self, datos, nombre):

        if datos is None:
            return []

        if not isinstance(datos, list):
            raise ValueError(
                f"'{nombre}' debe ser una lista."
            )

        return copy.deepcopy(datos)

    def _validar_diccionario(self, datos, nombre):

        if datos is None:
            return {}

        if not isinstance(datos, dict):
            raise ValueError(
                f"'{nombre}' debe ser un diccionario."
            )

        return copy.deepcopy(datos)

    def _texto_valido(self, valor):

        return (
            isinstance(valor, str)
            and bool(valor.strip())
        )

    def _normalizar_textos(self, valores):

        if not isinstance(valores, list):
            return []

        resultado = []

        for valor in valores:

            if self._texto_valido(valor):
                valor = valor.strip()

                if valor not in resultado:
                    resultado.append(valor)

        return resultado

    def _obtener_variables(self, hipotesis):

        variables = set()

        relacionadas = hipotesis.get(
            "variables_relacionadas",
            []
        )

        variables.update(
            self._normalizar_textos(
                hipotesis.get("variables", [])
            )
        )

        variables.update(
            self._normalizar_textos(relacionadas)
        )

        relacion = hipotesis.get("relacion", {})

        if isinstance(relacion, dict):

            variables.update(
                self._normalizar_textos(
                    relacion.get("variables", [])
                )
            )

        return variables

    
    def _obtener_metadatos_variable(
        self,
        variable,
        relaciones,
        datos_negocio=None
    ):

        metadatos = []

        # Recuperar información existente en las relaciones.
        for relacion in relaciones:

            if not isinstance(relacion, dict):
                continue

            informacion = relacion.get("variables_info", {})

            if isinstance(informacion, dict):

                dato = informacion.get(variable)

                if isinstance(dato, dict):
                    metadatos.append(copy.deepcopy(dato))

            elif isinstance(informacion, list):

                for dato in informacion:

                    if (
                        isinstance(dato, dict)
                        and dato.get("nombre") == variable
                    ):
                        metadatos.append(copy.deepcopy(dato))

        if isinstance(datos_negocio, dict) and variable.startswith("integridad."):
            campo = variable.split(".", 1)[1]
            registro = datos_negocio.get("integridad", {})
            if isinstance(registro, dict) and campo in registro:
                metadatos.append({
                    "nombre": variable,
                    "valor": copy.deepcopy(registro[campo]),
                    "entidad": "integridad",
                    "indice": None,
                    "campo": campo,
                    "fuente": "datos_negocio"
               })

        # Recuperar el valor directamente de los datos del negocio.
        if isinstance(datos_negocio, dict) and "[" in variable:

            coleccion, _, resto = variable.partition("[")
            indice_texto, separador, campo = resto.partition("].")

            if separador and indice_texto.isdigit():

                registros = datos_negocio.get(coleccion, [])
                indice = int(indice_texto)

                if (
                    isinstance(registros, list)
                    and indice < len(registros)
                    and hasattr(registros[indice], "get")
                ):

                    registro = registros[indice]

                    if campo in registro:

                        metadatos.append({
                            "nombre": variable,
                            "valor": copy.deepcopy(registro[campo]),
                            "entidad": coleccion,
                            "indice": indice,
                            "campo": campo,                         
                            "entidad_id": str(next((v for k, v in registro.items() if k.endswith("_id") and k != "usuario_id" and k != "categoria_id"), "")),                          
                            "fuente": "datos_negocio"
                        })

        return metadatos

    def _analizar_historial(self, datos_negocio):

        ventas = datos_negocio.get("ventas", [])

        resumen = {
            "total_registros": len(ventas),
            "por_mes": {},
            "por_producto": {}
        }

        for venta in ventas:

            if not isinstance(venta, dict):
                continue

            fecha = venta.get("fecha")

            if not fecha:
                continue

            mes = str(fecha)[:7]

            producto = venta.get(
                "producto",
                venta.get("nombre_producto", "sin_nombre")
            )

            cantidad = venta.get("cantidad", 0)
            ingresos = venta.get("total", 0)
            ganancia = venta.get("ganancia", 0)

            try:
                cantidad = float(cantidad or 0)
                ingresos = float(ingresos or 0)
                ganancia = float(ganancia or 0)
            except (TypeError, ValueError):
                continue

            if mes not in resumen["por_mes"]:
                resumen["por_mes"][mes] = {
                    "ventas": 0,
                    "cantidad": 0,
                    "ingresos": 0,
                    "ganancias": 0
                }

            resumen["por_mes"][mes]["ventas"] += 1
            resumen["por_mes"][mes]["cantidad"] += cantidad
            resumen["por_mes"][mes]["ingresos"] += ingresos
            resumen["por_mes"][mes]["ganancias"] += ganancia

            if producto not in resumen["por_producto"]:
                resumen["por_producto"][producto] = {
                    "ventas": 0,
                    "cantidad": 0,
                    "ingresos": 0,
                    "ganancias": 0
                }

            if "por_mes" not in resumen["por_producto"][producto]:
                resumen["por_producto"][producto]["por_mes"] = {}

            if mes not in resumen["por_producto"][producto]["por_mes"]:
                resumen["por_producto"][producto]["por_mes"][mes] = {
                    "ventas": 0,
                    "cantidad": 0,
                    "ingresos": 0,
                    "ganancias": 0
                }

            resumen["por_producto"][producto]["ventas"] += 1
            resumen["por_producto"][producto]["cantidad"] += cantidad
            resumen["por_producto"][producto]["ingresos"] += ingresos
            resumen["por_producto"][producto]["ganancias"] += ganancia

            mensual = resumen["por_producto"][producto]["por_mes"][mes]
            mensual["ventas"] += 1
            mensual["cantidad"] += cantidad
            mensual["ingresos"] += ingresos
            mensual["ganancias"] += ganancia

        meses = sorted(resumen["por_mes"])

        comparaciones = []

        for anterior, actual in zip(meses, meses[1:]):

            datos_anterior = resumen["por_mes"][anterior]
            datos_actual = resumen["por_mes"][actual]

            comparaciones.append({
                "periodo_anterior": anterior,
                "periodo_actual": actual,
                "cambio_ingresos": round(
                    datos_actual["ingresos"] - datos_anterior["ingresos"], 2
                ),
                "cambio_ganancias": round(
                    datos_actual["ganancias"] - datos_anterior["ganancias"], 2
                ),
                "cambio_ventas": (
                    datos_actual["ventas"] - datos_anterior["ventas"]
                )
            })

        resumen["comparaciones"] = comparaciones

        comparaciones_producto = {}

        for producto, datos_producto in resumen["por_producto"].items():
            comparaciones_producto[producto] = []
            meses_producto = sorted(datos_producto["por_mes"])                              
        
            for anterior, actual in zip(meses_producto, meses_producto[1:]):               
                datos_anterior = datos_producto["por_mes"][anterior]                                
                datos_actual = datos_producto["por_mes"][actual]

                comparaciones_producto[producto].append({
                    "periodo_anterior": anterior,
                    "periodo_actual": actual,
                    "cambio_ventas": datos_actual.get("ventas", 0) - datos_anterior.get("ventas", 0),
                    "cambio_cantidad": datos_actual.get("cantidad", 0) - datos_anterior.get("cantidad", 0),
                    "cambio_ingresos": round(datos_actual.get("ingresos", 0) - datos_anterior.get("ingresos", 0), 2),
                    "cambio_ganancias": round(datos_actual.get("ganancias", 0) - datos_anterior.get("ganancias", 0), 2)
                })

        resumen["comparaciones_por_producto"] = comparaciones_producto

        return resumen
        

    def _analizar_causa(
        self,
        problema,
        hipotesis,
        datos_negocio,
        conocimientos_maestro,
        relaciones
    ):

        variables = self._obtener_variables(hipotesis)

        evaluacion = hipotesis.get("evaluacion", {})

        if not isinstance(evaluacion, dict):
            evaluacion = {}

        relaciones_relevantes = []

        for relacion in relaciones:

            if not isinstance(relacion, dict):
                continue

            variables_relacion = set(
                self._normalizar_textos(
                    relacion.get("variables", [])
                )
            )

            if variables.intersection(variables_relacion):

                entidades_variables = {
                    variable.partition("[")[0]
                    for variable in variables.intersection(variables_relacion)
                    if "[" in variable
                }

                entidades_relacion = {
                    variable.partition("[")[0]
                    for variable in variables_relacion
                    if "[" in variable
                }

                if entidades_variables.intersection(entidades_relacion):

                    relaciones_relevantes.append(
                        copy.deepcopy(relacion)
                    )

        metadatos_variables = {}

        for variable in variables:

            metadatos_variables[variable] = (
                self._obtener_metadatos_variable(
                    variable,
                    relaciones_relevantes,
                    datos_negocio 
                )
            )

        contexto_datos = {
             "productos": len(datos_negocio.get("productos", [])),
              "ventas": len(datos_negocio.get("ventas", [])),
              "variables_con_datos": sum(
                  bool(valor)
                  for valor in metadatos_variables.values()
              )
        }

        historial = self._analizar_historial(datos_negocio)

        preguntas = []

        if historial["comparaciones"]:
            preguntas.append(
                "Examinar los cambios históricos entre periodos "
                "y comprobar qué variables podrían explicarlos."
            )

        if not variables:

            preguntas.append(
                "No se identificaron variables relacionadas "
                "con la hipótesis."
            )

        if not hipotesis.get("explicacion_posible"):

            preguntas.append(
                "La explicación de la hipótesis necesita "
                "mayor desarrollo."
            )

        if not datos_negocio:

            preguntas.append(
                "Faltan datos actuales del negocio."
            )

        if not conocimientos_maestro:

            preguntas.append(
                "No se proporcionaron conocimientos de BIA Maestro."
            )

        if not relaciones_relevantes:

            preguntas.append(
                "No se encontraron relaciones estructuradas "
                "que permitan examinar la causa."
            )

        return {

            "problema": copy.deepcopy(problema),

            "hipotesis_id": hipotesis.get("id"),

            "evaluacion_evidencias": copy.deepcopy(evaluacion),

            "nivel_respaldo": evaluacion.get(
                "respaldo", {}
            ).get("nivel", "no_determinado"),

            "causa_propuesta": hipotesis.get(
                "explicacion_posible"
            ),

            "mecanismo_causal": copy.deepcopy(
                hipotesis.get("mecanismo", {})
            ),

            "variables_involucradas": sorted(variables),

            "metadatos_variables": metadatos_variables,

            "relaciones_relevantes": relaciones_relevantes,

            "contexto_datos": contexto_datos,

            "historial": historial,
            
            "preguntas_pendientes": preguntas

        }

    def _extraer_mecanismos_fuentes(
        self,
        mecanismos_transformacion,
        conocimientos_maestro,
        relaciones
    ):

        mecanismos = []

        mecanismos.extend(mecanismos_transformacion)

        claves_conocimiento = [
            "mecanismos_transformacion",
            "mecanismos",
            "mecanismos_intervencion"
        ]

        for clave in claves_conocimiento:

            encontrados = conocimientos_maestro.get(
                clave,
                []
            )

            if isinstance(encontrados, list):
                mecanismos.extend(encontrados)

        for relacion in relaciones:

            if not isinstance(relacion, dict):
                continue

            for clave in (
                "mecanismos_candidatos",
                "mecanismos_derivables"
            ):

                encontrados = relacion.get(clave, [])

                if isinstance(encontrados, list):
                    mecanismos.extend(encontrados)

        return mecanismos

    def _validar_mecanismos(self, mecanismos):

        validos = []
        identificadores = set()

        for mecanismo in mecanismos:

            if not isinstance(mecanismo, dict):
                continue

            mecanismo_id = mecanismo.get("id")

            operacion = mecanismo.get("operacion")

            if not self._texto_valido(mecanismo_id):
                continue

            if not self._texto_valido(operacion):
                continue

            descripcion = mecanismo.get("descripcion")

            if not self._texto_valido(descripcion):
                continue

            mecanismo["origen"] = mecanismo.get(
                "origen",
                "no_especificado"
            )

            mecanismo["justificacion"] = (
                descripcion.strip()
            )

            mecanismo_id = mecanismo_id.strip()

            if mecanismo_id in identificadores:
                continue

            identificadores.add(mecanismo_id)

            mecanismo["variables_objetivo"] = (
                self._normalizar_textos(
                    mecanismo.get("variables_objetivo", [])
                )
            )

            validos.append(mecanismo)

        return validos

    def _obtener_operaciones_permitidas(
        self,
        variable,
        metadatos,
        relaciones
    ):

        permitidas = []

        for dato in metadatos:

            operaciones = dato.get(
                "transformaciones_permitidas",
                []
            )

            permitidas.extend(
                self._normalizar_textos(operaciones)
            )

        for relacion in relaciones:

            operaciones = relacion.get(
                "transformaciones_permitidas",
                []
            )

            if not isinstance(operaciones, list):
                continue

            variables_relacion = set(
                self._normalizar_textos(
                    relacion.get("variables", [])
                )
            )

            if variable in variables_relacion:

                permitidas.extend(
                    self._normalizar_textos(operaciones)
                )

        resultado = []

        for operacion in permitidas:

            if (
                operacion in self.OPERACIONES_GENERALES
                and operacion not in resultado
            ):
                resultado.append(operacion)

        return resultado

    def _derivar_mecanismos(
        self,
        analisis,
        relaciones
    ):

        derivados = []
        variables = analisis["variables_involucradas"]

        for variable in variables:

            relaciones_validas = [
                r for r in relaciones
                if (
                    isinstance(r, dict)
                    and variable in r.get("variables", [])
                    and isinstance(
                        r.get("transformaciones_permitidas"),
                        list
                    )
                    and r.get("transformaciones_permitidas")
                )
                        ]

            if len(derivados) >= self.max_mecanismos_derivados:
                break

            metadatos = analisis[
                "metadatos_variables"
            ].get(variable, [])

            operaciones = self._obtener_operaciones_permitidas(
                variable,
                metadatos,
                relaciones_validas
            )

            if not operaciones:
                operaciones = list(
                    self.OPERACIONES_GENERALES.keys()
                )

            for operacion in operaciones:

                if len(derivados) >= self.max_mecanismos_derivados:
                    break

                definicion = self.OPERACIONES_GENERALES[
                    operacion
                ]

                descripciones = []

                for dato in metadatos:

                    descripcion = dato.get("descripcion")

                    if self._texto_valido(descripcion):
                        descripciones.append(descripcion)

                mecanismos = []

                for relacion in analisis["relaciones_relevantes"]:

                    if variable in relacion.get("variables", []):

                        mecanismos.append(
                            relacion.get("id")
                        )

                derivados.append({

                    "id": str(uuid.uuid4()),

                    "operacion": operacion,

                    "descripcion": (
                        f"{definicion['descripcion']} "
                        f"Variable involucrada: {variable}."
                    ),

                    "variables_objetivo": [variable],

                    "justificacion": (
                        f"La intervención consiste en {operacion} "
                        f"la variable '{variable}'. "
                        + (
                            "Se apoya en los metadatos disponibles: "
                            + "; ".join(descripciones)
                            if descripciones
                            else
                            "Es una intervención candidata que "
                            "requiere validación con evidencia."
                        )
                    ),                    

                    "fundamento_variable": descripciones,

                    "efectos_esperados": [
                        definicion["efecto"]
                    ],

                    "condiciones": [
                        "Comprobar que la variable puede modificarse.",
                        "Identificar los límites y recursos disponibles.",
                        "Examinar los efectos sobre otras variables."
                    ],

                    "relaciones_origen": mecanismos,

                    "origen": "derivacion_propia",

                    "estado": "candidato_no_validado",

                    "conflictos_con": [],

                    "procedencia": {
                        "hipotesis_id": analisis["hipotesis_id"],
                        "variable_origen": variable,
                        "operacion_generadora": operacion
                    }

                })

        return derivados

    def _examinar_mecanismo(
        self,
        mecanismo,
        variables,
        restricciones
    ):

        objetivos = set(
            self._normalizar_textos(
                mecanismo.get("variables_objetivo", [])
            )
        )

        coincidencias = variables.intersection(objetivos)

        observaciones = []

        justificacion = mecanismo.get(
            "justificacion",
            ""
        )

        condiciones = mecanismo.get(
            "condiciones",
            []
        )

        efectos = mecanismo.get(
            "efectos_esperados",
            []
        )

        if not coincidencias:

            observaciones.append(
                "No existe una conexión identificada "
                "con las variables de la hipótesis."
            )

        if not self._texto_valido(justificacion):

            observaciones.append(
                "Falta justificar el funcionamiento del mecanismo."
            )

        if not condiciones:

            observaciones.append(
                "No se especificaron condiciones necesarias."
            )

        if not efectos:

            observaciones.append(
                "No se especificaron efectos esperados."
            )

        restricciones_declaradas = mecanismo.get(
            "restricciones_relevantes",
            []
        )

        if not isinstance(restricciones_declaradas, list):
            restricciones_declaradas = []

        restricciones_detectadas = []

        for nombre in restricciones_declaradas:

            if nombre in restricciones:

                restricciones_detectadas.append({
                    "nombre": nombre,
                    "valor": copy.deepcopy(
                        restricciones[nombre]
                    )
                })

        return {

            "mecanismo_id": mecanismo.get("id"),

            "variables_objetivo": sorted(objetivos),

            "variables_conectadas": sorted(coincidencias),

            "condiciones": copy.deepcopy(condiciones),

            "efectos_esperados": copy.deepcopy(efectos),

            "justificacion": justificacion,

            "restricciones_detectadas": restricciones_detectadas,

            "observaciones": observaciones

        }

    def _buscar_contradicciones(self, mecanismos):

        ids = {
            mecanismo.get("id")
            for mecanismo in mecanismos
        }

        contradicciones = []

        for mecanismo in mecanismos:

            conflictos = mecanismo.get(
                "conflictos_con",
                []
            )

            if not isinstance(conflictos, list):
                continue

            for conflicto in conflictos:

                if conflicto in ids:

                    contradicciones.append({

                        "mecanismo": mecanismo.get("id"),

                        "conflicto": conflicto,

                        "motivo": (
                            "Los mecanismos declaran "
                            "incompatibilidad entre sí."
                        )

                    })

        return contradicciones

    def _crear_alternativa(
        self,
        problema,
        hipotesis,
        mecanismos,
        analisis,
        contexto,
        examenes 
    ):

        variables = set(
            analisis["variables_involucradas"]
        )

        examinados = [
            examenes[mecanismo["id"]]
            for mecanismo in mecanismos
        ]

        contradicciones = self._buscar_contradicciones(
            mecanismos
        )

        observaciones = []

        nivel_respaldo = analisis.get(
            "nivel_respaldo",
            "no_determinado"        
        )

        if nivel_respaldo in (         
            "insuficiente",
            "conflictivo",
            "sin_respaldo_identificado"
        ):
            observaciones.append(            
                "La hipótesis tiene respaldo insuficiente "
                "o presenta conflictos. La solución requiere "
                "investigación adicional antes de considerarse viable."
        )

        for mecanismo in examinados:
            observaciones.extend(
                mecanismo["observaciones"]
            )

        observaciones.extend(
            contradiccion["motivo"]
            for contradiccion in contradicciones
        )

        preguntas = list(
            analisis["preguntas_pendientes"]
        )

        for mecanismo in examinados:

            if not mecanismo["condiciones"]:

                preguntas.append(
                    "¿Qué condiciones necesita el mecanismo "
                    f"{mecanismo['mecanismo_id']}?"
                )

            if not mecanismo["efectos_esperados"]:

                preguntas.append(
                    "¿Qué consecuencias produciría el mecanismo "
                    f"{mecanismo['mecanismo_id']}?"
                )

        evidencias_necesarias = []

        if nivel_respaldo == "insuficiente":
            evidencias_necesarias.append(
                "Obtener más evidencias evaluables para "
                "examinar la hipótesis."
        )

        elif nivel_respaldo == "conflictivo":
            evidencias_necesarias.append(
                "Investigar las contradicciones detectadas "
                "y determinar por qué las evidencias discrepan."
            )

        elif nivel_respaldo == "sin_respaldo_identificado":
            evidencias_necesarias.append(
                "Buscar evidencias directamente relacionadas "
                "con las variables y la hipótesis."
            )

        elif nivel_respaldo == "limitado":
            evidencias_necesarias.append(
                "Obtener evidencias de fuentes independientes "
                "para ampliar el respaldo."
            )

        elif nivel_respaldo == "parcial":
            evidencias_necesarias.append(
                "Completar las evidencias parciales para "
                "mejorar la evaluación de la hipótesis."
            )

        elif nivel_respaldo == "respaldo_documental":
            evidencias_necesarias.append(
                "Investigar las relaciones causales y comprobar "
                "si la hipótesis explica los resultados observados."
            )

        for variable in sorted(variables):
            evidencias_necesarias.append(
                f"Obtener datos históricos comparables de '{variable}' "
                "para comprobar su comportamiento."
            )

        evidencias_necesarias = list(
            dict.fromkeys(evidencias_necesarias)
        )

        return {

            "id": str(uuid.uuid4()),

            "problema": copy.deepcopy(problema),

            "hipotesis_id": hipotesis.get("id"),            

            "nivel_respaldo": analisis.get(
                "nivel_respaldo",
                "no_determinado"
            ),

            "causa_investigada": analisis,

            "mecanismos": copy.deepcopy(mecanismos),

            "razonamiento_generativo": {

                "variables_intervenidas": sorted({
                    variable
                    for mecanismo in examinados
                    for variable in mecanismo["variables_objetivo"]
                }),

                "cadena_de_razonamiento": [
                    {
                        "etapa": "analisis_de_causa",
                        "contenido": analisis
                    },
                    {
                        "etapa": "examen_de_intervenciones",
                        "contenido": copy.deepcopy(examinados)
                    }
                ],

                "fundamento": [
                    mecanismo["justificacion"].strip()
                    for mecanismo in mecanismos
                    if self._texto_valido(
                        mecanismo.get("justificacion")
                    )
                ],
                    
                "origenes": [
                    mecanismo.get("origen", "no_especificado")
                    for mecanismo in mecanismos
                ]

            },

            "contexto": contexto,

            "consecuencias_previstas": [
                efecto
                for mecanismo in examinados
                for efecto in mecanismo["efectos_esperados"]
            ],

            "propuesta": {
                "tipo": "exploratoria",
                "acciones": [
                    {
                        "operacion": mecanismo.get("operacion"),
                        "variable": variable,
                        "justificacion": mecanismo.get("justificacion"),
                        "condiciones_previas": mecanismo.get("condiciones", [])
                    }
                    for mecanismo in mecanismos
                    for variable in mecanismo.get("variables_objetivo", [])
                ],
                "datos_observados": [
                    {
                        "entidad_id": r.get("entidad_id"),
                        "variable_1": r.get("variable_1"),
                        "valor_1": str(r.get("valor_1")),
                        "variable_2": r.get("variable_2"),
                        "valor_2": str(r.get("valor_2")),
                        "estado": r.get("estado"),
                        "causalidad_confirmada": r.get("causalidad_confirmada", False)
                    }
                    for r in analisis.get("relaciones_relevantes", [])
                ],
                "validacion_necesaria": evidencias_necesarias,
                "requiere_aprobacion": True
            },

            "riesgos": observaciones,

            "contradicciones": contradicciones,

            "preguntas_pendientes": list(dict.fromkeys(preguntas)),

            "evidencias_necesarias": evidencias_necesarias,  

            "tipo": "exploratoria",

            "descripcion": (
                analisis.get("causa_propuesta")
                or "Alternativa exploratoria pendiente de validación."
            ),

            "acciones": [
                {
                    "operacion": mecanismo.get("operacion"),
                    "variable": variable,
                    "justificacion": mecanismo.get("justificacion"),
                    "condiciones_previas": mecanismo.get("condiciones", [])
                }
                for mecanismo in mecanismos
                for variable in mecanismo.get("variables_objetivo", [])
            ],

            "fundamento": [
                mecanismo["justificacion"].strip()
                for mecanismo in mecanismos
                if self._texto_valido(
                    mecanismo.get("justificacion")
                )
            ],

            "validaciones": copy.deepcopy(evidencias_necesarias),

            "estado": "pendiente_de_investigacion",

            "certeza": "indeterminada"

        }

    def _generar_alternativas(
        self,
        problema,
        hipotesis,
        mecanismos,
        analisis,
        contexto
    ):

        variables = set(
            analisis["variables_involucradas"]
        )

        equivalencias = {
            "ventas_dia": "ventas",
            "ventas_semana": "ventas",
            "ventas_mes": "ventas"
        }

        candidatos = []
        coberturas = {}
        examenes = {} 

        for mecanismo in mecanismos:

            examen = self._examinar_mecanismo(
                mecanismo,
                variables,
                contexto["restricciones"]
            )

            examenes[mecanismo["id"]] = examen

            objetivos = set(
                examen["variables_objetivo"]
            )

            cobertura = objetivos | {
                variable
                for variable in variables
                if equivalencias.get(variable) in objetivos
            }

            if variables.intersection(cobertura):

                candidatos.append(mecanismo)

                coberturas[mecanismo["id"]] = cobertura

        alternativas = []
        combinaciones_vistas = set()

        candidatos = candidatos[:10]

        limite = min(
            self.max_mecanismos,
            len(candidatos)
        )

        for cantidad in range(1, limite + 1):

            for combinacion in itertools.combinations(
                candidatos,
                cantidad
            ):

                if len(alternativas) >= self.max_alternativas:
                    return alternativas

                if self._buscar_contradicciones(combinacion):
                    continue

                cobertura_total = set()

                for mecanismo in combinacion:
                    cobertura_total.update(
                        coberturas[mecanismo["id"]]
                    )

                if not variables.intersection(cobertura_total):
                    continue

                clave = tuple(sorted(m["id"] for m in combinacion))
                if clave in combinaciones_vistas:
                    continue
                combinaciones_vistas.add(clave)

                alternativas.append(
                    self._crear_alternativa(
                        problema,
                        hipotesis,
                        list(combinacion),
                        analisis,
                        contexto,
                        examenes 
                    )
                )

        return alternativas        
                        

    def generar(
        self,
        problema,
        hipotesis,
        mecanismos_transformacion=None,
        datos_negocio=None,
        conocimientos_maestro=None,
        relaciones=None,
        restricciones=None
    ):

        problema = self._validar_diccionario(
            problema,
            "problema"
        )

        hipotesis = self._validar_lista(
            hipotesis,
            "hipotesis"
        )

        mecanismos_transformacion = self._validar_lista(
            mecanismos_transformacion,
            "mecanismos_transformacion"
        )

        datos_negocio = self._validar_diccionario(
            datos_negocio,
            "datos_negocio"
        )

        conocimientos_maestro = self._validar_diccionario(
            conocimientos_maestro,
            "conocimientos_maestro"
        )

        relaciones = self._validar_lista(
            relaciones,
            "relaciones"
        )

        restricciones = self._validar_diccionario(
            restricciones,
            "restricciones"
        )

        contexto = {

            "datos_negocio": datos_negocio,

            "conocimientos_maestro": conocimientos_maestro,

            "relaciones": relaciones,

            "restricciones": restricciones

        }

        soluciones = []

        for hipotesis_id in list(self.alternativas_pendientes):

            restantes = self.alternativas_pendientes.pop(
                hipotesis_id
            )

            espacio = (
                self.max_soluciones_totales - len(soluciones)
            )

            soluciones.extend(restantes[:espacio])

            if len(restantes) > espacio:
                self.alternativas_pendientes[hipotesis_id] = (
                    restantes[espacio:]
                )

            if len(soluciones) >= self.max_soluciones_totales:
                break
        analisis_hipotesis = []
        hipotesis_sin_mecanismos = []
        todos_los_derivados = []

        mecanismos_fuentes = self._extraer_mecanismos_fuentes(
            mecanismos_transformacion,
            conocimientos_maestro,
            relaciones
        )

        mecanismos_fuentes = self._validar_mecanismos(
            mecanismos_fuentes
        )

        pendientes = self.hipotesis_pendientes + hipotesis
        self.hipotesis_pendientes = []

        for indice, hipotesis_actual in enumerate(pendientes):

            if len(soluciones) >= self.max_soluciones_totales:
                self.hipotesis_pendientes.extend(
                    pendientes[indice:]
                )
                break            

            if not isinstance(hipotesis_actual, dict):
                continue

            hipotesis_id = hipotesis_actual.get("id")

            if not self._texto_valido(hipotesis_id):
                continue

            analisis = self._analizar_causa(
                problema,
                hipotesis_actual,
                datos_negocio,
                conocimientos_maestro,
                relaciones
            )

            analisis_hipotesis.append(
                copy.deepcopy(analisis)
            )

            derivados = self._derivar_mecanismos(
                analisis,
                analisis["relaciones_relevantes"]
            )

            todos_los_derivados.extend(derivados)

            mecanismos_completos = (
                self._validar_mecanismos(
                    mecanismos_fuentes + derivados
                )
            )

            alternativas = self._generar_alternativas(
                problema,
                hipotesis_actual,
                mecanismos_completos,
                analisis,
                contexto
            )

            if not alternativas:

                hipotesis_sin_mecanismos.append({

                    "hipotesis_id": hipotesis_id,

                    "estado": "sin_mecanismos_suficientes",

                    "motivo": (
                        "No se encontraron mecanismos con conexión "
                        "identificable o no existen datos estructurados "
                        "suficientes para derivar intervenciones."
                    )

                })

                continue

            espacio_disponible = (
                self.max_soluciones_totales - len(soluciones)
            )

            soluciones.extend(
                alternativas[:espacio_disponible]
            )

            if len(alternativas) > espacio_disponible:
                self.alternativas_pendientes[hipotesis_id] = (
                    alternativas[espacio_disponible:]
                )

        self.ultima_generacion = copy.deepcopy(
            soluciones
        )

        self.ultimo_analisis = copy.deepcopy(
            analisis_hipotesis
        )

        self.ultimos_mecanismos_derivados = copy.deepcopy(
            todos_los_derivados
        )

        return {

            "ok": True,

            "total": len(soluciones),

            "soluciones": soluciones,

            "analisis_hipotesis": analisis_hipotesis,

            "mecanismos_derivados": todos_los_derivados,

            "total_mecanismos_derivados": len(
                todos_los_derivados
            ),

            "hipotesis_sin_mecanismos": (
                hipotesis_sin_mecanismos
            )

        }
