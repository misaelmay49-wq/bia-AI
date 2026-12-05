
import os
import hmac

from flask import Flask, request, jsonify
from functools import wraps
from conector_bialink import ConectorBIALink

app = Flask(__name__)
conector_bialink = ConectorBIALink()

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


if __name__ == "__main__":

    puerto = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=puerto,
        debug=False
    )

