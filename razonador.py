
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

        resultado = {
            "ok": True,
            "estado": "contexto_preparado",
            "contexto": contexto,
            "hipotesis": [],
            "evidencias": [],
            "conclusiones": [],
            "incertidumbres": []
        }

        self.ultima_investigacion = resultado

        return resultado

