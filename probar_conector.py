from conector_bialink import ConectorBIALink

conector = ConectorBIALink()

resultado = conector.obtener_datos_negocio(
    usuario_id=1
)

if resultado["ok"]:
    print("CONEXIÓN EXITOSA")
    print("Negocio:", resultado["usuario_id"])
    print("Productos:", len(resultado["productos"]))
    print("Ventas:", len(resultado["ventas"]))
    print("Integridad:", resultado["integridad"])
else:
    print("ERROR:", resultado["error"])
