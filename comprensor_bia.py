
import copy
import uuid
from datetime import datetime, timezone


class ComprensorBIA:

    def __init__(self):
        self.ultima_interpretacion = None

    def _validar_entrada(self, informacion):

        if not isinstance(informacion, (str, dict, list)):
            raise ValueError(
                "La información debe ser texto, diccionario o lista"
            )

        return copy.deepcopy(informacion)

    def crear_representacion(
        self,
        informacion,
        procedencia=None,
        contexto=None
    ):

        informacion = self._validar_entrada(informacion)

        if procedencia is None:
            procedencia = {}

        if contexto is None:
            contexto = {}

        if not isinstance(procedencia, dict):
            raise ValueError("La procedencia debe ser un diccionario")

        if not isinstance(contexto, dict):
            raise ValueError("El contexto debe ser un diccionario")

        representacion = {
            "id": str(uuid.uuid4()),

            "informacion_original": informacion,

            "conceptos": [],
            "afirmaciones": [],
            "relaciones": [],
            "eventos": [],

            "contexto": copy.deepcopy(contexto),

            "procedencia": {
                **copy.deepcopy(procedencia),
                "fecha_recepcion": datetime.now(
                    timezone.utc
                ).isoformat()
            },

            "estado": "sin_interpretar",

            "hechos_comprobados": [],
            "incertidumbres": [],
            "interpretaciones_alternativas": [],

            "evaluacion": {
                "interpretacion_completa": False,
                "requiere_verificacion": True
            }
        }

        self.ultima_interpretacion = copy.deepcopy(
            representacion
        )

        return representacion

