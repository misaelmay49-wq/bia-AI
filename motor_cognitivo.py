import copy
import math
from statistics import median


class MotorCognitivoBIA:
    """
    Primera capa de exploración cognitiva de BIA.

    Examina datos actuales e históricos sin depender de categorías
    de problemas previamente definidas.

    No declara causas como hechos: genera señales para investigar.
    """

    CAMPOS_IDENTIDAD = (
        "entidad_id",
        "producto_id",
        "cliente_id",
        "proveedor_id",
        "id"
    )

    def __init__(self):
        self.ultima_exploracion = None

    def _validar(self, datos, nombre):
        if datos is None:
            return []

        if not isinstance(datos, (dict, list)):
            raise ValueError(
                f"{nombre} debe ser un diccionario o una lista"
            )

        return copy.deepcopy(datos)

    def _es_numero(self, valor):
        return (
            isinstance(valor, (int, float))
            and not isinstance(valor, bool)
            and math.isfinite(valor)
        )

    def _identidad(self, registro, identidad_padre=None):
        if not isinstance(registro, dict):
            return identidad_padre

        for campo in self.CAMPOS_IDENTIDAD:
            valor = registro.get(campo)

            if valor is not None:
                return str(valor)

        return identidad_padre

    def _extraer_variables(
        self,
        datos,
        origen,
        entidad_id=None,
        ruta=""
    ):
        variables = []

        if isinstance(datos, dict):
            identidad = self._identidad(datos, entidad_id)

            for clave, valor in datos.items():
                nueva_ruta = (
                    f"{ruta}.{clave}" if ruta else str(clave)
                )

                if self._es_numero(valor):
                    variables.append({
                        "entidad_id": identidad,
                        "variable": nueva_ruta,
                        "valor": float(valor),
                        "origen": origen
                    })

                elif isinstance(valor, (dict, list)):
                    variables.extend(
                        self._extraer_variables(
                            valor,
                            origen,
                            identidad,
                            nueva_ruta
                        )
                    )

        elif isinstance(datos, list):
            for indice, elemento in enumerate(datos):
                variables.extend(
                    self._extraer_variables(
                        elemento,
                        origen,
                        entidad_id,
                        f"{ruta}[{indice}]"
                    )
                )

        return variables

    def _clave_variable(self, variable):
        return (
            variable.get("entidad_id"),
            variable["variable"]
        )

    def _agrupar_historial(self, historial):
        grupos = {}

        for acontecimiento in historial:
            if not isinstance(acontecimiento, dict):
                continue

            datos = acontecimiento.get("datos")

            if not isinstance(datos, (dict, list)):
                continue

            entidad_id = acontecimiento.get("entidad_id")

            variables = self._extraer_variables(
                datos,
                "historial",
                entidad_id
            )

            for variable in variables:
                clave = self._clave_variable(variable)

                grupos.setdefault(clave, []).append(
                    variable["valor"]
                )

        return grupos

    def _comparar(self, actuales, historial):
        comparaciones = []
        observaciones = []
        preguntas = []

        grupos = self._agrupar_historial(historial)

        for actual in actuales:
            clave = self._clave_variable(actual)
            valores = grupos.get(clave, [])

            if not valores:
                comparaciones.append({
                    "variable": actual["variable"],
                    "entidad_id": actual["entidad_id"],
                    "valor_actual": actual["valor"],
                    "estado": "sin_historial_comparable"
                })

                preguntas.append({
                    "pregunta": (
                        f"¿Qué comportamiento tenía "
                        f"{actual['variable']} anteriormente?"
                    ),
                    "motivo": "Falta historial comparable",
                    "variable": actual["variable"]
                })

                continue

            referencia = median(valores)
            diferencia = actual["valor"] - referencia

            comparaciones.append({
                "variable": actual["variable"],
                "entidad_id": actual["entidad_id"],
                "valor_actual": actual["valor"],
                "referencia_historica": referencia,
                "diferencia": diferencia,
                "cantidad_registros_historicos": len(valores),
                "estado": "comparado"
            })

            if len(valores) >= 3:
                desviaciones = [
                    abs(valor - referencia)
                    for valor in valores
                ]

                dispersion = median(desviaciones)

                if dispersion > 0:
                    distancia = abs(diferencia) / (
                        1.4826 * dispersion
                    )

                    if distancia >= 3:
                        observaciones.append({
                            "tipo": "variacion_inusual",
                            "variable": actual["variable"],
                            "entidad_id": actual["entidad_id"],
                            "valor_actual": actual["valor"],
                            "referencia": referencia,
                            "distancia_estadistica": distancia,
                            "estado": "requiere_investigacion"
                        })

                elif diferencia != 0:
                    observaciones.append({
                        "tipo": "cambio_respecto_a_historial",
                        "variable": actual["variable"],
                        "entidad_id": actual["entidad_id"],
                        "valor_actual": actual["valor"],
                        "referencia": referencia,
                        "estado": "requiere_investigacion"
                    })

            elif diferencia != 0:
                observaciones.append({
                    "tipo": "cambio_observado",
                    "variable": actual["variable"],
                    "entidad_id": actual["entidad_id"],
                    "valor_actual": actual["valor"],
                    "referencia": referencia,
                    "estado": "evidencia_limitada"
                })

        return comparaciones, observaciones, preguntas

    def explorar(self, datos_actuales, historial):
        actuales = self._validar(
            datos_actuales,
            "datos_actuales"
        )

        historicos = self._validar(
            historial,
            "historial"
        )

        variables = self._extraer_variables(
            actuales,
            "datos_actuales"
        )

        comparaciones, observaciones, preguntas = (
            self._comparar(variables, historicos)
        )

        incertidumbres = []

        if not variables:
            incertidumbres.append(
                "No se encontraron variables numéricas "
                "comparables en los datos actuales."
            )

        if not historicos:
            incertidumbres.append(
                "No se recibió historial de acontecimientos."
            )

        resultado = {
            "ok": True,
            "estado": "exploracion_completada",
            "variables_encontradas": len(variables),
            "variables": variables,
            "comparaciones": comparaciones,
            "observaciones": observaciones,
            "preguntas": preguntas,
            "incertidumbres": incertidumbres,
            "nota": (
                "Las observaciones son señales de investigación, "
                "no explicaciones causales verificadas."
            )
        }

        self.ultima_exploracion = copy.deepcopy(resultado)

        return resultado
