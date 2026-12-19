
import copy
import hashlib
import json
import math

from datetime import datetime, timezone
from collections import defaultdict


class EvaluadorEvidencias:

    VERSION = "2.1.0"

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

    METADATOS = {
        "contexto",
        "unidad",
        "unidades",
        "fuente",
        "fuente_id",
        "fecha",
        "id",
        "tipo",
        "direccion",
        "tipo_relacion",
        "calidad",
        "observaciones",
        "grupo_dependencia",
        "entidad_id",
        "entidad_tipo",
        "periodo",
        "variable",
        "variables",
        "variables_relacionadas"
    }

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

    def _valor_disponible(self, valor):

        if valor is None:
            return False

        if isinstance(valor, str):
            return bool(valor.strip())

        if isinstance(valor, (dict, list, tuple, set)):
            return bool(valor)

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

        if not isinstance(resultado.get("unidades"), dict):
            resultado["unidades"] = {}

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

        independientes = [
            grupo
            for grupo in grupos
            if grupos[grupo]
        ]

        return {

            "fuentes_identificadas": dict(fuentes),

            "grupos_dependencia": dict(grupos),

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

        calidad = evidencia.get("calidad", {})

        if not isinstance(calidad, dict):
            calidad = {}

        dimensiones = {}
        observaciones = []

        valores = []
        faltantes = []
        invalidos = []

        for dimension in self.DIMENSIONES_CALIDAD:

            original = calidad.get(dimension)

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

        fuente = self._identidad_fuente(evidencia)

        if fuente is None:

            observaciones.append(
                "No se identificó la procedencia de la evidencia."
            )

        cobertura = (
            len(valores) / len(self.DIMENSIONES_CALIDAD)
        )

        return {

            "nivel": nivel,

            "puntuacion_media": (
                round(promedio, 4)
                if promedio is not None
                else None
            ),

            "dimensiones": dimensiones,

            "dimensiones_evaluadas": len(valores),

            "dimensiones_faltantes": faltantes,

            "dimensiones_invalidas": invalidos,

            "cobertura": round(cobertura, 4),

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

        unidad_1 = self._unidad_evidencia(
            primero,
            variable
        )

        unidad_2 = self._unidad_evidencia(
            segundo,
            variable
        )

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
    # 8. CONTRADICCIONES
    # =====================================================

    def _detectar_contradicciones(self, evidencias):

        contradicciones = []

        for i, primero in enumerate(evidencias):

            datos_1 = primero.get("datos", {})

            if not isinstance(datos_1, dict):
                continue

            for segundo in evidencias[i + 1:]:

                datos_2 = segundo.get("datos", {})

                if not isinstance(datos_2, dict):
                    continue

                direccion_1 = primero["direccion"]
                direccion_2 = segundo["direccion"]

                direcciones_opuestas = (
                    direccion_1 in ("favorable", "contraria")
                    and direccion_2 in ("favorable", "contraria")
                    and direccion_1 != direccion_2
                )

                if not direcciones_opuestas:
                    continue

                for variable in set(datos_1).intersection(datos_2):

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
                        continue

                    if self._serializar(valor_1) == self._serializar(valor_2):
                        continue

                    contradicciones.append({

                        "variable": variable,

                        "evidencia_1": primero["id"],

                        "evidencia_2": segundo["id"],

                        "valor_1": copy.deepcopy(valor_1),

                        "valor_2": copy.deepcopy(valor_2),

                        "motivo": (
                            "Las evidencias presentan valores diferentes "
                            "y direcciones opuestas en un contexto "
                            "considerado compatible."
                        ),

                        "compatibilidad": compatibilidad,

                        "requiere_revision": True

                    })

        return contradicciones
