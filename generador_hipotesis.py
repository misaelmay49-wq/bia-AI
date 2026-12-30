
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

        return self._copiar_seguro(datos, nombre)

    def _copiar_seguro(self, datos, nombre):
        try:
            return copy.deepcopy(datos)
        except Exception as exc:
            raise ValueError(
                f"'{nombre}' contiene datos que no se pueden copiar de forma segura"
        ) from exc

    def generar(self, relaciones, contexto=None):

        relaciones = self._validar_lista(
            relaciones,
            "relaciones"
        )

        if contexto is None:
            contexto = {}

        if not isinstance(contexto, dict):
            raise ValueError(
                "El contexto debe ser un diccionario"
            )
        hipotesis = []

        exploracion = contexto.get("exploracion", {})

        if not isinstance(exploracion, dict):
            exploracion = {}

        comparaciones = exploracion.get("comparaciones", [])
        tendencias = exploracion.get("tendencias", [])
        transiciones = exploracion.get("transiciones", [])
        observaciones = exploracion.get("observaciones", [])
        incertidumbres = exploracion.get("incertidumbres", [])
        sin_explicaciones = []

        for relacion in relaciones:

            if not isinstance(relacion, dict):
                continue

            id_relacion = next(
                (
                    valor.strip()
                    for valor in (
                        relacion.get("relacion_id"),
                        relacion.get("id")
                    )
                    if isinstance(valor, str) and valor.strip()
                ),
                None
            )

            if not isinstance(id_relacion, str) or not id_relacion.strip():
                continue

            ids_relacion = {id_relacion}                

            candidatos = relacion.get(
                "mecanismos_candidatos",
                []
            )

            if not isinstance(candidatos, list):
                candidatos = []

            mecanismos_procesados = set()
            candidatos_validos = 0

            variables = relacion.get("variables", [])
            preguntas = []
            predicciones = []

            variables_normalizadas = {
                str(v).strip().lower().split(".")[-1].split("[")[0]
                for v in variables
                if isinstance(v, str)
            }

            evidencias_relacionadas = []

            for grupo in (
                comparaciones,
                tendencias,
                transiciones,
                observaciones,
                incertidumbres
            ):
                if not isinstance(grupo, list):
                    continue

                for elemento in grupo:
                    if not isinstance(elemento, dict):
                        continue

                    nombre_variable = str(elemento.get("variable", "")).strip().lower().split(".")[-1].split("[")[0]

                    entidad_evidencia = str(elemento.get("entidad_id", ""))
                    entidad_relacion = str(relacion.get("entidad_id", ""))

                    if (
                        nombre_variable in variables_normalizadas
                        and entidad_evidencia == entidad_relacion
                    ):
                        if elemento not in evidencias_relacionadas:
                            evidencias_relacionadas.append(
                                copy.deepcopy(elemento)
                            )

                        if not any(
                            (
                                str(x.get("variable", "")).strip().lower().split(".")[-1].split("[")[0],
                                str(x.get("entidad_id", ""))
                            ) == clave
                            for x in evidencias_relacionadas
                        ):
                            evidencias_relacionadas.append(
                                copy.deepcopy(elemento)
                            )

            if isinstance(variables, list) and len(variables) >= 2:
                for variable in variables:
                    preguntas.append(
                        f"¿Qué cambios presenta {variable} "
                        "durante el periodo observado?"
                    )


            for mecanismo in candidatos:

                if not isinstance(mecanismo, dict):
                    continue

                operacion = mecanismo.get("operacion")
                condiciones = mecanismo.get("condiciones", [])
                limitaciones = mecanismo.get("limitaciones", [])

                if isinstance(operacion, str) and operacion.strip():
                    predicciones.append({
                        "tipo": "prediccion_derivada_del_mecanismo",
                        "descripcion": operacion.strip(),
                        "variables": copy.deepcopy(variables),
                        "condiciones_requeridas": (
                            copy.deepcopy(condiciones)
                            if isinstance(condiciones, list)
                            else []
                        ),
                        "limitaciones": (
                            copy.deepcopy(limitaciones)
                            if isinstance(limitaciones, list)
                            else []
                        ),
                        "estado": "pendiente_de_contraste",
                        "causalidad_confirmada": False
                    })

                id_mecanismo = mecanismo.get("relacion_id")

                if id_mecanismo is not None:
                    if (
                        not isinstance(id_mecanismo, str)
                        or id_mecanismo.strip() not in ids_relacion
                    ):
                        continue
                    
                descripcion = (
                    mecanismo.get("descripcion")
                    or mecanismo.get("texto")
                )

                if (
                    not isinstance(descripcion, str)
                    or not descripcion.strip()
                ):
                    continue

                clave_mecanismo = (
                    id_relacion,
                    descripcion.strip().lower()
                )

                if clave_mecanismo in mecanismos_procesados:
                    continue

                mecanismos_procesados.add(clave_mecanismo)
                candidatos_validos += 1
      

                hipotesis.append({
                    "id": str(uuid.uuid4()),

                    "relacion_id": id_relacion,
                    
                    "origen": "motor_cognitivo",
                    
                    "requiere_validacion": True,

                    "variables": self._copiar_seguro(
                        relacion.get("variables")
                        if isinstance(relacion.get("variables"), list)
                        else [],
                        "variables"
                    ),

                    "relacion": self._copiar_seguro(
                        relacion,
                        "relacion"
                    ),

                    "explicacion_posible": descripcion,

                    "mecanismo": self._copiar_seguro(
                        mecanismo,
                        "mecanismo"
                    ),

                    "contexto": self._copiar_seguro(
                        contexto,
                        "contexto"
                    ),                       

                    "estado": "pendiente_de_investigacion",

                    "certeza": "indeterminada",

                    "evidencias_favorables": [],

                    "evidencias_contrarias": [],

                    "preguntas_pendientes": preguntas,

                    "predicciones": predicciones,

                    "predicciones_pendientes": len(predicciones) == 0                                   
 
                })

            if candidatos_validos == 0:

                hipotesis.append({
                    "id": str(uuid.uuid4()),
                    "relacion_id": id_relacion,

                    "origen": "motor_cognitivo",
                    "requiere_validacion": True,

                    "variables": self._copiar_seguro(
                        relacion.get("variables")
                        if isinstance(relacion.get("variables"), list)
                        else [],
                        "variables"
                    ),

                    "relacion": self._copiar_seguro(
                        relacion,
                        "relacion"
                    ),
                        
                    "explicacion_posible": (
                        "La relación observada podría tener un "
                        "mecanismo explicativo aún no identificado."
                    ),
                    "mecanismo": None,
                    "contexto": self._copiar_seguro(
                        contexto,
                        "contexto"
                    ),
                    "estado": "pendiente_de_investigacion",
                    "certeza": "indeterminada",
                    "evidencias_favorables": [],
                    "evidencias_contrarias": [],
                    "preguntas_pendientes": [
                        f"¿Cómo se relaciona {variable} "
                        "con los cambios observados?"
                        for variable in variables
                        if isinstance(variable, str)
                    ],

                    "evidencias_relacionadas": self._copiar_seguro(
                        evidencias_relacionadas,
                        "evidencias_relacionadas"
                    ),

                    "predicciones": [],
                    "predicciones_pendientes": True
                })

                sin_explicaciones.append({
                    "relacion_id": id_relacion,
                    "estado": "sin_mecanismos_candidatos",
                    "motivo": (
                        "No existen mecanismos relacionados "
                        "y suficientemente identificados."
                    )
                })

        self.ultima_generacion = copy.deepcopy(
            hipotesis
        )

        return {
            "ok": True,
            "total": len(hipotesis),
            "hipotesis": hipotesis,
            "relaciones_sin_explicaciones": sin_explicaciones
        }
