
import copy
import itertools
import uuid


class GeneradorSoluciones:

    def __init__(self, max_mecanismos_por_solucion=3):
        self.ultima_generacion = []
        self.max_mecanismos = max_mecanismos_por_solucion

    def _validar_lista(self, datos, nombre):

        if datos is None:
            return []

        if not isinstance(datos, list):
            raise ValueError(
                f"'{nombre}' debe ser una lista"
            )

        return copy.deepcopy(datos)

    def _validar_diccionario(self, datos, nombre):

        if datos is None:
            return {}

        if not isinstance(datos, dict):
            raise ValueError(
                f"'{nombre}' debe ser un diccionario"
            )

        return copy.deepcopy(datos)

    def _obtener_variables(self, hipotesis):

        variables = set()

        relacionadas = hipotesis.get(
            "variables_relacionadas",
            []
        )

        if isinstance(relacionadas, list):
            for variable in relacionadas:
                if isinstance(variable, str):
                    variables.add(variable)

        relacion = hipotesis.get("relacion", {})

        if isinstance(relacion, dict):

            relacionadas = relacion.get(
                "variables",
                []
            )

            if isinstance(relacionadas, list):
                for variable in relacionadas:
                    if isinstance(variable, str):
                        variables.add(variable)

        return variables

    def _mecanismo_relacionado(
        self,
        mecanismo,
        variables
    ):

        objetivos = mecanismo.get(
            "variables_objetivo",
            []
        )

        if not isinstance(objetivos, list):
            return False

        if not variables:
            return False

        return bool(
            variables.intersection(objetivos)
        )

    def _compatibles(self, mecanismos):

        ids = {
            m.get("id")
            for m in mecanismos
        }

        for mecanismo in mecanismos:

            conflictos = mecanismo.get(
                "conflictos_con",
                []
            )

            if not isinstance(conflictos, list):
                return False

            if ids.intersection(conflictos):
                return False

        return True

    def _crear_alternativa(
        self,
        hipotesis,
        mecanismos,
        problema,
        contexto
    ):

        return {

            "id": str(uuid.uuid4()),

            "problema": copy.deepcopy(problema),

            "hipotesis_id": hipotesis["id"],

            "causa_investigada": copy.deepcopy(
                hipotesis
            ),

            "mecanismos": copy.deepcopy(
                mecanismos
            ),

            "razonamiento_generativo": {
                "variables_intervenidas": list({
                    variable
                    for mecanismo in mecanismos
                    for variable in mecanismo.get(
                        "variables_objetivo",
                        []
                    )
                }),

                "fundamento": [
                    mecanismo.get("justificacion", "")
                    for mecanismo in mecanismos
                ],

                "origenes": [
                    mecanismo.get("origen", "no_especificado")
                    for mecanismo in mecanismos
                ]
            },

            "contexto": copy.deepcopy(contexto),

            "consecuencias_previstas": [],

            "riesgos": [],

            "evidencias": [],

            "estado": "pendiente_de_investigacion",

            "certeza": "indeterminada"

        }

    def generar(
        self,
        problema,
        hipotesis,
        mecanismos_transformacion,
        datos_negocio=None,
        conocimientos_maestro=None,
        relaciones=None,
        restricciones=None
    ):

        problema = self._validar_diccionario(
            problema,
            "problema"
        )

        hipotesis = self._validar_lista(
            hipotesis,
            "hipotesis"
        )

        mecanismos_transformacion = self._validar_lista(
            mecanismos_transformacion,
            "mecanismos_transformacion"
        )

        datos_negocio = self._validar_diccionario(
            datos_negocio,
            "datos_negocio"
        )

        conocimientos_maestro = self._validar_diccionario(
            conocimientos_maestro,
            "conocimientos_maestro"
        )

        relaciones = self._validar_lista(
            relaciones,
            "relaciones"
        )

        restricciones = self._validar_diccionario(
            restricciones,
            "restricciones"
        )

        contexto = {
            "datos_negocio": datos_negocio,
            "conocimientos_maestro": conocimientos_maestro,
            "relaciones": relaciones,
            "restricciones": restricciones
        }

        soluciones = []
        hipotesis_sin_mecanismos = []

        mecanismos_validos = []

        for mecanismo in mecanismos_transformacion:

            if not isinstance(mecanismo, dict):
                continue

            mecanismo_id = mecanismo.get("id")

            if not isinstance(mecanismo_id, str):
                continue

            if not mecanismo_id:
                continue

            operacion = mecanismo.get("operacion")

            if not isinstance(operacion, str):
                continue

            if not operacion.strip():
                continue

            mecanismos_validos.append(mecanismo)

        for hipotesis_actual in hipotesis:

            if not isinstance(hipotesis_actual, dict):
                continue

            hipotesis_id = hipotesis_actual.get("id")

            if not isinstance(hipotesis_id, str):
                continue

            variables = self._obtener_variables(
                hipotesis_actual
            )

            candidatos = [
                mecanismo
                for mecanismo in mecanismos_validos
                if self._mecanismo_relacionado(
                    mecanismo,
                    variables
                )
            ]

            if not candidatos:

                hipotesis_sin_mecanismos.append({
                    "hipotesis_id": hipotesis_id,
                    "estado": "sin_mecanismos_relacionados"
                })

                continue

            limite = min(
                self.max_mecanismos,
                len(candidatos)
            )

            for cantidad in range(1, limite + 1):

                for combinacion in itertools.combinations(
                    candidatos,
                    cantidad
                ):

                    if not self._compatibles(combinacion):
                        continue

                    alternativa = self._crear_alternativa(
                        hipotesis_actual,
                        list(combinacion),
                        problema,
                        contexto
                    )

                    soluciones.append(alternativa)

        self.ultima_generacion = copy.deepcopy(
            soluciones
        )

        return {

            "ok": True,

            "total": len(soluciones),

            "soluciones": soluciones,

            "hipotesis_sin_mecanismos": (
                hipotesis_sin_mecanismos
            )

        }
