
import os
import hmac

from flask import Flask, request, jsonify
from functools import wraps
from conector_bialink import ConectorBIALink
from memoria_bia import MemoriaBIA

app = Flask(__name__)
conector_bialink = ConectorBIALink()
memoria = MemoriaBIA()

# Credencial exclusiva para la comunicación BIA LINK ↔ BIA AI.
BIA_LINK_API_TOKEN = os.environ.get("BIA_LINK_API_TOKEN")

if not BIA_LINK_API_TOKEN:
    raise RuntimeError(
        "Falta configurar BIA_LINK_API_TOKEN"
    )


def autenticar_bia_link(funcion):

    @wraps(funcion)
    def decorada(*args, **kwargs):

        token = request.headers.get("X-BIA-TOKEN", "")

        if not hmac.compare_digest(
            token,
            BIA_LINK_API_TOKEN
        ):
            return jsonify({
                "ok": False,
                "error": "No autorizado"
            }), 401

        return funcion(*args, **kwargs)

    return decorada


@app.route("/api/core/estado", methods=["GET"])
@autenticar_bia_link
def estado_core():

    return jsonify({
        "ok": True,
        "servicio": "BIA CORE",
        "estado": "disponible"
    })

@app.route("/api/core/negocio", methods=["POST"])
@autenticar_bia_link
def recibir_negocio():

    if not request.is_json:
        return jsonify({
            "ok": False,
            "error": "Se requiere JSON"
        }), 400

    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({
            "ok": False,
            "error": "Solicitud inválida"
        }), 400

    usuario_id = datos.get("usuario_id")

    if isinstance(usuario_id, bool) or not isinstance(usuario_id, int) or usuario_id <= 0:
        return jsonify({
            "ok": False,
            "error": "Identificador de negocio inválido"
        }), 400

    resultado = conector_bialink.obtener_datos_negocio(
        usuario_id=usuario_id
    )

    if not resultado.get("ok"):
        return jsonify({
            "ok": False,
            "error": resultado.get("error")
        }), 500

    registro = memoria.registrar_negocio(usuario_id)

    if not registro.get("ok"):
        return jsonify({
          "ok": False,
          "error": "No se pudo registrar el negocio en la memoria de BIA CORE"
        }), 500

    return jsonify({
        "ok": True,
        "negocio": resultado
    })

if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=puerto,
        debug=False
    )


