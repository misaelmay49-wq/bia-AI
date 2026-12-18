import copy
import math
from statistics import median


class MotorCognitivoBIA:

    CAMPOS_IDENTIDAD = (
        "id",
        "usuario_id",
        "negocio_id",
        "producto_id",
        "cliente_id",
        "proveedor_id",
        "entidad_id"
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

    def _extraer_variables(
        self, datos, origen, entidad_id=None, ruta=""
    ):
        variables = []

        if isinstance(datos, dict):
            identidad = entidad_id

            for campo in self.CAMPOS_IDENTIDAD:
                if datos.get(campo) is not None:
                    identidad = str(datos[campo])
                    break

            for clave, valor in datos.items():
                if clave in self.CAMPOS_IDENTIDAD:
                    continue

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
                            valor, origen, identidad, nueva_ruta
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

    def _clave(self, variable):
        return (
            variable["entidad_id"],
            variable["variable"]
        )

    
    
    def _agrupar_historial(self, historial):
        grupos = {}

        for acontecimiento in historial:
            if not isinstance(acontecimiento, dict):
                continue

            datos = acontecimiento.get("datos")

            if not isinstance(datos, dict):
                continue

            fecha = (
                acontecimiento.get("fecha_evento")
                or acontecimiento.get("fecha")
                or acontecimiento.get("created_at")
            )

            fecha = fecha.isoformat() if hasattr(fecha, "isoformat") else str(fecha or "")

            entidad_id = acontecimiento.get("entidad_id") or datos.get("producto_id")

            cambios = datos.get("cambios", {})

            if isinstance(cambios, dict) and cambios:
                for nombre, cambio in cambios.items():
                    if not isinstance(cambio, dict):
                        continue

                    anterior = cambio.get("anterior")
                    actual = cambio.get("actual")

                    for valor, tipo in (
                        (anterior, "anterior"),
                        (actual, "actual")
                    ):
                        try:
                            numero = float(valor)
                        except (TypeError, ValueError):
                            continue

                        if not math.isfinite(numero):
                            continue

                        clave = (str(entidad_id) if entidad_id is not None else None, nombre)

                        grupos.setdefault(clave, []).append({
                            "valor": numero,
                            "fecha": fecha,
                            "tipo": tipo
                        })

            else:
                variables = self._extraer_variables(
                    datos,
                    "historial",
                     entidad_id
                )

                for variable in variables:
                    clave = self._clave(variable)

                    grupos.setdefault(clave, []).append({
                        "valor": variable["valor"],
                        "fecha": fecha,
                        "tipo": "estado"
                    })

        for registros in grupos.values():
            registros.sort(
                key=lambda registro: registro["fecha"]
            )

        return grupos

    def _comparar(self, actuales, historial):
        comparaciones = []
        observaciones = []
        incertidumbres = []

        grupos = self._agrupar_historial(historial)

        for actual in actuales:
            registros = grupos.get(self._clave(actual), [])
            valores = [
                r["valor"]
                for r in registros
                if r.get("tipo") in ("estado", "anterior")
            ]

            transiciones = [
                r for r in registros
                if r.get("tipo") == "actual"
            ]

            if not valores:
                comparaciones.append({
                    "variable": actual["variable"],
                    "entidad_id": actual["entidad_id"],
                    "valor_actual": actual["valor"],
                    "estado": "sin_historial_comparable"
                })

                incertidumbres.append({
                    "tipo": "falta_de_historial",
                    "variable": actual["variable"],
                    "descripcion": (
                        "No hay datos anteriores suficientes "
                        "para establecer una comparación."
                    )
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

            if len(valores) < 3:
                continue

            dispersion = median([
                abs(valor - referencia)
                for valor in valores
            ])

            inusual = False
            distancia = None

            if dispersion > 0:
                distancia = abs(diferencia) / (
                    1.4826 * dispersion
                )
                inusual = distancia >= 3

            elif diferencia != 0:
                inusual = True

            if inusual:
                observaciones.append({
                    "tipo": "variacion_inusual",
                    "variable": actual["variable"],
                    "entidad_id": actual["entidad_id"],
                    "valor_actual": actual["valor"],
                    "referencia": referencia,
                    "distancia_estadistica": distancia,
                    "estado": "pendiente_de_investigacion",
                    "problema_confirmado": False
                })

        return comparaciones, observaciones, incertidumbres

    def explorar(self, datos_actuales, historial):
        actuales = self._validar(
            datos_actuales, "datos_actuales"
        )

        historicos = self._validar(
            historial, "historial"
        )

        variables = self._extraer_variables(
            actuales, "datos_actuales"
        )

        comparaciones, observaciones, incertidumbres = (
            self._comparar(variables, historicos)
        )

        resultado = {
            "ok": True,
            "estado": "exploracion_completada",
            "variables_encontradas": len(variables),
            "variables": variables,
            "comparaciones": comparaciones,
            "observaciones": observaciones,
            "incertidumbres": incertidumbres,
            "conclusiones": [],
            "nota": (
                "Las variaciones son señales para investigar. "
                "Ninguna constituye por sí sola un problema "
                "o una causa confirmada."
            )
        }

        self.ultima_exploracion = copy.deepcopy(resultado)

        return resultado
