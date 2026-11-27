
import copy

class RazonadorBIA:

    def __init__(self):
        self.ultima_investigacion = None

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

        contexto = {
            "hechos": {
                "datos_actuales": {
                    "origen": "datos_actuales",
                    "estado": "recibido_no_verificado",
                    "contenido": actuales
                },
                "historial": {
                    "origen": "historial",
                    "estado": "recibido_no_verificado",
                    "contenido": historicos
                }
            },

            "conocimientos": {
                "origen": "bia_maestro",
                "estado": "conocimiento_ensenado",
                "contenido": conocimientos
            },

            "hipotesis": [],
            "evidencias": [],
            "conclusiones": [],
            "incertidumbres": []
        }

        return contexto

    def analizar(
        self,
        datos_actuales,
        historial,
        conocimientos_maestro
    ):
        contexto = self.preparar_contexto(
            datos_actuales,
            historial,
            conocimientos_maestro
        )

        hipotesis = self._generar_hipotesis(contexto)

        contexto["hipotesis"] = hipotesis

        resultado = {
            "ok": True,
            "estado": "hipotesis_generadas",
            "contexto": contexto,
            "investigaciones": [],
            "resumen": {
                "hechos": 2,
                "conocimientos": len(
                    contexto["conocimientos"]["contenido"]
                ),
                "hipotesis": len(hipotesis),
                "evidencias": 0,
                "conclusiones": 0,
                "incertidumbres": 0
            }
        }

        self.ultima_investigacion = resultado

        return resultado


    def _generar_hipotesis(self, contexto):

        datos = contexto["hechos"]["datos_actuales"]["contenido"]
        historial = contexto["hechos"]["historial"]["contenido"]

        hipotesis = []

        ventas_actuales = datos.get("ventas")

        if (
            isinstance(ventas_actuales, bool)
            or not isinstance(ventas_actuales, (int, float))
        ):
            return hipotesis

        if not isinstance(historial, list) or not historial:
            return hipotesis

        ventas_historicas = []

        for registro in historial:
            if not isinstance(registro, dict):
                continue

            venta = registro.get("ventas")

            if (
                isinstance(venta, (int, float))
                and not isinstance(venta, bool)
            ):
                ventas_historicas.append(venta)

        if not ventas_historicas:
            return hipotesis

        valores = ventas_historicas + [ventas_actuales]

        if len(valores) < 2:
            return hipotesis

        if all(
            valores[i] < valores[i + 1]
            for i in range(len(valores) - 1)
        ):
            hipotesis.append({
                "id": "H001",
                "tipo": "tendencia",
                "descripcion": (
                    "Las ventas muestran una tendencia ascendente "
                    "en los periodos disponibles."
                ),
                "estado": "pendiente_de_investigacion",
                "evidencias_iniciales": {
                    "ventas": valores
                },
                "certeza": "indeterminada"
            })

        return hipotesis

