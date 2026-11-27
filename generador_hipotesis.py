
import copy
import uuid

class GeneradorHipotesis:

    def __init__(self):
        self.ultima_generacion = []

    def _validar_lista(self, datos, nombre):

        if datos is None:
            return []

        if not isinstance(datos, list):
            raise ValueError(
                f"'{nombre}' debe ser una lista"
            )

        return copy.deepcopy(datos)

    def generar(
        self,
        relaciones,
        mecanismos,
        contexto=None
    ):

        relaciones = self._validar_lista(
            relaciones,
            "relaciones"
        )

        mecanismos = self._validar_lista(
            mecanismos,
            "mecanismos"
        )

        contexto = contexto or {}

        if not isinstance(contexto, dict):
            raise ValueError(
                "El contexto debe ser un diccionario"
            )

        hipotesis = []

        for relacion in relaciones:

            if not isinstance(relacion, dict):
                continue

            for mecanismo in mecanismos:

                if not isinstance(mecanismo, dict):
                    continue

                hipotesis.append({
                    "id": str(uuid.uuid4()),
                    "relacion": copy.deepcopy(relacion),
                    "explicacion_posible": copy.deepcopy(mecanismo),
                    "contexto": copy.deepcopy(contexto),
                    "estado": "pendiente_de_investigacion",
                    "certeza": "indeterminada",
                    "evidencias_favorables": [],
                    "evidencias_contrarias": [],
                    "preguntas_pendientes": []
                })

        self.ultima_generacion = copy.deepcopy(
            hipotesis
        )

        return {
            "ok": True,
            "total": len(hipotesis),
            "hipotesis": hipotesis
        }
