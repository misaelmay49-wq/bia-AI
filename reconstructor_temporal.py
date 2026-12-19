import copy
import math
from datetime import datetime


class ReconstructorTemporalBIA:

    def __init__(self):
        self.ultima_reconstruccion = None

    def _numero(self, valor):
        try:
            numero = float(valor)
            return numero if math.isfinite(numero) else None
        except (TypeError, ValueError):
            return None

    def _fecha(self, valor):
        if hasattr(valor, "isoformat"):
            return valor.isoformat()

        if not isinstance(valor, str) or not valor.strip():
            return None

        try:
            fecha = datetime.fromisoformat(
                valor.replace("Z", "+00:00")
            )
            return fecha.isoformat()
        except ValueError:
            return None

    def reconstruir(self, historial):

        if not isinstance(historial, list):
            raise ValueError(
                "El historial debe ser una lista"
            )

        grupos = {}
        incertidumbres = []
        descartados = 0

        for indice, acontecimiento in enumerate(historial):

            if not isinstance(acontecimiento, dict):
                descartados += 1
                continue

            datos = acontecimiento.get("datos")

            if not isinstance(datos, dict):
                descartados += 1
                continue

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
                            "variable": variable,
                            "fecha": fecha
                        })
                        continue

                    clave = (str(entidad_id), str(variable))

                    grupos.setdefault(clave, []).append({
                        "fecha": fecha,
                        "anterior": anterior,
                        "actual": actual,
                        "indice_origen": indice,
                        "tipo": "transicion"
                    })

            else:

                for variable, valor in datos.items():

                    if variable in (
                        "id", "usuario_id", "negocio_id",
                        "producto_id", "cliente_id",
                        "proveedor_id", "entidad_id",
                        "cambios", "estado_anterior"
                    ):
                        continue

                    numero = self._numero(valor)

                    if numero is None:
                        continue

                    clave = (str(entidad_id), str(variable))

                    grupos.setdefault(clave, []).append({
                        "fecha": fecha,
                        "valor": numero,
                        "indice_origen": indice,
                        "tipo": "estado"
                    })

        series = []

        for (entidad_id, variable), registros in grupos.items():

            registros.sort(
                key=lambda r: (r["fecha"], r["indice_origen"])
            )

            estados = []
            problemas = []
            estado_conocido = None
            fecha_anterior = None

            for registro in registros:

                if (
                    fecha_anterior is not None
                    and registro["fecha"] < fecha_anterior
                ):
                    problemas.append("orden_temporal_inconsistente")

                fecha_anterior = registro["fecha"]

                if registro["tipo"] == "estado":

                    valor = registro["valor"]

                    if (
                        estado_conocido is not None
                        and estado_conocido != valor
                    ):
                        problemas.append(
                            "cambio_entre_estados_sin_transicion"
                        )

                    estados.append({
                        "fecha": registro["fecha"],
                        "valor": valor,
                        "origen": "estado_observado"
                    })

                    estado_conocido = valor

                else:

                    anterior = registro["anterior"]
                    actual = registro["actual"]

                    if (
                        estado_conocido is not None
                        and not math.isclose(
                            estado_conocido,
                            anterior,
                            rel_tol=1e-9,
                            abs_tol=1e-9
                        )
                    ):
                        problemas.append(
                            "transicion_no_coincide_con_estado_previo"
                        )

                    estados.append({
                        "fecha": registro["fecha"],
                        "valor": actual,
                        "origen": "transicion"
                    })

                    estado_conocido = actual

            series.append({
                "entidad_id": entidad_id,
                "variable": variable,
                "cantidad_registros": len(registros),
                "cantidad_estados": len(estados),
                "estados": estados,
                "integridad": (
                    "consistente" if not problemas
                    else "requiere_revision"
                ),
                "problemas": sorted(set(problemas))
            })

        resultado = {
            "ok": True,
            "estado": "reconstruccion_completada",
            "total_series": len(series),
            "series_temporales": series,
            "incertidumbres": incertidumbres,
            "registros_descartados": descartados
        }

        self.ultima_reconstruccion = copy.deepcopy(resultado)

        return resultado
