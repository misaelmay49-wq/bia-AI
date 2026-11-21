from red_neuronal import RedNeuronal

red = RedNeuronal()

datos = [0.8, 0.4, 0.7, 0.6, 0.5, 0.9]

resultado = red.pensar(datos)

print("PRUEBA DE BIA AI")
print("Rentabilidad:", resultado["rentabilidad"])
print("Anomalia:", resultado["anomalia"])
print("Tendencia:", resultado["tendencia"])

assert len(resultado["_salida"]) == 3
assert all(0 <= x <= 1 for x in resultado["_salida"])

print("PRUEBA SUPERADA")
