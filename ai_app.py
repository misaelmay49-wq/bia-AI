from flask import Flask, render_template, request, jsonify
from functools import wraps
import os
from bia_ai_maestro import Maestro

app = Flask(__name__)
bia = Maestro()

AUTH_ACTIVO = os.environ.get("BIA_AUTH", "on").lower() != "off"
PASSWORD = os.environ.get("BIA_PASSWORD")
if AUTH_ACTIVO and not PASSWORD:
    raise RuntimeError("Falta BIA_PASSWORD")
if not PASSWORD:
    PASSWORD = "off"
USUARIO = os.environ.get("BIA_USER", "jalupa")

def login_requerido(f):
    @wraps(f)
    def decorado(*args, **kwargs):
        if not AUTH_ACTIVO:
            return f(*args, **kwargs)
        auth = request.authorization
        if not auth or auth.username != USUARIO or auth.password != PASSWORD:
            return jsonify({"error": "No autorizado"}), 401, {'WWW-Authenticate': 'Basic realm="BIA Maestro"'}
        return f(*args, **kwargs)
    return decorado

@app.route("/")
@login_requerido
def home():
    return render_template("maestro.html")

@app.route("/api/ensenar", methods=["POST"])
@login_requerido
def api_ensenar():
    if not request.is_json:
        return jsonify({"error": "Se requiere JSON"}), 400
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "JSON malformado"}), 400
    if not isinstance(data, dict):
        return jsonify({"error": "JSON debe ser objeto"}), 400
    texto = data.get("texto")
    tipo = data.get("tipo")
    if texto is None or tipo is None:
        return jsonify({"error": "Faltan campos: texto y tipo"}), 400
    if not isinstance(texto, str) or not isinstance(tipo, str):
        return jsonify({"error": "texto y tipo deben ser texto"}), 400

    variables_objetivo = data.get("variables_objetivo", [])
    operacion = data.get("operacion")
    condiciones = data.get("condiciones", [])
    limitaciones = data.get("limitaciones", [])

    if not isinstance(variables_objetivo, list):
        return jsonify({"error": "variables_objetivo debe ser una lista"}), 400

    if operacion is not None and not isinstance(operacion, str):
        return jsonify({"error": "operacion debe ser texto"}), 400

    if not isinstance(condiciones, list) or not isinstance(limitaciones, list):
        return jsonify({"error": "condiciones y limitaciones deben ser listas"}), 400

    resultado = bia.ensenar(
        texto,
        tipo,
        variables_objetivo,
        operacion,
        condiciones,
        limitaciones
    )

    resultado = bia.ensenar(
        texto,
        tipo,
        variables_objetivo
    )

    if not isinstance(resultado, dict):
        return jsonify({"error": "Respuesta interna inesperada"}), 500

    # Validación estricta punto A: ok debe ser booleano real
    ok_val = resultado.get("ok")
    if ok_val is True:
        return jsonify({"mensaje": resultado.get("mensaje"), "total": bia.contar(), "registro": resultado.get("registro")})
    elif ok_val is False:
        return jsonify({"error": resultado.get("error", "Error"), "total": bia.contar()}), 400
    else:
        return jsonify({"error": "Contrato interno inválido: ok debe ser booleano"}), 500

@app.route("/api/listar")
@login_requerido
def api_listar():
    return jsonify(bia.ver_todo())

@app.route("/api/buscar/<termino>")
@login_requerido
def api_buscar(termino):
    return jsonify(bia.buscar(termino))

@app.route("/api/contar")
@login_requerido
def api_contar():
    return jsonify({"total": bia.contar()})

@app.route("/api/diagnostico")
@login_requerido
def api_diagnostico():
    return jsonify({"conexion": bia.diagnostico_conexion()})

if __name__ == "__main__":
    host = os.environ.get("BIA_HOST", "127.0.0.1")
    debug_mode = os.environ.get("BIA_ENV") == "dev"
    app.run(host=host, port=5000, debug=debug_mode)
