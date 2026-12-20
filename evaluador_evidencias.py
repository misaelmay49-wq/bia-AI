import copy
import hashlib
import json
import math
import uuid

from datetime import datetime, timezone
from collections import defaultdict


class EvaluadorEvidencias:

    VERSION = "2.2.0"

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

        self.antiguedad_referencia_dias = antiguedad_referencia_dias
        self.minimo_fuentes_independientes = minimo_fuentes_independientes
        self.minimo_evidencias_evaluables = minimo_evidencias_evaluables
        self.max_historial_evaluaciones = max_historial_evaluaciones

        self.estado = "preparado"
        self.ultima_evaluacion = None
        self.historial_evaluaciones = []
        self.aprendizajes = []

    # =====================================================
    # 1. VALIDACIONES GENERALES
    # =====================================================

    def _es_texto(self, valor):
        return isinstance(valor, str) and bool(valor.strip())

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
            raise ValueError(f"{nombre} debe ser una lista.")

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
                    valor.strip().replace("Z", "+00:00")
                )

            except ValueError:
                return None

        else:
            return None

        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=timezone.utc)

        try:
            return fecha.astimezone(timezone.utc)

        except (ValueError, OverflowError):
            return None

    def _valor_disponible(self, valor):

        if valor is None:
            return False

        if isinstance(valor, str):
            return bool(valor.strip())

        if isinstance(valor, (dict, list, tuple, set)):
            return bool(valor)

        if isinstance(valor, float):
            return math.isfinite(valor)

        return True

    def _unidad_evidencia(self, evidencia, variable=None):

        unidades = evidencia.get("unidades", {})

        if isinstance(unidades, dict) and variable is not None:

            unidad = unidades.get(variable)

            if self._es_texto(unidad):
                return unidad.strip().lower()

        unidad = evidencia.get("unidad")

        if self._es_texto(unidad):
            return unidad.strip().lower()

        return None

    def _identidad_entidad(self, evidencia):

        entidad_id = evidencia.get("entidad_id")
        entidad_tipo = evidencia.get("entidad_tipo")

        if entidad_id is None:
            return None

        return (
            str(entidad_tipo).strip().lower()
            if self._es_texto(entidad_tipo)
            else None,
            str(entidad_id).strip()
        )

    def _periodo_evidencia(self, evidencia):

        periodo = evidencia.get("periodo")

        if self._es_texto(periodo):
            return periodo.strip().lower()

        fecha = self._fecha(evidencia.get("fecha"))

        if fecha is not None:
            return fecha.date().isoformat()

        return None

    # =====================================================
    # 2. NORMALIZACIÓN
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

        direccion = str(
            resultado.get("direccion", "desconocida")
        ).strip().lower()

        if direccion not in self.DIRECCIONES:
            direccion = "desconocida"

        resultado["direccion"] = direccion

        tipo_relacion = str(
            resultado.get("tipo_relacion", "desconocida")
        ).strip().lower()

        if tipo_relacion not in self.TIPOS_RELACION:
            tipo_relacion = "desconocida"

        resultado["tipo_relacion"] = tipo_relacion

        if not isinstance(resultado.get("datos"), dict):
            resultado["datos"] = {}

        if not isinstance(resultado.get("calidad"), dict):
            resultado["calidad"] = {}

        if not isinstance(resultado.get("contexto"), dict):
            resultado["contexto"] = {}

        if not isinstance(resultado.get("unidades"), dict):
            resultado["unidades"] = {}

        datos = resultado["datos"]
        variables = resultado.get("variables", [])

        if not isinstance(variables, list):
            variables = []

        identificadas = {
            str(variable).strip().lower()
            for variable in variables
            if variable is not None and str(variable).strip()
        }

        identificadas.update(
            str(variable).strip().lower()
            for variable in datos
            if variable is not None and str(variable).strip()
        )

        resultado["variables_identificadas"] = sorted(
            identificadas
        )

        resultado["variables_con_valor"] = sorted(
            str(variable).strip().lower()
            for variable, valor in datos.items()
            if self._valor_disponible(valor)
        )

        fecha = self._fecha(resultado.get("fecha"))

        resultado["calidad"]["fecha_valida"] = (
            fecha is not None
        )

        resultado["calidad"]["fuente_identificada"] = (
            self._identidad_fuente(resultado) is not None
        )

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

        return self._identidad_fuente(evidencia)

    def _analizar_fuentes(self, evidencias):

        fuentes = defaultdict(list)
        grupos = defaultdict(list)
        sin_identidad = []

        for evidencia in evidencias:

            identidad = self._identidad_fuente(evidencia)
            grupo = self._grupo_dependencia(evidencia)

            if identidad is None:
                sin_identidad.append(evidencia["id"])
            else:
                fuentes[identidad].append(evidencia["id"])

            if grupo is not None:
                grupos[grupo].append(evidencia["id"])

        return {
            "fuentes_identificadas": dict(fuentes),
            "grupos_dependencia": dict(grupos),
            "total_fuentes_identificadas": len(fuentes),
            "total_grupos_independientes": len(grupos),
            "evidencias_sin_fuente": sin_identidad,
            "independencia_suficiente": (
                len(grupos) >= self.minimo_fuentes_independientes
            ),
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

        calidad_original = evidencia.get("calidad", {})

        if not isinstance(calidad_original, dict):
            calidad_original = {}

        dimensiones = {}
        observaciones = []
        valores = []
        faltantes = []
        invalidos = []

        for dimension in self.DIMENSIONES_CALIDAD:

            original = calidad_original.get(dimension)

            if original is None:
                dimensiones[dimension] = None
                faltantes.append(dimension)
                observaciones.append(
                    f"No hay información para evaluar {dimension}."
                )
                continue

            valor = self._numero(original)

            if valor is None or not 0 <= valor <= 1:
                dimensiones[dimension] = None
                invalidos.append(dimension)
                observaciones.append(
                    f"{dimension} contiene un valor inválido."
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

        fecha = self._fecha(evidencia.get("fecha"))
        fecha_valida = fecha is not None
        antiguedad = None

        if not fecha_valida:

            observaciones.append(
                "No existe una fecha válida o verificable."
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

        fuente = self._identidad_fuente(evidencia)

        if fuente is None:
            observaciones.append(
                "No se identificó la procedencia de la evidencia."
            )

        return {
            "nivel": nivel,
            "fecha_valida": fecha_valida,
            "fuente_identificada": fuente is not None,
            "puntuacion_media": (
                round(promedio, 4)
                if promedio is not None
                else None
            ),
            "dimensiones": dimensiones,
            "dimensiones_evaluadas": len(valores),
            "dimensiones_faltantes": faltantes,
            "dimensiones_invalidas": invalidos,
            "cobertura": round(
                len(valores) / len(self.DIMENSIONES_CALIDAD),
                4
            ),
            "antiguedad_dias": (
                round(antiguedad, 2)
                if antiguedad is not None
                else None
            ),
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
            "contexto": evidencia.get("contexto"),
            "unidad": evidencia.get("unidad"),
            "unidades": evidencia.get("unidades"),
            "entidad_id": evidencia.get("entidad_id"),
            "entidad_tipo": evidencia.get("entidad_tipo")
        }

        return self._firma(contenido)

    def _detectar_duplicados(self, evidencias):

        vistos = {}
        validas = []
        duplicados = []

        for evidencia in evidencias:

            firma = self._firma_evidencia(evidencia)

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

            fecha = self._fecha(evidencia.get("fecha"))

            if fecha is None:
                fechas_invalidas.append(evidencia["id"])
                continue

            registros.append({
                "id": evidencia["id"],
                "fecha": fecha,
                "direccion": evidencia["direccion"]
            })

        registros.sort(key=lambda registro: registro["fecha"])

        return {
            "orden_cronologico": [
                {
                    "id": registro["id"],
                    "fecha": registro["fecha"].isoformat(),
                    "direccion": registro["direccion"]
                }
                for registro in registros
            ],
            "fechas_invalidas": fechas_invalidas,
            "total_fechas_validas": len(registros),
            "fecha_analisis": ahora.isoformat(),
            "limitacion": (
                "La secuencia temporal no demuestra causalidad."
            )
        }

    # =====================================================
    # 7. COMPATIBILIDAD DE CONTEXTO
    # =====================================================

    def _mismo_contexto(self, primero, segundo):

        contexto_1 = primero.get("contexto", {})
        contexto_2 = segundo.get("contexto", {})

        if not isinstance(contexto_1, dict):
            contexto_1 = {}

        if not isinstance(contexto_2, dict):
            contexto_2 = {}

        for clave in set(contexto_1).intersection(contexto_2):

            if contexto_1[clave] != contexto_2[clave]:
                return False

        return True

    def _comparar_compatibilidad(
        self,
        primero,
        segundo,
        variable=None
    ):

        problemas = []

        entidad_1 = self._identidad_entidad(primero)
        entidad_2 = self._identidad_entidad(segundo)

        if (
            entidad_1 is not None
            and entidad_2 is not None
            and entidad_1 != entidad_2
        ):
            problemas.append(
                "Las evidencias corresponden a entidades diferentes."
            )

        unidad_1 = self._unidad_evidencia(primero, variable)
        unidad_2 = self._unidad_evidencia(segundo, variable)

        if (
            unidad_1 is not None
            and unidad_2 is not None
            and unidad_1 != unidad_2
        ):
            problemas.append(
                "Las unidades de medición son diferentes."
            )

        if not self._mismo_contexto(primero, segundo):
            problemas.append(
                "Los contextos registrados son incompatibles."
            )

        periodo_1 = self._periodo_evidencia(primero)
        periodo_2 = self._periodo_evidencia(segundo)

        mismo_periodo = (
            periodo_1 == periodo_2
            if periodo_1 is not None and periodo_2 is not None
            else False
        )

        if periodo_1 is None or periodo_2 is None:
            problemas.append(
                "No se puede verificar la comparabilidad temporal."
            )

        return {
            "compatible": not problemas,
            "problemas": problemas,
            "misma_entidad": (
                entidad_1 == entidad_2
                if entidad_1 is not None and entidad_2 is not None
                else None
            ),
            "misma_unidad": (
                unidad_1 == unidad_2
                if unidad_1 is not None and unidad_2 is not None
                else None
            ),
            "mismo_periodo": mismo_periodo,
            "periodo_1": periodo_1,
            "periodo_2": periodo_2
        }

    # =====================================================
    # 8. CLASIFICACIÓN DE EVIDENCIAS
    # =====================================================

    def _clasificar_evidencias(self, evidencias):

        completas = []
        parciales = []
        insuficientes = []

        for evidencia in evidencias:

            calidad = evidencia.get("calidad", {})

            variables = evidencia.get(
                "variables_identificadas", []
            )

            valores = evidencia.get(
                "variables_con_valor", []
            )

            tiene_fecha = calidad.get("fecha_valida", False)
            tiene_fuente = calidad.get(
                "fuente_identificada", False
            )

            if (
                len(variables) >= 2
                and len(valores) >= 2
                and tiene_fecha
                and tiene_fuente
            ):
                completas.append(evidencia)

            elif len(variables) >= 1 and len(valores) >= 1:
                parciales.append(evidencia)

            else:
                insuficientes.append(evidencia)

        return {
            "completas": completas,
            "parciales": parciales,
            "insuficientes": insuficientes,
            "advertencia": (
                "Una evidencia completa contiene información suficiente "
                "para analizarse, pero no demuestra causalidad."
            )
        }

    # =====================================================
    # 9. RELACIÓN ENTRE EVIDENCIAS E HIPÓTESIS
    # =====================================================

    def _variables_hipotesis(self, hipotesis):

        variables = hipotesis.get("variables", [])

        if not isinstance(variables, list):
            variables = []

        return {
            str(variable).strip().lower()
            for variable in variables
            if variable is not None and str(variable).strip()
        }

    def _analizar_relaciones(self, hipotesis, evidencias):

        esperadas = self._variables_hipotesis(hipotesis)

        relacionadas = []
        parciales = []
        sin_relacion = []

        for evidencia in evidencias:

            identificadas = set(
                evidencia.get("variables_identificadas", [])
            )

            valores = set(
                evidencia.get("variables_con_valor", [])
            )

            coincidentes = identificadas.intersection(esperadas)
            con_valor = valores.intersection(esperadas)

            if not coincidentes:
                sin_relacion.append({
                    "evidencia_id": evidencia["id"],
                    "motivo": "No contiene variables de la hipótesis."
                })

                continue

            registro = {
                "evidencia_id": evidencia["id"],
                "variables_relacionadas": sorted(coincidentes),
                "variables_con_valor": sorted(con_valor),
                "direccion": evidencia.get(
                    "direccion", "desconocida"
                ),
                "tipo_relacion": evidencia.get(
                    "tipo_relacion", "desconocida"
                )
            }

            if len(con_valor) >= 2:
                relacionadas.append(registro)

            else:
                parciales.append(registro)

        return {
            "relacionadas": relacionadas,
            "parciales": parciales,
            "sin_relacion": sin_relacion,
            "advertencia": (
                "La coincidencia de variables no demuestra una "
                "relación causal ni confirma una hipótesis."
            )
        }

    # =====================================================
    # 10. CONTRADICCIONES
    # =====================================================

    def _detectar_contradicciones(self, evidencias):

        contradicciones = []
        diferencias_temporales = []
        comparaciones_no_validas = []

        for i, primero in enumerate(evidencias):

            for segundo in evidencias[i + 1:]:

                direccion_1 = primero.get("direccion")
                direccion_2 = segundo.get("direccion")

                opuestas = (
                    direccion_1 == "favorable"
                    and direccion_2 == "contraria"
                ) or (
                    direccion_1 == "contraria"
                    and direccion_2 == "favorable"
                )

                if not opuestas:
                    continue

                datos_1 = primero.get("datos", {})
                datos_2 = segundo.get("datos", {})

                variables_comunes = (
                    set(datos_1).intersection(set(datos_2))
                )

                for variable in variables_comunes:

                    valor_1 = datos_1[variable]
                    valor_2 = datos_2[variable]

                    if (
                        not self._valor_disponible(valor_1)
                        or not self._valor_disponible(valor_2)
                    ):
                        continue

                    compatibilidad = self._comparar_compatibilidad(
                        primero,
                        segundo,
                        variable
                    )

                    if not compatibilidad["compatible"]:

                        comparaciones_no_validas.append({
                            "evidencia_1": primero["id"],
                            "evidencia_2": segundo["id"],
                            "variable": variable,
                            "problemas": compatibilidad["problemas"]
                        })

                        continue

                    if (
                        compatibilidad["periodo_1"]
                        != compatibilidad["periodo_2"]
                    ):

                        diferencias_temporales.append({
                            "evidencia_1": primero["id"],
                            "evidencia_2": segundo["id"],
                            "variable": variable,
                            "valor_1": valor_1,
                            "valor_2": valor_2,
                            "motivo": (
                                "Las evidencias pertenecen a periodos "
                                "diferentes; no se consideran una "
                                "contradicción directa."
                            )
                        })

                        continue

                    if valor_1 != valor_2:

                        contradicciones.append({
                            "evidencia_1": primero["id"],
                            "evidencia_2": segundo["id"],
                            "variable": variable,
                            "valor_1": valor_1,
                            "valor_2": valor_2,
                            "periodo": compatibilidad["periodo_1"],
                            "motivo": (
                                "Existen direcciones opuestas y valores "
                                "diferentes en un contexto comparable."
                            )
                        })

        return {
            "contradicciones": contradicciones,
            "diferencias_temporales": diferencias_temporales,
            "comparaciones_no_validas": comparaciones_no_validas,
            "advertencia": (
                "Las diferencias entre registros no son necesariamente "
                "contradicciones. Se requiere contexto comparable."
            )
        }

    # =====================================================
    # 11. COMPARACIÓN DE HIPÓTESIS
    # =====================================================

    def _comparar_hipotesis(
        self,
        hipotesis,
        hipotesis_alternativas,
        evidencias
    ):

        resultados = []

        direcciones_favorables = {
            "favorable",
            "apoya",
            "positiva"
        }

        direcciones_contrarias = {
            "contraria",
            "refuta",
            "negativa"
        }

        for alternativa in hipotesis_alternativas:

            if not isinstance(alternativa, dict):
                continue

            variables_alternativa = self._variables_hipotesis(
                alternativa
            )

            favorables = []
            contrarias = []
            no_evaluables = []

            for evidencia in evidencias:

                direccion = evidencia.get("direccion")
                variables = set(
                    evidencia.get("variables_con_valor", [])
                )

                coincidentes = variables.intersection(
                    variables_alternativa
                )

                if not coincidentes:
                    continue

                calidad = evidencia.get("calidad", {})

                evaluable = (
                    calidad.get("fecha_valida", False)
                    and calidad.get("fuente_identificada", False)
                    and bool(coincidentes)
                )

                if not evaluable:

                    no_evaluables.append(evidencia["id"])
                    continue

                if direccion in direcciones_favorables:
                    favorables.append(evidencia["id"])

                elif direccion in direcciones_contrarias:
                    contrarias.append(evidencia["id"])

                else:
                    no_evaluables.append(evidencia["id"])

            resultados.append({
                "hipotesis_id": alternativa.get(
                    "id", alternativa.get("hipotesis_id")
                ),
                "descripcion": alternativa.get("descripcion"),
                "evidencias_favorables": favorables,
                "evidencias_contrarias": contrarias,
                "evidencias_no_evaluables": no_evaluables,
                "limitacion": (
                    "La coincidencia de variables y direcciones "
                    "no permite determinar por sí sola cuál "
                    "hipótesis explica mejor los hechos."
                )
            })

        return resultados

    # =====================================================
    # 12. VACÍOS DE INFORMACIÓN
    # =====================================================

    def _analizar_vacios(self, hipotesis, evidencias):

        esperadas = self._variables_hipotesis(hipotesis)

        identificadas = set()
        con_valor = set()

        for evidencia in evidencias:

            identificadas.update(
                evidencia.get("variables_identificadas", [])
            )

            con_valor.update(
                evidencia.get("variables_con_valor", [])
            )

        faltantes = sorted(esperadas - identificadas)
        sin_valor = sorted(
            (esperadas.intersection(identificadas)) - con_valor
        )

        cobertura = (
            len(esperadas.intersection(con_valor)) / len(esperadas)
            if esperadas
            else 0
        )

        return {
            "variables_esperadas": sorted(esperadas),
            "variables_identificadas": sorted(
                esperadas.intersection(identificadas)
            ),
            "variables_con_valor": sorted(
                esperadas.intersection(con_valor)
            ),
            "variables_faltantes": faltantes,
            "variables_sin_valor": sin_valor,
            "cobertura": round(cobertura, 4),
            "limitacion": (
                "La cobertura mide disponibilidad de datos, "
                "no calidad ni capacidad explicativa."
            )
        }

    # =====================================================
    # 13. INCERTIDUMBRE
    # =====================================================

    def _evaluar_incertidumbre(
        self,
        evidencias,
        contradicciones,
        vacios,
        fuentes
    ):

        problemas = []

        fechas_invalidas = []
        fuentes_sin_identidad = []
        calidad_desconocida = []
        evidencias_antiguas = []

        for evidencia in evidencias:

            calidad = evidencia.get("calidad", {})

            if not calidad.get("fecha_valida", False):
                fechas_invalidas.append(evidencia["id"])

            if not calidad.get("fuente_identificada", False):
                fuentes_sin_identidad.append(evidencia["id"])

            if calidad.get("nivel") == "desconocida":
                calidad_desconocida.append(evidencia["id"])

            antiguedad = calidad.get("antiguedad_dias")

            if (
                antiguedad is not None
                and antiguedad > self.antiguedad_referencia_dias
            ):
                evidencias_antiguas.append(evidencia["id"])

        if fechas_invalidas:
            problemas.append(
                "Existen evidencias sin fecha válida."
            )

        if fuentes_sin_identidad:
            problemas.append(
                "Existen evidencias sin procedencia identificada."
            )

        if calidad_desconocida:
            problemas.append(
                "Existen evidencias cuya calidad no pudo evaluarse."
            )

        if evidencias_antiguas:
            problemas.append(
                "Existen evidencias que superan la antigüedad de referencia."
            )

        if contradicciones.get("contradicciones"):
            problemas.append(
                "Se detectaron posibles contradicciones."
            )

        if vacios.get("variables_faltantes"):
            problemas.append(
                "Faltan variables necesarias para evaluar la hipótesis."
            )

        if vacios.get("variables_sin_valor"):
            problemas.append(
                "Hay variables identificadas sin valores disponibles."
            )

        if not fuentes.get("independencia_suficiente"):
            problemas.append(
                "No se alcanza el mínimo configurado de grupos de fuentes."
            )

        if not evidencias:
            nivel = "muy_alta"

        elif len(problemas) >= 5:
            nivel = "muy_alta"

        elif len(problemas) >= 3:
            nivel = "alta"

        elif len(problemas) >= 1:
            nivel = "moderada"

        else:
            nivel = "no_detectada"

        return {
            "nivel": nivel,
            "problemas": problemas,
            "fechas_invalidas": fechas_invalidas,
            "fuentes_sin_identidad": fuentes_sin_identidad,
            "calidad_desconocida": calidad_desconocida,
            "evidencias_antiguas": evidencias_antiguas,
            "total_problemas": len(problemas),
            "advertencia": (
                "El nivel es una clasificación cualitativa de "
                "limitaciones detectadas, no una probabilidad "
                "estadística de que la hipótesis sea falsa."
            )
        }

    # =====================================================
    # 14. RESPALDO DE LA HIPÓTESIS
    # =====================================================

    def _determinar_respaldo(
        self,
        clasificacion,
        relaciones,
        contradicciones,
        fuentes
    ):

        completas = len(clasificacion["completas"])
        parciales = len(clasificacion["parciales"])
        insuficientes = len(clasificacion["insuficientes"])

        relacionadas = len(relaciones["relacionadas"])
        relacionadas_parciales = len(relaciones["parciales"])

        total_evaluables = completas + parciales

        cantidad_contradicciones = len(
            contradicciones["contradicciones"]
        )

        fuentes_suficientes = fuentes["independencia_suficiente"]

        if total_evaluables < self.minimo_evidencias_evaluables:
            nivel = "insuficiente"

        elif cantidad_contradicciones > 0:
            nivel = "conflictivo"

        elif (
            relacionadas == 0
            and relacionadas_parciales == 0
        ):
            nivel = "sin_respaldo_identificado"

        elif not fuentes_suficientes:
            nivel = "limitado"

        elif relacionadas >= self.minimo_evidencias_evaluables:
            nivel = "respaldo_documental"

        else:
            nivel = "parcial"

        return {
            "nivel": nivel,
            "evidencias_completas": completas,
            "evidencias_parciales": parciales,
            "evidencias_insuficientes": insuficientes,
            "evidencias_relacionadas": relacionadas,
            "relaciones_parciales": relacionadas_parciales,
            "contradicciones": cantidad_contradicciones,
            "grupos_de_fuentes": (
                fuentes["total_grupos_independientes"]
            ),
            "independencia_suficiente": fuentes_suficientes,
            "conclusion": (
                "El respaldo documental describe la información "
                "disponible. No confirma causalidad ni demuestra "
                "que la hipótesis sea verdadera."
            )
        }

    # =====================================================
    # 15. EVALUACIÓN PRINCIPAL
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

        if evidencias is None:
            evidencias = []

        if not isinstance(evidencias, list):
            raise ValueError(
                "Las evidencias deben proporcionarse como una lista."
            )

        if hipotesis_alternativas is None:
            hipotesis_alternativas = []

        if not isinstance(hipotesis_alternativas, list):
            raise ValueError(
                "Las hipótesis alternativas deben ser una lista."
            )

        if preguntas_investigacion is None:
            preguntas_investigacion = []

        if not isinstance(preguntas_investigacion, list):
            raise ValueError(
                "Las preguntas de investigación deben ser una lista."
            )

        hipotesis = copy.deepcopy(hipotesis)

        normalizadas = []
        rechazadas = []

        for indice, evidencia in enumerate(evidencias):

            if not isinstance(evidencia, dict):

                rechazadas.append({
                    "indice": indice,
                    "motivo": "La evidencia no es un diccionario."
                })

                continue

            normalizada = self._normalizar_evidencia(evidencia)

            if normalizada is None:

                rechazadas.append({
                    "indice": indice,
                    "motivo": "No fue posible normalizar la evidencia."
                })

                continue

            calidad = self._evaluar_calidad(normalizada)

            normalizada["calidad"] = calidad

            normalizadas.append(normalizada)

        evidencias_unicas, duplicados = (
            self._detectar_duplicados(normalizadas)
        )

        clasificacion = self._clasificar_evidencias(
            evidencias_unicas
        )

        relaciones = self._analizar_relaciones(
            hipotesis,
            evidencias_unicas
        )

        contradicciones = self._detectar_contradicciones(
            evidencias_unicas
        )

        fuentes = self._analizar_fuentes(
            evidencias_unicas
        )

        temporalidad = self._analizar_temporalidad(
            evidencias_unicas
        )

        vacios = self._analizar_vacios(
            hipotesis,
            evidencias_unicas
        )

        incertidumbre = self._evaluar_incertidumbre(
            evidencias_unicas,
            contradicciones,
            vacios,
            fuentes
        )

        respaldo = self._determinar_respaldo(
            clasificacion,
            relaciones,
            contradicciones,
            fuentes
        )

        alternativas = self._comparar_hipotesis(
            hipotesis,
            hipotesis_alternativas,
            evidencias_unicas
        )

        preguntas = [
            pregunta.strip()
            for pregunta in preguntas_investigacion
            if self._es_texto(pregunta)
        ]

        resultado = {
            "evaluacion_id": str(uuid.uuid4()),
            "version": self.VERSION,
            "fecha_evaluacion": datetime.now(
                timezone.utc
            ).isoformat(),

            "hipotesis": hipotesis,

            "respaldo": respaldo,

            "clasificacion": {
                "completas": [
                    evidencia["id"]
                    for evidencia in clasificacion["completas"]
                ],
                "parciales": [
                    evidencia["id"]
                    for evidencia in clasificacion["parciales"]
                ],
                "insuficientes": [
                    evidencia["id"]
                    for evidencia in clasificacion["insuficientes"]
                ],
                "advertencia": clasificacion["advertencia"]
            },

            "relaciones": relaciones,

            "contradicciones": contradicciones,

            "fuentes": fuentes,

            "temporalidad": temporalidad,

            "vacios": vacios,

            "incertidumbre": incertidumbre,

            "hipotesis_alternativas": alternativas,

            "preguntas_investigacion": preguntas,

            "duplicados": duplicados,

            "evidencias": evidencias_unicas,

            "estadisticas": {
                "recibidas": len(evidencias),
                "normalizadas": len(normalizadas),
                "unicas": len(evidencias_unicas),
                "duplicadas": len(duplicados),
                "rechazadas": len(rechazadas),
                "evaluables": (
                    len(clasificacion["completas"])
                    + len(clasificacion["parciales"])
                )
            },

            "evidencias_rechazadas": rechazadas,

            "limitaciones": [
                "La coincidencia de variables no demuestra causalidad.",
                "La dirección declarada no demuestra que una evidencia sea correcta.",
                "La identificación de fuentes no demuestra independencia.",
                "El respaldo documental no equivale a confirmación de la hipótesis.",
                "Los datos ausentes limitan la capacidad de evaluación."
            ]
        }

        self.ultima_evaluacion = copy.deepcopy(resultado)

        self.historial_evaluaciones.append(
            copy.deepcopy(resultado)
        )

        if len(self.historial_evaluaciones) > self.max_historial_evaluaciones:

            self.historial_evaluaciones = (
                self.historial_evaluaciones[
                    -self.max_historial_evaluaciones:
                ]
            )

        self.estado = "evaluado"

        return resultado

    # =====================================================
    # 16. REEVALUACIÓN
    # =====================================================

    def reevaluar(
        self,
        evaluacion_anterior,
        nuevas_evidencias=None,
        hipotesis_alternativas=None,
        preguntas_investigacion=None
    ):

        if not isinstance(evaluacion_anterior, dict):
            raise ValueError(
                "La evaluación anterior debe ser un diccionario."
            )

        hipotesis = evaluacion_anterior.get("hipotesis")

        if not isinstance(hipotesis, dict):
            raise ValueError(
                "La evaluación anterior no contiene una hipótesis válida."
            )

        anteriores = evaluacion_anterior.get("evidencias", [])

        if not isinstance(anteriores, list):
            raise ValueError(
                "Las evidencias anteriores no son válidas."
            )

        if nuevas_evidencias is None:
            nuevas_evidencias = []

        if not isinstance(nuevas_evidencias, list):
            raise ValueError(
                "Las nuevas evidencias deben ser una lista."
            )

        if hipotesis_alternativas is None:
            hipotesis_alternativas = []

        if preguntas_investigacion is None:
            preguntas_investigacion = []

        if not isinstance(hipotesis_alternativas, list):
            raise ValueError(
                "Las hipótesis alternativas deben ser una lista."
            )

        if not isinstance(preguntas_investigacion, list):
            raise ValueError(
                "Las preguntas de investigación deben ser una lista."
            )

        combinadas = (
            copy.deepcopy(anteriores)
            + copy.deepcopy(nuevas_evidencias)
        )

        resultado = self.evaluar(
            hipotesis=hipotesis,
            evidencias=combinadas,
            hipotesis_alternativas=hipotesis_alternativas,
            preguntas_investigacion=preguntas_investigacion
        )

        resultado["reevaluacion"] = {
            "evaluacion_anterior_id": (
                evaluacion_anterior.get("evaluacion_id")
            ),
            "evidencias_anteriores": len(anteriores),
            "evidencias_nuevas": len(nuevas_evidencias),
            "evidencias_consolidadas": len(
                resultado["evidencias"]
            ),
            "duplicados_detectados": len(
                resultado["duplicados"]
            )
        }

        if self.historial_evaluaciones:

            self.historial_evaluaciones[-1] = (
                copy.deepcopy(resultado)
            )

        self.ultima_evaluacion = copy.deepcopy(resultado)

        return resultado

    # =====================================================
    # 17. REGISTRO DE RESULTADOS REALES
    # =====================================================

    def registrar_resultado_real(
        self,
        evaluacion_id,
        resultado_real,
        observaciones=None
    ):

        if not self._es_texto(evaluacion_id):
            raise ValueError(
                "El identificador de evaluación no es válido."
            )

        if resultado_real is None:
            raise ValueError(
                "Debe proporcionarse un resultado real."
            )

        if observaciones is None:
            observaciones = []

        if not isinstance(observaciones, list):
            raise ValueError(
                "Las observaciones deben ser una lista."
            )

        if not self._es_texto(evaluacion_id):
            raise ValueError(
                "El identificador de evaluación no es válido."
            )

        registro = {
            "resultado_id": str(uuid.uuid4()),
            "evaluacion_id": evaluacion_id.strip(),
            "resultado_real": copy.deepcopy(resultado_real),
            "observaciones": [
                observacion.strip()
                for observacion in observaciones
                if self._es_texto(observacion)
            ],
            "fecha_registro": datetime.now(
                timezone.utc
            ).isoformat()
        }

        self.aprendizajes.append(registro)

        return copy.deepcopy(registro)

    # =====================================================
    # 18. CONSULTA DEL HISTORIAL
    # =====================================================

    def consultar_historial(self, limite=None):

        if limite is not None:

            if (
                not isinstance(limite, int)
                or isinstance(limite, bool)
                or limite < 1
            ):
                raise ValueError(
                    "El límite debe ser un entero positivo."
                )

            historial = self.historial_evaluaciones[-limite:]

        else:
            historial = self.historial_evaluaciones

        return copy.deepcopy(historial)

    def consultar_ultima_evaluacion(self):

        return copy.deepcopy(
            self.ultima_evaluacion
        )

    def consultar_aprendizajes(self):

        return copy.deepcopy(
            self.aprendizajes
        )
