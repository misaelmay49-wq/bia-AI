
import copy

class RazonadorBIA:

    def __init__(self):
        self.ultima_investigacion = None

        self.motor_cognitivo = None
        self.generador_hipotesis = None
        self.evaluador_evidencias = None
        self.memoria = None

        self.historial_razonamiento = []
        self.max_historial = 100

    def conectar_componentes(
        self,
        motor_cognitivo=None,
        generador_hipotesis=None,
        evaluador_evidencias=None,
        memoria=None
    ):
        componentes = {
            "motor_cognitivo": motor_cognitivo,
            "generador_hipotesis": generador_hipotesis,
            "evaluador_evidencias": evaluador_evidencias,
            "memoria": memoria
    }

    for nombre, componente in componentes.items():

        if componente is not None and not callable(
            getattr(componente, "__class__", None)
        ):
            raise TypeError(
                f"Componente inválido: {nombre}"
            )

    for nombre, componente in componentes.items():

        if componente is not None:
            setattr(self, nombre, componente)

    return {
        "ok": True,
        "componentes_conectados": [
            nombre
            for nombre, componente in componentes.items()
            if componente is not None
        ]
    }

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

        return {
            "datos_recibidos": {
                "contenido": actuales,
                "estado": "pendiente_de_verificacion"
            },

            "historial_recibido": {
                "contenido": historicos,
                "estado": "pendiente_de_analisis"
            },

            "conocimientos_maestro": {
                "contenido": conocimientos,
                "origen": "bia_maestro"
            },

            "interpretacion": {
                "observaciones": [],
                "hechos_verificados": [],
                "incertidumbres": []
            },

            "hipotesis": [],
            "evidencias": [],
            "conclusiones": []
        }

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
            "investigaciones": [],
            "conclusiones": []
        }

        self.ultima_investigacion = resultado

        return resultado
