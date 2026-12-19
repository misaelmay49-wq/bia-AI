import copy
import json
import math
from datetime import datetime, timezone


class ReconstructorTemporalBIA:

    CAMPOS_IDENTIDAD = {
        "id",
        "usuario_id",
        "negocio_id",
        "producto_id",
        "cliente_id",
        "proveedor_id",
        "entidad_id",
        "cambios",
        "estado_anterior"
    }

    def __init__(self):
        self.ultima_reconstruccion = None

    def _numero(self, valor):
        if isinstance(valor, bool):
            return None

        try:
            numero = float(valor)
            return numero if math.isfinite(numero) else None
        except (TypeError, ValueError, OverflowError):
            return None

    def _fecha(self, valor):

        if isinstance(valor, datetime):
            fecha = valor

        elif isinstance(valor, str) and valor.strip():
            try:
                fecha = datetime.fromisoformat(
                    valor.replace("Z", "+00:00")
                )
            except ValueError:
                return None
        else:
            return None

        tiene_zona = (
            fecha.tzinfo is not None
            and fecha.utcoffset() is not None
        )

        if tiene_zona:
            normalizada = fecha.astimezone(timezone.utc)
        else:
            normalizada = fecha

        return {
            "original": fecha.isoformat(),
            "orden": normalizada,
            "con_zona": tiene_zona
        }

    def _iguales(self, a, b):
        return math.isclose(
            a,
            b,
            rel_tol=1e-9,
            abs_tol=1e-9
        )

    def _identidad_evento(self, acontecimiento, indice):

        fuente_id = acontecimiento.get("fuente_evento_id")

        if fuente_id is not None:
            return ("fuente", str(fuente_id))

        evento_id = acontecimiento.get("id")

        if evento_id is not None:
            return ("id", str(evento_id))

        return ("indice", indice)

    def _firma_datos(self, acontecimiento):

        contenido = {
            "datos": acontecimiento.get("datos"),
            "fecha_evento": str(
                acontecimiento.get("fecha_evento")
                or acontecimiento.get("fecha")
                or acontecimiento.get("created_at")
            ),
            "entidad_tipo": acontecimiento.get("entidad_tipo"),
            "entidad_id": acontecimiento.get("entidad_id"),
            "tipo": acontecimiento.get("tipo")
        }

        return json.dumps(
            contenido,
            sort_keys=True,
            ensure_ascii=False,
            default=str
        )

    def reconstruir(self, historial):

        if not isinstance(historial, list):
            raise ValueError(
                "El historial debe ser una lista"
            )

        grupos = {}
        incertidumbres = []
        descartados = 0
        eventos_vistos = {}
        duplicados_globales = 0

        for indice, acontecimiento in enumerate(historial):

            if not isinstance(acontecimiento, dict):
                descartados += 1
                continue

            datos = acontecimiento.get("datos")

            if not isinstance(datos, dict):
                descartados += 1
                continue

            identidad_evento = self._identidad_evento(
                acontecimiento,
                indice
            )

            firma = self._firma_datos(acontecimiento)

            if identidad_evento in eventos_vistos:

                if eventos_vistos[identidad_evento] == firma:
                    duplicados_globales += 1
                    continue

                incertidumbres.append({
                    "tipo": "identificador_evento_con_datos_distintos",
                    "identificador": str(identidad_evento),
                    "indice": indice
                })

                descartados += 1
                continue

            eventos_vistos[identidad_evento] = firma

            fecha_original = (
                acontecimiento.get("fecha_evento")
                or acontecimiento.get("fecha")
                or acontecimiento.get("created_at")
            )

            fecha = self._fecha(fecha_original)

            if fecha is None:
                incertidumbres.append({
                    "tipo": "fecha_invalida",
                    "indice": indice
                })
                descartados += 1
                continue

            entidad_id = (
                acontecimiento.get("entidad_id")
                or datos.get("producto_id")
            )

            entidad_tipo = (
                acontecimiento.get("entidad_tipo")
                or "desconocido"
            )

            if entidad_id is None:
                incertidumbres.append({
                    "tipo": "entidad_no_identificada",
                    "indice": indice
                })
                descartados += 1
                continue

            cambios = datos.get("cambios", {})

            if isinstance(cambios, dict) and cambios:

                for variable, cambio in cambios.items():

                    if not isinstance(cambio, dict):
                        incertidumbres.append({
                            "tipo": "transicion_invalida",
                            "indice": indice,
                            "variable": str(variable)
                        })
                        continue

                    anterior = self._numero(
                        cambio.get("anterior")
                    )

                    actual = self._numero(
                        cambio.get("actual")
                    )

                    if anterior is None or actual is None:
                        incertidumbres.append({
                            "tipo": "transicion_incompleta",
                            "entidad_id": str(entidad_id),
                            "variable": str(variable),
                            "fecha": fecha["original"]
                        })
                        continue

                    clave = (
                        str(entidad_tipo),
                        str(entidad_id),
                        str(variable)
                    )

                    grupos.setdefault(clave, []).append({
                        "fecha": fecha,
                        "anterior": anterior,
                        "actual": actual,
                        "indice_origen": indice,
                        "evento_id": str(identidad_evento),
                        "tipo": "transicion"
                    })

            else:

                for variable, valor in datos.items():

                    if variable in self.CAMPOS_IDENTIDAD:
                        continue

                    numero = self._numero(valor)

                    if numero is None:
                        continue

                    clave = (
                        str(entidad_tipo),
                        str(entidad_id),
                        str(variable)
                    )

                    grupos.setdefault(clave, []).append({
                        "fecha": fecha,
                        "valor": numero,
                        "indice_origen": indice,
                        "evento_id": str(identidad_evento),
                        "tipo": "estado"
                    })

        series = []

        for (
            entidad_tipo,
            entidad_id,
            variable
        ), registros in grupos.items():

            problemas = []
            estados = []

            zonas = {
                r["fecha"]["con_zona"]
                for r in registros
            }

            zonas_mezcladas = len(zonas) > 1

            if zonas_mezcladas:
                problemas.append(
                    "zonas_horarias_mezcladas"
                )

                incertidumbres.append({
                    "tipo": "referencias_temporales_incompatibles",
                    "entidad_tipo": entidad_tipo,
                    "entidad_id": entidad_id,
                    "variable": variable
                })

                registros.sort(
                    key=lambda r: r["indice_origen"]
                )

            else:
                registros.sort(
                    key=lambda r: (
                        r["fecha"]["orden"],
                        r["indice_origen"]
                    )
                )

            fechas = {}

            for registro in registros:

                orden = registro["fecha"]["orden"]

                fechas.setdefault(
                    orden, []
                ).append(registro)

            fechas_ambiguas = [
                grupo
                for grupo in fechas.values()
                if len(grupo) > 1
            ]

            if fechas_ambiguas:
                problemas.append(
                    "acontecimientos_con_fecha_igual"
                )

                incertidumbres.append({
                    "tipo": "orden_temporal_ambiguo",
                    "entidad_tipo": entidad_tipo,
                    "entidad_id": entidad_id,
                    "variable": variable,
                    "cantidad_grupos": len(fechas_ambiguas)
                })

            estado_conocido = None
            transiciones = 0
            estados_iniciales = 0
            historial_inicial_incompleto = False

            for registro in registros:

                fecha = registro["fecha"]["original"]

                if registro["tipo"] == "estado":

                    valor = registro["valor"]
                    estados_iniciales += 1

                    if (
                        estado_conocido is not None
                        and not self._iguales(
                            estado_conocido,
                            valor
                        )
                    ):
                        problemas.append(
                            "cambio_entre_estados_sin_transicion"
                        )

                    estados.append({
                        "fecha": fecha,
                        "valor": valor,
                        "origen": "estado_observado",
                        "evento_id": registro["evento_id"]
                    })

                    estado_conocido = valor

                else:

                    anterior = registro["anterior"]
                    actual = registro["actual"]
                    transiciones += 1

                    if estado_conocido is None:
                        historial_inicial_incompleto = True

                    elif not self._iguales(
                        estado_conocido,
                        anterior
                    ):
                        problemas.append(
                            "transicion_no_coincide_con_estado_previo"
                        )

                    estados.append({
                        "fecha": fecha,
                        "valor": actual,
                        "origen": "transicion",
                        "evento_id": registro["evento_id"]
                    })

                    estado_conocido = actual

            if historial_inicial_incompleto:
                problemas.append(
                    "historial_sin_estado_inicial"
                )

            problemas = sorted(set(problemas))

            confiable = not problemas

            series.append({
                "entidad_tipo": entidad_tipo,
                "entidad_id": entidad_id,
                "variable": variable,
                "cantidad_registros": len(registros),
                "cantidad_estados": len(estados),
                "cantidad_transiciones": transiciones,
                "estados_iniciales_observados": estados_iniciales,
                "estados": estados,
                "historial_inicial_completo": (
                    not historial_inicial_incompleto
                ),
                "integridad": (
                    "consistente"
                    if confiable
                    else "requiere_revision"
                ),
                "evidencia_temporal_confiable": confiable,
                "problemas": problemas
            })

        resultado = {
            "ok": True,
            "estado": "reconstruccion_completada",
            "total_series": len(series),
            "series_temporales": series,
            "incertidumbres": incertidumbres,
            "registros_descartados": descartados,
            "duplicados_detectados": duplicados_globales
        }

        self.ultima_reconstruccion = copy.deepcopy(
            resultado
        )

        return resultado
