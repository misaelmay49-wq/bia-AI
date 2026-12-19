import copy
import hashlib
import json
import math

from datetime import datetime, timezone
from collections import defaultdict


class EvaluadorEvidencias:

    VERSION = "2.0.0"

    DIRECCIONES = {
        "favorable",
        "contraria",
        "neutral",
        "desconocida"
    }

    TIPOS_RELACION = {
        "directa",
        "indirecta",
        "correlacional",
        "temporal",
        "experimental",
        "desconocida"
    }

    DIMENSIONES_CALIDAD = (
        "confiabilidad",
        "relevancia",
        "integridad",
        "representatividad",
        "verificabilidad"
    )

    def __init__(
        self,
        antiguedad_referencia_dias=365,
        minimo_fuentes_independientes=2,
        minimo_evidencias_evaluables=1,
        max_historial_evaluaciones=1000
    ):

        parametros = {
            "antiguedad_referencia_dias": antiguedad_referencia_dias,
            "minimo_fuentes_independientes": minimo_fuentes_independientes,
            "minimo_evidencias_evaluables": minimo_evidencias_evaluables,
            "max_historial_evaluaciones": max_historial_evaluaciones
        }

        for nombre, valor in parametros.items():

            if (
                not isinstance(valor, int)
                or isinstance(valor, bool)
                or valor < 1
            ):
                raise ValueError(
                    f"{nombre} debe ser un entero positivo."
                )

        self.antiguedad_referencia_dias = (
            antiguedad_referencia_dias
        )

        self.minimo_fuentes_independientes = (
            minimo_fuentes_independientes
        )

        self.minimo_evidencias_evaluables = (
            minimo_evidencias_evaluables
        )

        self.max_historial_evaluaciones = (
            max_historial_evaluaciones
        )

        self.estado = "preparado"

        self.ultima_evaluacion = None

        self.historial_evaluaciones = []

        self.aprendizajes = []

    # =====================================================
    # 1. VALIDACIONES GENERALES
    # =====================================================

    def _es_texto(self, valor):

        return (
            isinstance(valor, str)
            and bool(valor.strip())
        )

    def _numero(self, valor):

        if isinstance(valor, bool):
            return None

        try:

            numero = float(valor)

            if math.isfinite(numero):
                return numero

        except (TypeError, ValueError):
            pass

        return None

    def _lista(self, valor, nombre):

        if valor is None:
            return []

        if not isinstance(valor, list):
            raise ValueError(
                f"{nombre} debe ser una lista."
            )

        return copy.deepcopy(valor)

    def _diccionario(self, valor, nombre):

        if valor is None:
            return {}

        if not isinstance(valor, dict):
            raise ValueError(
                f"{nombre} debe ser un diccionario."
            )

        return copy.deepcopy(valor)

    def _serializar(self, valor):

        try:

            return json.dumps(
                valor,
                sort_keys=True,
                ensure_ascii=False,
                default=str
            )

        except (TypeError, ValueError):

            return repr(valor)

    def _firma(self, valor):

        contenido = self._serializar(valor)

        return hashlib.sha256(
            contenido.encode("utf-8")
        ).hexdigest()

    def _fecha(self, valor):

        if isinstance(valor, datetime):
            fecha = valor

        elif isinstance(valor, str):

            try:

                fecha = datetime.fromisoformat(
                    valor.replace("Z", "+00:00")
                )

            except ValueError:
                return None

        else:
            return None

        if fecha.tzinfo is None:
            return None

        return fecha.astimezone(timezone.utc)

    # =====================================================
    # 2. NORMALIZACIÓN DE EVIDENCIAS
    # =====================================================

    def _normalizar_evidencia(self, evidencia):

        if not isinstance(evidencia, dict):
            return None

        resultado = copy.deepcopy(evidencia)

        resultado["id"] = (
            str(resultado["id"])
            if self._es_texto(resultado.get("id"))
            else self._firma(resultado)
        )

        direccion = resultado.get(
            "direccion",
            "desconocida"
        )

        if direccion not in self.DIRECCIONES:
            direccion = "desconocida"

        resultado["direccion"] = direccion

        tipo_relacion = resultado.get(
            "tipo_relacion",
            "desconocida"
        )

        if tipo_relacion not in self.TIPOS_RELACION:
            tipo_relacion = "desconocida"

        resultado["tipo_relacion"] = tipo_relacion

        if not isinstance(resultado.get("datos"), dict):
            resultado["datos"] = {}

        if not isinstance(resultado.get("calidad"), dict):
            resultado["calidad"] = {}

        if not isinstance(resultado.get("contexto"), dict):
            resultado["contexto"] = {}

        resultado["observaciones_evaluacion"] = []

        return resultado

    # =====================================================
    # 3. IDENTIDAD Y DEPENDENCIA DE FUENTES
    # =====================================================

    def _identidad_fuente(self, evidencia):

        fuente_id = evidencia.get("fuente_id")

        if self._es_texto(fuente_id):
            return fuente_id.strip()

        fuente = evidencia.get("fuente")

        if self._es_texto(fuente):
            return fuente.strip()

        return None

    def _grupo_dependencia(self, evidencia):

        grupo = evidencia.get("grupo_dependencia")

        if self._es_texto(grupo):
            return grupo.strip()

        fuente = self._identidad_fuente(evidencia)

        return fuente

    def _analizar_fuentes(self, evidencias):

        fuentes = defaultdict(list)
        grupos = defaultdict(list)

        sin_identidad = []

        for evidencia in evidencias:

            identidad = self._identidad_fuente(
                evidencia
            )

            grupo = self._grupo_dependencia(
                evidencia
            )

            if identidad is None:
                sin_identidad.append(evidencia["id"])
            else:
                fuentes[identidad].append(
                    evidencia["id"]
                )

            if grupo is not None:
                grupos[grupo].append(
                    evidencia["id"]
                )

        independientes = [
            grupo
            for grupo in grupos
            if grupos[grupo]
        ]

        return {

            "fuentes_identificadas": {
                fuente: ids
                for fuente, ids in fuentes.items()
            },

            "grupos_dependencia": {
                grupo: ids
                for grupo, ids in grupos.items()
            },

            "total_fuentes_identificadas": len(fuentes),

            "total_grupos_independientes": len(independientes),

            "evidencias_sin_fuente": sin_identidad,

            "advertencia": (
                "La independencia se estima mediante los metadatos "
                "de procedencia. No puede demostrarse únicamente "
                "a partir de identificadores."
            )

        }

    # =====================================================
    # 4. CALIDAD Y FIABILIDAD
    # =====================================================

    def _evaluar_calidad(self, evidencia):

        calidad = evidencia["calidad"]

        dimensiones = {}

        observaciones = []

        valores = []

        for dimension in self.DIMENSIONES_CALIDAD:

            valor = self._numero(
                calidad.get(dimension)
            )

            if valor is None:

                dimensiones[dimension] = None

                observaciones.append(
                    f"No hay información para evaluar {dimension}."
                )

                continue

            if not 0 <= valor <= 1:

                dimensiones[dimension] = None

                observaciones.append(
                    f"{dimension} está fuera del intervalo 0-1."
                )

                continue

            dimensiones[dimension] = valor
            valores.append(valor)

        if valores:

            promedio = sum(valores) / len(valores)

            if promedio >= 0.80:
                nivel = "alta"

            elif promedio >= 0.60:
                nivel = "media"

            elif promedio >= 0.40:
                nivel = "baja"

            else:
                nivel = "muy_baja"

        else:

            promedio = None
            nivel = "desconocida"

        fecha = self._fecha(
            evidencia.get("fecha")
        )

        antiguedad = None

        if fecha is None:

            observaciones.append(
                "No existe una fecha verificable con zona horaria."
            )

        else:

            ahora = datetime.now(timezone.utc)

            antiguedad = max(
                0,
                (ahora - fecha).total_seconds() / 86400
            )

            if antiguedad > self.antiguedad_referencia_dias:

                observaciones.append(
                    "La evidencia supera la antigüedad de referencia."
                )

        fuente = self._identidad_fuente(
            evidencia
        )

        if fuente is None:

            observaciones.append(
                "No se identificó la procedencia de la evidencia."
            )

        return {

            "nivel": nivel,

            "puntuacion_media": (
                round(promedio, 4)
                if promedio is not None
                else None
            ),

            "dimensiones": dimensiones,

            "antiguedad_dias": (
                round(antiguedad, 2)
                if antiguedad is not None
                else None
            ),

            "fuente_identificada": fuente is not None,

            "observaciones": observaciones

        }

    # =====================================================
    # 5. DUPLICADOS
    # =====================================================

    def _firma_evidencia(self, evidencia):

        contenido = {
            "fuente_id": evidencia.get("fuente_id"),
            "fuente": evidencia.get("fuente"),
            "tipo": evidencia.get("tipo"),
            "descripcion": evidencia.get("descripcion"),
            "datos": evidencia.get("datos"),
            "direccion": evidencia.get("direccion"),
            "fecha": evidencia.get("fecha"),
            "contexto": evidencia.get("contexto")
        }

        return self._firma(contenido)

    def _detectar_duplicados(self, evidencias):

        vistos = {}

        validas = []

        duplicados = []

        for evidencia in evidencias:

            firma = self._firma_evidencia(
                evidencia
            )

            if firma in vistos:

                duplicados.append({

                    "evidencia_id": evidencia["id"],

                    "duplicado_de": vistos[firma]

                })

                continue

            vistos[firma] = evidencia["id"]

            validas.append(evidencia)

        return validas, duplicados

    # =====================================================
    # 6. ANÁLISIS TEMPORAL
    # =====================================================

    def _analizar_temporalidad(self, evidencias):

        registros = []

        fechas_invalidas = []

        ahora = datetime.now(timezone.utc)

        for evidencia in evidencias:

            fecha = self._fecha(
                evidencia.get("fecha")
            )

            if fecha is None:

                fechas_invalidas.append(
                    evidencia["id"]
                )

                continue

            registros.append({

                "id": evidencia["id"],

                "fecha": fecha,

                "direccion": evidencia["direccion"]

            })

        registros.sort(
            key=lambda r: r["fecha"]
        )

        return {

            "orden_cronologico": [
                {
                    "id": r["id"],
                    "fecha": r["fecha"].isoformat(),
                    "direccion": r["direccion"]
                }
                for r in registros
            ],

            "fechas_invalidas": fechas_invalidas,

            "total_fechas_validas": len(registros),

            "fecha_analisis": ahora.isoformat(),

            "limitacion": (
                "La secuencia temporal no demuestra causalidad."
            )

        }

    # =====================================================
    # 7. CONTRADICCIONES
    # =====================================================

    def _mismo_contexto(self, primero, segundo):

        contexto_1 = primero.get("contexto", {})
        contexto_2 = segundo.get("contexto", {})

        if not contexto_1 or not contexto_2:
            return True

        for clave in set(contexto_1).intersection(contexto_2):

            if contexto_1[clave] != contexto_2[clave]:
                return False

        return True

    def _detectar_contradicciones(self, evidencias):

        contradicciones = []

        for i, primero in enumerate(evidencias):

            datos_1 = primero.get("datos", {})

            for segundo in evidencias[i + 1:]:

                if not self._mismo_contexto(
                    primero,
                    segundo
                ):
                    continue

                datos_2 = segundo.get("datos", {})

                for variable in set(datos_1).intersection(datos_2):

                    valor_1 = datos_1[variable]
                    valor_2 = datos_2[variable]

                    direccion_1 = primero["direccion"]
                    direccion_2 = segundo["direccion"]

                    valores_diferentes = (
                        self._serializar(valor_1)
                        != self._serializar(valor_2)
                    )

                    direcciones_opuestas = (
                        direccion_1 in ("favorable", "contraria")
                        and direccion_2 in ("favorable", "contraria")
                        and direccion_1 != direccion_2
                    )

                    if (
                        valores_diferentes
                        and direcciones_opuestas
                    ):

                        contradicciones.append({

                            "variable": variable,

                            "evidencia_1": primero["id"],

                            "evidencia_2": segundo["id"],

                            "valor_1": copy.deepcopy(valor_1),

                            "valor_2": copy.deepcopy(valor_2),

                            "motivo": (
                                "Las evidencias presentan valores "
                                "diferentes y respaldos opuestos."
                            ),

                            "requiere_revision": True

                        })

        return contradicciones

    # =====================================================
    # 8. CLASIFICACIÓN DE EVIDENCIA
    # =====================================================

    def _clasificar_evidencias(self, evidencias):

        grupos = {
            "favorable": [],
            "contraria": [],
            "neutral": [],
            "desconocida": [],
            "directa": [],
            "indirecta": [],
            "correlacional": [],
            "experimental": [],
            "temporal": []
        }

        evaluaciones = []

        for evidencia in evidencias:

            calidad = self._evaluar_calidad(
                evidencia
            )

            evaluaciones.append({

                "evidencia_id": evidencia["id"],

                "direccion": evidencia["direccion"],

                "tipo_relacion": evidencia["tipo_relacion"],

                "calidad": calidad

            })

            grupos[evidencia["direccion"]].append(
                evidencia["id"]
            )

            if evidencia["tipo_relacion"] in (
                "directa",
                "indirecta",
                "correlacional",
                "experimental",
                "temporal"
            ):

                grupos[evidencia["tipo_relacion"]].append(
                    evidencia["id"]
                )

        return {

            "grupos": grupos,

            "evaluaciones": evaluaciones

        }

    # =====================================================
    # 9. ANÁLISIS DE RELACIONES CAUSALES
    # =====================================================

    def _analizar_causalidad(self, evidencias):

        tipos = defaultdict(list)

        limitaciones = []

        for evidencia in evidencias:

            tipo = evidencia["tipo_relacion"]

            tipos[tipo].append(
                evidencia["id"]
            )

        if tipos["correlacional"]:

            limitaciones.append(
                "La correlación no demuestra que una variable "
                "provoque cambios en otra."
            )

        if tipos["temporal"]:

            limitaciones.append(
                "La precedencia temporal no demuestra causalidad."
            )

        if not tipos["experimental"]:

            limitaciones.append(
                "No se identificó evidencia experimental "
                "en los registros examinados."
            )

        if not tipos["directa"]:

            limitaciones.append(
                "No se identificó evidencia clasificada como directa."
            )

        if not tipos["desconocida"]:

            evaluacion = "relaciones_clasificadas"

        else:

            evaluacion = "clasificacion_incompleta"

        return {

            "evidencia_por_tipo": dict(tipos),

            "estado": evaluacion,

            "causalidad_demostrada": False,

            "limitaciones": limitaciones,

            "advertencia": (
                "Esta evaluación no sustituye un diseño causal "
                "ni demuestra mecanismos de causa y efecto."
            )

        }

    # =====================================================
    # 10. COMPARACIÓN DE HIPÓTESIS ALTERNATIVAS
    # =====================================================

    
    
    def _comparar_hipotesis(
        self,
        hipotesis,
        alternativas,
        evidencias
    ):

        comparaciones = []

        todas = [hipotesis] + (
            alternativas if isinstance(alternativas, list) else []
        )

        metadatos = {
            "contexto", "unidad", "fuente", "fuente_id",
            "fecha", "id", "tipo", "direccion",
            "tipo_relacion", "calidad", "observaciones",
            "grupo_dependencia"
        }

        for candidata in todas:

            if not isinstance(candidata, dict):
                continue

            variables = candidata.get(
                "variables_relacionadas", []
            )

            if not isinstance(variables, (list, tuple, set)):
                variables = []

            variables = {
                str(v).strip().lower()
                for v in variables
                if v is not None and str(v).strip()
            }

            directas = []
            parciales = []
            insuficientes = []

            detalles_calidad = []

            for evidencia in evidencias:

                if not isinstance(evidencia, dict):
                    continue

                evidencia_id = evidencia.get("id")

                if evidencia_id is None:
                    continue

                datos = evidencia.get("datos", {})

                if not isinstance(datos, dict):
                    datos = {}

                variables_evidencia = set()
                valores_validos = set()

                variable_principal = evidencia.get("variable")

                if self._es_texto(variable_principal):
                    variables_evidencia.add(
                        variable_principal.strip().lower()
                    )

                for campo in (
                    "variables",
                    "variables_relacionadas"
                ):

                    valores = evidencia.get(campo, [])

                    if isinstance(valores, str):
                        valores = [valores]

                    if isinstance(valores, (list, tuple, set)):

                        variables_evidencia.update(
                            str(v).strip().lower()
                            for v in valores
                            if v is not None and str(v).strip()
                        )

                for clave, valor in datos.items():

                    nombre = str(clave).strip().lower()

                    if not nombre or nombre in metadatos:
                        continue

                    variables_evidencia.add(nombre)

                    if self._numero(valor) is not None:
                        valores_validos.add(nombre)

                    elif self._es_texto(valor):
                        valores_validos.add(nombre)

                variables_evidencia -= metadatos

                relacionadas = variables.intersection(
                    variables_evidencia
                )

                variables_con_valor = (
                    variables.intersection(valores_validos)
                )

                fecha_valida = (
                    self._fecha(evidencia.get("fecha")) is not None
                )

                fuente_valida = (
                    self._identidad_fuente(evidencia) is not None
                )

                contexto = evidencia.get("contexto", {})

                contexto_valido = (
                    isinstance(contexto, dict)
                    and bool(contexto)
                    and any(
                        valor is not None
                        and str(valor).strip()
                        for valor in contexto.values()
                    )
                )

                variables_completas = (
                    bool(variables)
                    and relacionadas == variables
                )

                valores_completos = (
                    bool(variables)
                    and variables_con_valor == variables
                )

                calidad_registro = {
                    "variables_identificadas": sorted(relacionadas),
                    "variables_con_valor": sorted(
                        variables_con_valor
                    ),
                    "variables_sin_valor": sorted(
                        relacionadas - variables_con_valor
                    ),
                    "fecha_valida": fecha_valida,
                    "fuente_identificada": fuente_valida,
                    "contexto_disponible": contexto_valido,
                    "valores_completos": valores_completos
                }

                detalles_calidad.append({
                    "evidencia_id": evidencia_id,
                    **calidad_registro
                })

                if not variables_con_valor:
                    insuficientes.append(evidencia_id)
                    continue
                                 
                if variables_completas and valores_completos:

                    directas.append(evidencia_id)

                else:

                    parciales.append(evidencia_id)

            comparaciones.append({

                "hipotesis_id": candidata.get("id"),

                "descripcion": candidata.get(
                    "descripcion",
                    candidata.get("explicacion_posible")
                ),

                "evidencias_directas": directas,

                "evidencias_parciales": parciales,

                "evidencias_sin_variables_relacionadas": insuficientes,

                "evidencias_con_variables_relacionadas": (
                    directas + parciales
                ),

                "variables_declaradas": sorted(variables),

                "calidad_registros": detalles_calidad,

                "limitacion": (
                    "La clasificación directa indica que las variables "
                    "declaradas aparecen conjuntamente y tienen valores "
                    "válidos en el registro. No demuestra una relación "
                    "estadística ni causal. Las fechas, fuentes y contexto "
                    "se evalúan por separado y requieren revisión."
                )

            })

        return comparaciones
                           

    # =====================================================
    # 11. INCERTIDUMBRE Y VACÍOS
    # =====================================================

    
    
    def _analizar_vacios(
        self,
        hipotesis,
        evidencias,
        fuentes,
        temporalidad,
        contradicciones,
        comparacion=None
    ):

        vacios = []

        if not evidencias:
            vacios.append(
                "No existen evidencias para evaluar la hipótesis."
            )

        if fuentes["total_fuentes_identificadas"] == 0:
            vacios.append(
                "No se identificaron fuentes verificables."
            )

        if (
            fuentes["total_grupos_independientes"]
            < self.minimo_fuentes_independientes
        ):
            vacios.append(
                "No se alcanza el número de grupos de fuentes "
                "independientes requerido."
            )

        if temporalidad["fechas_invalidas"]:
            vacios.append(
                "Existen evidencias sin fechas verificables."
            )

        if contradicciones:
            vacios.append(
                "Existen contradicciones pendientes de investigación."
            )

        if not hipotesis.get("explicacion_posible"):
            vacios.append(
                "La hipótesis carece de una explicación desarrollada."
            )

        metadatos = {
            "contexto", "unidad", "fuente", "fecha",
            "id", "tipo", "direccion", "tipo_relacion",
            "calidad", "observaciones"
        }

        variables_observadas = set()

        for evidencia in evidencias:

            if not isinstance(evidencia, dict):
                continue

            variable = evidencia.get("variable")

            if variable:
                variables_observadas.add(
                    str(variable).strip().lower()
                )

            datos = evidencia.get("datos", {})

            if not isinstance(datos, dict):
                datos = {}

            for clave, valor in datos.items():

                nombre = str(clave).strip().lower()

                if (
                    nombre not in metadatos
                    and valor is not None
                    and str(valor).strip()
                ):
                    variables_observadas.add(nombre)

            for campo in (
                "variables",
                "variables_relacionadas"
            ):

                valores = evidencia.get(campo, [])

                if isinstance(valores, str):
                    valores = [valores]

                if isinstance(valores, (list, tuple, set)):
                    variables_observadas.update(
                        str(v).strip().lower()
                        for v in valores
                        if v is not None and str(v).strip()
                    )

        for candidata in (comparacion or []):

            if not isinstance(candidata, dict):
                continue

            identificador = candidata.get(
                "hipotesis_id",
                "sin_identificador"
            )

            variables = set(
                candidata.get("variables_declaradas", [])
            )

            if not variables:
                continue

            faltantes = variables - variables_observadas

            directas = candidata.get(
                "evidencias_directas", []
            )

            parciales = candidata.get(
                "evidencias_parciales", []
            )

            if faltantes:

                vacios.append(
                    "Hipótesis "
                    + str(identificador)
                    + ": no existen datos verificables "
                    "sobre las variables "
                    + ", ".join(sorted(faltantes))
                    + "."
                )

            variables_presentes = variables.intersection(
                variables_observadas
            )

            if (
                variables_presentes
                and not directas
                and (parciales or faltantes)
            ):

                vacios.append(
                    "Hipótesis "
                    + str(identificador)
                    + ": existen datos sobre algunas variables, "
                    "pero no hay evidencias que relacionen "
                    "conjuntamente todas las variables necesarias."
                )

            if (
                not directas
                and not parciales
                and not faltantes
            ):

                vacios.append(
                    "Hipótesis "
                    + str(identificador)
                    + ": existen variables registradas, "
                    "pero no hay evidencias relacionadas "
                    "con ellas."
                )

        return list(dict.fromkeys(vacios))
               

    def _evaluar_incertidumbre(
        self,
        evidencias,
        vacios,
        contradicciones,
        clasificacion
    ):

        desconocidas = len(
            clasificacion["grupos"]["desconocida"]
        )

        neutrales = len(
            clasificacion["grupos"]["neutral"]
        )

        total = len(evidencias)

        if not total:

            nivel = "muy_alta"

        elif contradicciones or vacios:

            nivel = "alta"

        elif desconocidas or neutrales:

            nivel = "moderada"

        else:

            nivel = "no_determinada"

        return {

            "nivel": nivel,

            "total_evidencias": total,

            "evidencias_desconocidas": desconocidas,

            "evidencias_neutrales": neutrales,

            "contradicciones": len(contradicciones),

            "vacios": len(vacios),

            "probabilidad": None,

            "explicacion": (
                "No se asigna una probabilidad numérica de verdad "
                "sin un modelo probabilístico validado y datos "
                "adecuados para estimarlo."
            )

        }

    # =====================================================
    # 12. DETERMINACIÓN DEL RESPALDO
    # =====================================================

    def _determinar_respaldo(
        self,
        evidencias,
        fuentes,
        contradicciones
    ):

        favorables = []
        contrarias = []

        for evidencia in evidencias:

            if evidencia["direccion"] not in (
                "favorable",
                "contraria"
            ):
                continue

            calidad = self._evaluar_calidad(
                evidencia
            )

            if calidad["nivel"] in ("alta", "media"):

                if evidencia["direccion"] == "favorable":
                    favorables.append(evidencia)

                else:
                    contrarias.append(evidencia)

        if (
            len(favorables) + len(contrarias)
            < self.minimo_evidencias_evaluables
        ):

            return {
                "nivel": "insuficiente",
                "motivo": "No hay suficientes evidencias evaluables."
            }

        if contradicciones:

            return {
                "nivel": "limitado",
                "motivo": "Hay contradicciones sin resolver."
            }

        if not favorables:

            return {
                "nivel": "insuficiente",
                "motivo": (
                    "No se encontraron evidencias favorables "
                    "de calidad suficiente."
                )
            }

        if contrarias:

            return {
                "nivel": "limitado",
                "motivo": (
                    "Hay evidencia favorable y contraria "
                    "que requiere comparación."
                )
            }

        if (
            fuentes["total_grupos_independientes"]
            < self.minimo_fuentes_independientes
        ):

            return {
                "nivel": "limitado",
                "motivo": (
                    "Las fuentes independientes son insuficientes "
                    "para considerar fuerte el respaldo."
                )
            }

        return {
            "nivel": "fuerte",
            "motivo": (
                "Las evidencias evaluables son favorables y "
                "proceden de suficientes grupos de fuentes "
                "declarados como independientes."
            )
        }

    # =====================================================
    # 13. REGISTRO DE APRENDIZAJE
    # =====================================================

    def registrar_resultado_real(
        self,
        evaluacion_id,
        resultado_esperado,
        resultado_observado,
        descripcion=""
    ):

        if not self._es_texto(evaluacion_id):

            raise ValueError(
                "Se necesita un identificador de evaluación."
            )

        registro = {

            "evaluacion_id": evaluacion_id,

            "resultado_esperado": copy.deepcopy(
                resultado_esperado
            ),

            "resultado_observado": copy.deepcopy(
                resultado_observado
            ),

            "descripcion": (
                descripcion.strip()
                if self._es_texto(descripcion)
                else ""
            ),

            "coincidencia": (
                self._serializar(resultado_esperado)
                == self._serializar(resultado_observado)
            ),

            "fecha_registro": datetime.now(
                timezone.utc
            ).isoformat()

        }

        self.aprendizajes.append(
            copy.deepcopy(registro)
        )

        return {

            "ok": True,

            "aprendizaje": registro,

            "mensaje": (
                "Resultado registrado para evaluación posterior."
            )

        }

    # =====================================================
    # 14. EVALUACIÓN INTEGRAL
    # =====================================================

    def evaluar(
        self,
        hipotesis,
        evidencias=None,
        hipotesis_alternativas=None,
        preguntas_investigacion=None
    ):

        if not isinstance(hipotesis, dict):

            raise ValueError(
                "La hipótesis debe ser un diccionario."
            )

        evidencias = self._lista(
            evidencias,
            "evidencias"
        )

        alternativas = self._lista(
            hipotesis_alternativas,
            "hipotesis_alternativas"
        )

        preguntas = self._lista(
            preguntas_investigacion,
            "preguntas_investigacion"
        )

        normalizadas = []

        rechazadas = []

        for evidencia in evidencias:

            resultado = self._normalizar_evidencia(
                evidencia
            )

            if resultado is None:

                rechazadas.append({
                    "motivo": "Evidencia con formato inválido."
                })

                continue

            normalizadas.append(resultado)

        normalizadas, duplicados = (
            self._detectar_duplicados(
                normalizadas
            )
        )

        fuentes = self._analizar_fuentes(
            normalizadas
        )

        temporalidad = self._analizar_temporalidad(
            normalizadas
        )

        contradicciones = self._detectar_contradicciones(
            normalizadas
        )

        clasificacion = self._clasificar_evidencias(
            normalizadas
        )

        causalidad = self._analizar_causalidad(
            normalizadas
        )

        comparacion = self._comparar_hipotesis(
            hipotesis,
            alternativas,
            normalizadas
        )

        vacios = self._analizar_vacios(
            hipotesis,
            normalizadas,
            fuentes,
            temporalidad,
            contradicciones,
            comparacion
        )

        incertidumbre = self._evaluar_incertidumbre(
            normalizadas,
            vacios,
            contradicciones,
            clasificacion
        )

        respaldo = self._determinar_respaldo(
            normalizadas,
            fuentes,
            contradicciones
        )

        preguntas_pendientes = [
            p.strip()
            for p in preguntas
            if self._es_texto(p)
        ]

        preguntas_pendientes.extend(vacios)

        if contradicciones:

            preguntas_pendientes.append(
                "¿Qué explica las evidencias contradictorias?"
            )

        if causalidad["limitaciones"]:

            preguntas_pendientes.append(
                "¿Qué evidencia permitiría examinar mejor "
                "la relación causal?"
            )

        preguntas_pendientes = list(
            dict.fromkeys(preguntas_pendientes)
        )

        estado = (
            "requiere_investigacion"
            if (
                respaldo["nivel"] in ("insuficiente", "limitado")
                or vacios
                or contradicciones
            )
            else "evaluada"
        )

        resultado = {

            "ok": True,

            "version": self.VERSION,

            "evaluacion_id": self._firma({

                "hipotesis": hipotesis,

                "evidencias": [
                    e["id"]
                    for e in normalizadas
                ]

            }),

            "hipotesis_id": hipotesis.get("id"),

            "hipotesis": copy.deepcopy(hipotesis),

            "total_evidencias_recibidas": len(evidencias),

            "total_evidencias_evaluadas": len(normalizadas),

            "evidencias_rechazadas": rechazadas,

            "evidencias": normalizadas,

            "duplicados": duplicados,

            "fuentes": fuentes,

            "temporalidad": temporalidad,

            "clasificacion": clasificacion,

            "contradicciones": contradicciones,

            "causalidad": causalidad,

            "hipotesis_comparadas": comparacion,

            "vacios_informativos": vacios,

            "incertidumbre": incertidumbre,

            "respaldo": respaldo,

            "preguntas_pendientes": preguntas_pendientes,

            "estado": estado,

            "conclusion": {

                "nivel_respaldo": respaldo["nivel"],

                "interpretacion": respaldo["motivo"],

                "causalidad_demostrada": False,

                "requiere_investigacion": (
                    estado == "requiere_investigacion"
                )

            },

            "fecha_evaluacion": datetime.now(
                timezone.utc
            ).isoformat()

        }

        self.ultima_evaluacion = copy.deepcopy(
            resultado
        )

        self.historial_evaluaciones.append(
            copy.deepcopy(resultado)
        )

        if len(self.historial_evaluaciones) > (
            self.max_historial_evaluaciones
        ):

            self.historial_evaluaciones = (
                self.historial_evaluaciones[
                    -self.max_historial_evaluaciones:
                ]
            )

        self.estado = estado

        return resultado

    # =====================================================
    # 15. REEVALUACIÓN CON EVIDENCIA NUEVA
    # =====================================================

    def reevaluar(
        self,
        hipotesis,
        evidencias_anteriores,
        evidencias_nuevas,
        hipotesis_alternativas=None,
        preguntas_investigacion=None
    ):

        anteriores = self._lista(
            evidencias_anteriores,
            "evidencias_anteriores"
        )

        nuevas = self._lista(
            evidencias_nuevas,
            "evidencias_nuevas"
        )

        conjunto = anteriores + nuevas

        resultado = self.evaluar(
            hipotesis=hipotesis,
            evidencias=conjunto,
            hipotesis_alternativas=hipotesis_alternativas,
            preguntas_investigacion=preguntas_investigacion
        )

        resultado["reevaluacion"] = {

            "realizada": True,

            "evidencias_anteriores": len(anteriores),

            "evidencias_nuevas": len(nuevas),

            "motivo": (
                "La evaluación fue reconstruida utilizando "
                "las evidencias anteriores y las nuevas."
            )

        }

        self.ultima_evaluacion = copy.deepcopy(
            resultado
        )

        return resultado

    # =====================================================
    # 16. CONSULTA DE ESTADO
    # =====================================================

    def consultar_estado(self):

        return {

            "estado": self.estado,

            "version": self.VERSION,

            "total_evaluaciones": len(
                self.historial_evaluaciones
            ),

            "total_aprendizajes": len(
                self.aprendizajes
            ),

            "ultima_evaluacion": copy.deepcopy(
                self.ultima_evaluacion
            )

        }
