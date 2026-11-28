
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

    def _tipo_dato(self, valor):

        if valor is None:
            return "nulo"

        if isinstance(valor, bool):
            return "booleano"

        if isinstance(valor, (int, float)):
            return "numerico"

        if isinstance(valor, str):
            return "texto"

        if isinstance(valor, dict):
            return "estructura"

        if isinstance(valor, list):
            return "coleccion"

        return "desconocido"

    def _extraer_unidades(self, informacion):

        unidades = []

        def recorrer(valor, ruta):

            tipo = self._tipo_dato(valor)

            if isinstance(valor, dict):

                if not valor:
                    unidades.append({
                        "ruta": ruta,
                        "tipo": tipo,
                        "valor": {},
                        "estado": "pendiente_de_interpretacion"
                    })
                    return

                for clave, contenido in valor.items():

                    nueva_ruta = (
                        f"{ruta}.{clave}" if ruta else str(clave)
                    )

                    recorrer(contenido, nueva_ruta)

            elif isinstance(valor, list):

                if not valor:
                    unidades.append({
                        "ruta": ruta,
                        "tipo": tipo,
                        "valor": [],
                        "estado": "pendiente_de_interpretacion"
                    })
                    return

                for indice, contenido in enumerate(valor):

                    nueva_ruta = f"{ruta}[{indice}]"

                    recorrer(contenido, nueva_ruta)

            else:

                unidades.append({
                    "ruta": ruta,
                    "tipo": tipo,
                    "valor": copy.deepcopy(valor),
                    "estado": "pendiente_de_interpretacion"
                })

        recorrer(informacion, "informacion")

        return unidades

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
            raise ValueError(
                "La procedencia debe ser un diccionario"
            )

        if not isinstance(contexto, dict):
            raise ValueError(
                "El contexto debe ser un diccionario"
            )

        unidades = self._extraer_unidades(informacion)

        representacion = {
            "id": str(uuid.uuid4()),

            "informacion_original": informacion,

            "tipo_entrada": self._tipo_dato(informacion),

            "unidades_informacion": unidades,

            "conceptos": [],
            "afirmaciones": [],
            "relaciones": [],
            "eventos": [],

            "observaciones": [],

            "contexto": copy.deepcopy(contexto),

            "procedencia": {
                **copy.deepcopy(procedencia),
                "fecha_recepcion": datetime.now(
                    timezone.utc
                ).isoformat()
            },

            "estado": "recibido_sin_comprender",

            "hechos_comprobados": [],
            "incertidumbres": [],
            "interpretaciones_alternativas": [],

            "evaluacion": {
                "estructura_extraida": True,
                "interpretacion_completa": False,
                "requiere_verificacion": True
            }
        }

        self.ultima_interpretacion = copy.deepcopy(
            representacion
        )

        return representacion
