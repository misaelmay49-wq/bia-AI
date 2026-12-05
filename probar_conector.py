
from conector_bialink import ConectorBIALink

conector = ConectorBIALink()

resultado = conector.obtener_datos_negocio(
    usuario_id=7
)

if resultado["ok"]:
    print("CONEXIÓN EXITOSA")
    print("Negocio:", resultado["usuario_id"])
    print("Productos:", len(resultado["productos"]))
    print("Ventas válidas:", len(resultado["ventas"]))
    print("Integridad:", resultado["integridad"])
    print("Incidencias:", resultado["incidencias"])
else:
    print("ERROR:", resultado["error"])
