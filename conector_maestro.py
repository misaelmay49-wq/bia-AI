
import os
import json
import base64
from urllib.request import Request, urlopen
from urllib.parse import quote
from urllib.error import HTTPError, URLError


class ConectorMaestro:

    def __init__(self):
        self.url = os.environ.get("BIA_MAESTRO_URL", "").rstrip("/")
        self.usuario = os.environ.get("BIA_MAESTRO_USER")
        self.password = os.environ.get("BIA_MAESTRO_PASSWORD")

        if not self.url:
            raise ValueError("Falta BIA_MAESTRO_URL")

        if not self.usuario or not self.password:
            raise ValueError("Faltan credenciales de BIA Maestro")

    def _solicitar(self, ruta):
        credenciales = f"{self.usuario}:{self.password}"
        token = base64.b64encode(
            credenciales.encode("utf-8")
        ).decode("ascii")

        solicitud = Request(
            self.url + ruta,
            headers={
                "Authorization": f"Basic {token}",
                "Accept": "application/json"
            }
        )

        try:
            with urlopen(solicitud, timeout=15) as respuesta:
                datos = json.loads(
                    respuesta.read().decode("utf-8")
                )

            if not isinstance(datos, (list, dict)):
                raise ValueError("Respuesta de Maestro inválida")

            return datos

        except HTTPError as e:
            raise ConnectionError(
                f"Error HTTP de Maestro: {e.code}"
            ) from e

        except URLError as e:
            raise ConnectionError(
                f"No se pudo conectar con Maestro: {e.reason}"
            ) from e

        except json.JSONDecodeError as e:
            raise ValueError(
                "Maestro devolvió JSON inválido"
            ) from e

    def obtener_todos(self):
        datos = self._solicitar("/api/listar")

        if not isinstance(datos, list):
            raise ValueError("La lista de conocimientos es inválida")

        return datos

    def buscar(self, termino):
        if not isinstance(termino, str) or not termino.strip():
            raise ValueError("El término de búsqueda no es válido")

        termino = quote(termino.strip(), safe="")
        datos = self._solicitar(f"/api/buscar/{termino}")

        if not isinstance(datos, list):
            raise ValueError("La búsqueda devolvió datos inválidos")

        return datos
