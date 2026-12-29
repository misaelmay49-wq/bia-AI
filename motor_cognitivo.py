import copy
import math
import uuid
from statistics import median
from reconstructor_temporal import ReconstructorTemporalBIA
from decimal import Decimal


class MotorCognitivoBIA:

    CAMPOS_IDENTIDAD = (
        "entidad_id",
        "producto_id",
        "cliente_id",
        "proveedor_id",
        "negocio_id",
        "usuario_id",
        "id"
    )

    def __init__(self):
        self.ultima_exploracion = None
        self.reconstructor_temporal = ReconstructorTemporalBIA()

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
            isinstance(valor, (int, float, Decimal))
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

                if clave.lower().endswith("_id") or clave.lower() == "id":
                    continue 

                numero = None

                if self._es_numero(valor):
                    numero = float(valor)

                elif isinstance(valor, str):
                    try:
                        numero = float(valor.strip())
                    except (TypeError, ValueError):
                        pass

                tipo_dato = (
                    "historico"
                    if "estado_anterior" in nueva_ruta
                    else "cambio"
                    if "cambios" in nueva_ruta
                    else "actual"
                )

                if numero is not None and math.isfinite(numero):
                    variables.append({
                     "entidad_id": identidad,
                     "variable": nueva_ruta,
                     "valor": numero,
                     "tipo_dato": tipo_dato,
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
                        None,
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

            entidad_id = (
                acontecimiento.get("entidad_id")
                or datos.get("entidad_id")
                or datos.get("producto_id")
                or datos.get("cliente_id")
                or datos.get("proveedor_id")
            )

            entidad_id = (
                str(entidad_id)
                if entidad_id is not None
                else None
            )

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
                incertidumbres.append({
                    "tipo": "historial_insuficiente",
                    "variable": actual["variable"],
                    "entidad_id": actual["entidad_id"],
                    "registros_disponibles": len(valores),
                    "registros_necesarios": 3,
                    "descripcion": (
                        "Existe una referencia histórica, pero todavía "
                        "no hay suficientes registros para evaluar "                                    
                        "anomalías estadísticas."                 
                    )
                }) 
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

        reconstruccion_temporal = (
            self.reconstructor_temporal.reconstruir(
                historicos
            )
        )

        variables = self._extraer_variables(
            actuales, "datos_actuales"
        )

            if isinstance(actuales, dict):

            from datetime import datetime
            from zoneinfo import ZoneInfo

            zona = ZoneInfo("America/Mexico_City")
            ahora = datetime.now(zona)

            productos = actuales.get("productos", [])
            ventas = actuales.get("ventas", [])

            inventario_total = sum(
                float(p["cantidad"])
                for p in productos
                if isinstance(p, dict)
                and self._es_numero(p.get("cantidad"))
            ) if isinstance(productos, list) else 0

            variables.append({
                "entidad_id": "negocio",
                "variable": "inventario",
                "valor": inventario_total,
                "tipo_dato": "actual",
                "origen": "datos_actuales"
            })

            periodos = {
                "ventas_dia": 0.0,
                "ventas_semana": 0.0,
                "ventas_mes": 0.0
            }

            inicio_semana = (
                ahora.date().toordinal() - ahora.weekday()
            )

            for venta in ventas if isinstance(ventas, list) else []:

                if not isinstance(venta, dict):
                    continue

                total = venta.get("total")
                fecha = venta.get("fecha")

                if not self._es_numero(total) or not fecha:
                    continue

                try:
                    fecha_venta = datetime.fromisoformat(
                        str(fecha).replace("Z", "+00:00")
                    )

                    if fecha_venta.tzinfo is None:
                        fecha_venta = fecha_venta.replace(tzinfo=zona)

                    fecha_venta = fecha_venta.astimezone(zona)

                except (ValueError, TypeError):
                    continue

                if fecha_venta.date() == ahora.date():
                    periodos["ventas_dia"] += float(total)

                if (
                    fecha_venta.date().toordinal() >= inicio_semana
                    and fecha_venta.date() <= ahora.date()
                ):
                    periodos["ventas_semana"] += float(total)

                if (
                    fecha_venta.year == ahora.year
                    and fecha_venta.month == ahora.month
                ):
                    periodos["ventas_mes"] += float(total)

            for nombre, valor in periodos.items():
                variables.append({
                    "entidad_id": "negocio",
                    "variable": nombre,
                    "valor": valor,
                    "tipo_dato": "actual",
                    "origen": "datos_actuales"
                })

        comparaciones, observaciones, incertidumbres = (
            self._comparar(variables, historicos)
        )

        transiciones = self._analizar_transiciones(historial)

        tendencias = self._detectar_tendencias(
            historial,
            reconstruccion_temporal
        )

        relaciones = self._detectar_relaciones(variables)

        anomalias_relacionadas = self._detectar_anomalias_relacionadas(
            observaciones,
            relaciones
        )

        resultado = {
            "ok": True,
            "estado": "exploracion_completada",
            "variables_encontradas": len(variables),
            "variables": variables,
            "comparaciones": comparaciones,
            "observaciones": observaciones,
            "incertidumbres": incertidumbres,
            "transiciones": transiciones,
            "reconstruccion_temporal": reconstruccion_temporal,
            "tendencias": tendencias,
            "relaciones": relaciones,
            "anomalias_relacionadas": anomalias_relacionadas,
            "conclusiones": [],
            "nota": (
                "Las variaciones son señales para investigar. "
                "Ninguna constituye por sí sola un problema "
                "o una causa confirmada."
            )
        }

        self.ultima_exploracion = copy.deepcopy(resultado)

        return resultado

    def _analizar_transiciones(self, historial):
        grupos = self._agrupar_historial(historial)
        resultados = []

        for clave, registros in grupos.items():
            transiciones = [
                r for r in registros
                if r.get("tipo") == "actual"
            ]

            anteriores = [
                r for r in registros
                if r.get("tipo") == "anterior"
            ]

            if not transiciones:
                continue

            valores = [
                r["valor"] for r in transiciones
                if self._es_numero(r.get("valor"))
            ]

            if not valores:
                continue

            for anterior, actual in zip(anteriores, transiciones):
                valor_anterior = anterior["valor"]
                valor_actual = actual["valor"]
                variacion = valor_actual - valor_anterior

                porcentaje = (
                    variacion / valor_anterior * 100
                    if valor_anterior != 0
                    else None
                )

                resultados.append({
                    "entidad_id": clave[0],
                    "variable": clave[1],
                    "fecha": actual["fecha"],
                    "valor_anterior": valor_anterior,
                    "valor_actual": valor_actual,
                    "variacion": variacion,
                    "variacion_porcentual": porcentaje,
                    "estado": "transicion_observada"
                })                                

        return resultados

    def _detectar_tendencias(
        self,
        historial,
        reconstruccion_temporal=None
    ):
        series = (
            reconstruccion_temporal.get("series_temporales", [])
            if isinstance(reconstruccion_temporal, dict)
            else []
        )
        resultados = []

        for serie in series:

            if not isinstance(serie, dict):
                continue

            clave = (
                serie.get("entidad_id"),
                serie.get("variable")
            )

            integridad = serie.get("integridad")

            if integridad not in (
                "consistente",
                "requiere_revision"
            ):
                continue

            if integridad == "requiere_revision":
                problemas = serie.get("problemas", [])

                if not isinstance(problemas, list):
                    continue

                if not serie.get("evidencia_temporal_confiable", False):
                    if not problemas:
                        continue
                
            ordenados = serie.get("estados", [])
            
            valores = [
                estado.get("valor")
                for estado in ordenados
                if isinstance(estado, dict)
                and self._es_numero(estado.get("valor"))
            ]               

            if len(valores) < 3:
                continue

            diferencias = [
                valores[i] - valores[i - 1]
                for i in range(1, len(valores))
            ]

            positivas = sum(x > 0 for x in diferencias)
            negativas = sum(x < 0 for x in diferencias)

            if positivas == len(diferencias):
                tendencia = "creciente"
            elif negativas == len(diferencias):
                tendencia = "decreciente"
            elif positivas == 0 and negativas == 0:
                tendencia = "estable"
            else:
                tendencia = "variable"

            resultados.append({
                "entidad_id": clave[0],
                "variable": clave[1],
                "tendencia": tendencia,
                "cantidad_registros": len(valores),
                "variacion_total": valores[-1] - valores[0],
                "estado": (
                    "tendencia_observada"
                    if serie.get("integridad") == "consistente"
                    else "tendencia_preliminar"
                ),
                "integridad_temporal": integridad,
                "evidencia_temporal_confiable": (
                    serie.get("evidencia_temporal_confiable") is True
                ),
                "requiere_revision": integridad != "consistente",                
                "problemas_temporales": serie.get("problemas", [])
            })

        return resultados

    def _detectar_relaciones(self, variables):
        grupos = {}

        for variable in variables:
            if variable.get("tipo_dato") != "actual":
                continue
            entidad = variable.get("entidad_id")
            nombre = variable.get("variable")

            if nombre.startswith("ventas["):
                continue
            valor = variable.get("valor")

            if not self._es_numero(valor):
                continue

            grupos.setdefault(entidad, {})[nombre] = valor

        relaciones = []

        for entidad, datos in grupos.items():
            nombres = list(datos)

            for i in range(len(nombres)):
                for j in range(i + 1, len(nombres)):
                    primero = nombres[i]
                    segundo = nombres[j]

                    relacion_id = (
                        f"relacion-{uuid.uuid5(
                            uuid.NAMESPACE_URL,
                            str(entidad) + '|' + primero + '|' + segundo
                        )}"
                    )

                    relaciones.append({
                        "entidad_id": entidad,
                        "variable_1": primero,
                        "id": relacion_id,
                        "relacion_id": relacion_id,
                        "variables": [primero, segundo],
                        "mecanismos_candidatos": [],
                        "variable_2": segundo,
                        "valor_1": datos[primero],
                        "valor_2": datos[segundo],
                        "estado": "coexistencia_observada",
                        "evidencias": [],
                        "cantidad_observaciones": 1,
                        "asociacion_confirmada": False,
                        "causalidad_confirmada": False,
                        "requiere_investigacion": True
                  })                        

        return relaciones

    def _detectar_anomalias_relacionadas(
        self,
        observaciones,
        relaciones
    ):
        anomalas = {
            (
                o.get("entidad_id"),
                o.get("variable")
            )
            for o in observaciones
            if o.get("problema_confirmado") is False
        }

        resultados = []

        for relacion in relaciones:
            clave_1 = (
                relacion.get("entidad_id"),
                relacion.get("variable_1")
            )
            clave_2 = (
                relacion.get("entidad_id"),
                relacion.get("variable_2")
            )

            if clave_1 in anomalas or clave_2 in anomalas:
                resultados.append({
                    **relacion,
                    "anomalia_relacionada": True,
                    "anomalia_confirmada": False,
                    "causalidad_confirmada": False,
                    "requiere_investigacion": True,
                    "estado_investigacion": "pendiente"
                })

        return resultados
