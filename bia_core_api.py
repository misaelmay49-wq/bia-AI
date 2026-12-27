
import os
import hmac

from flask import Flask, request, jsonify
from functools import wraps
from conector_bialink import ConectorBIALink
from memoria_bia import MemoriaBIA
from bia_ai import BIAAI

bia_ai = None


def obtener_bia_ai():
    global bia_ai

    if bia_ai is None:
        bia_ai = BIAAI()

    return bia_ai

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

@app.route("/api/core/estructura", methods=["GET"])
@autenticar_bia_link
def consultar_estructura():
    try:
        resultado = obtener_bia_ai().inicializar_estructura()
        return jsonify(resultado), 200

    except Exception as error:
        return jsonify({
            "ok": False,
            "error": str(error)
        }), 500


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

    ventas_guardadas = 0
    ventas_duplicadas = 0
    errores_persistencia = 0

    for venta in resultado.get("ventas", []):
        fecha = venta.get("fecha")

        datos_venta = {
            "venta_id": venta["venta_id"],
            "producto_id": venta.get("producto_id"),
            "nombre_producto": venta.get("nombre_producto"),
            "cantidad": str(venta.get("cantidad")),
            "precio_unitario": str(venta.get("precio_unitario")),
            "costo_unitario": str(venta.get("costo_unitario")),
            "total": str(venta.get("total")),
            "ganancia": str(venta.get("ganancia")),
            "fecha": fecha.isoformat() if fecha else None
        }

        guardado = memoria.guardar_acontecimiento(
            usuario_id=usuario_id,
            tipo="venta",
            datos=datos_venta,
            fuente="bialink_ventas",
            fuente_evento_id=str(venta["venta_id"]),
            entidad_tipo="producto",
            entidad_id=str(venta.get("producto_id"))
            if venta.get("producto_id") is not None else None,
            fecha_evento=fecha
        )

        if not guardado.get("ok"):
            errores_persistencia += 1
        elif guardado.get("duplicado"):
            ventas_duplicadas += 1
        else:
            ventas_guardadas += 1

    
    # Persistir estados y cambios del inventario.
    import hashlib
    import json

    productos_guardados = 0
    productos_sin_cambios = 0
    errores_inventario = 0

    for producto in resultado.get("productos", []):
        producto_id = producto.get("producto_id")

        if producto_id is None:
            errores_inventario += 1
            continue

        estado_actual = {
            "producto_id": str(producto_id),
            "nombre": producto.get("nombre"),
            "precio": str(producto.get("precio")),
            "costo": str(producto.get("costo")),
            "cantidad": str(producto.get("cantidad")),
            "categoria_id": str(producto.get("categoria_id"))
            if producto.get("categoria_id") is not None else None
        }

        anterior = memoria.consultar_ultimo_estado_producto(
            usuario_id, producto_id
        )

        if anterior and anterior.get("datos") == estado_actual:
            productos_sin_cambios += 1
            continue

        cambios = {}

        if anterior:
            estado_anterior = anterior["datos"]

            for campo, valor in estado_actual.items():
                if estado_anterior.get(campo) != valor:
                    cambios[campo] = {
                        "anterior": estado_anterior.get(campo),
                        "actual": valor
                    }

        huella = hashlib.sha256(
            json.dumps(
                estado_actual,
                sort_keys=True,
                ensure_ascii=False
            ).encode("utf-8")
        ).hexdigest()

        datos_inventario = {
            **estado_actual,
            "estado_anterior": anterior.get("datos") if anterior else None,
            "cambios": cambios,
            "tipo_registro": "inicial" if anterior is None else "cambio"
        }

        guardado = memoria.guardar_acontecimiento(
            usuario_id=usuario_id,
            tipo="inventario_estado",
            datos=datos_inventario,
            fuente="bialink_inventario",
            fuente_evento_id=f"{producto_id}:{huella}",
            entidad_tipo="producto",
            entidad_id=str(producto_id)
        )

        if not guardado.get("ok"):
            errores_inventario += 1
        elif not guardado.get("duplicado"):
            productos_guardados += 1
        else:
            productos_sin_cambios += 1


    
    # Preparar los datos actuales para el motor cognitivo.
    datos_actuales = {
        "productos": [
            {
                "producto_id": str(p.get("producto_id")),
                "nombre": p.get("nombre"),
                "precio": p.get("precio"),
                "costo": p.get("costo"),
                "cantidad": p.get("cantidad")
            }
            for p in resultado.get("productos", [])
        ],
        "ventas": [
            {
                "venta_id": str(v.get("venta_id")),
                "producto_id": str(v.get("producto_id")),
                "cantidad": v.get("cantidad"),
                "precio_unitario": v.get("precio_unitario"),
                "costo_unitario": v.get("costo_unitario"),
                "total": v.get("total"),
                "ganancia": v.get("ganancia")
            }
            for v in resultado.get("ventas", [])
        ]
    }

    # Ejecutar el análisis cognitivo.
    analisis = obtener_bia_ai().analizar_negocio(
        usuario_id=usuario_id,
        datos_actuales=datos_actuales
    )

    if not analisis.get("ok"):
        return jsonify({
            "ok": False,
            "error": "No se pudo completar el análisis de BIA AI",
            "analisis": analisis
        }), 500

    persistencia_incompleta = (
        errores_persistencia > 0 or errores_inventario > 0
    )

    analisis["calidad_historial"] = {
        "completo": not persistencia_incompleta,
        "requiere_revision": persistencia_incompleta,
        "errores_ventas": errores_persistencia,
        "errores_inventario": errores_inventario
    }


    return jsonify({
    "ok": True,
    "negocio": resultado,
    "persistencia": {
        "ventas_guardadas": ventas_guardadas,
        "ventas_duplicadas": ventas_duplicadas,
        "errores": errores_persistencia,
        "productos_guardados": productos_guardados,
        "productos_sin_cambios": productos_sin_cambios,
        "errores_inventario": errores_inventario
    },
    "analisis": analisis
})

if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=puerto,
        debug=False
    )


