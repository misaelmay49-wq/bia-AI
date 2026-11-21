
from red_neuronal import RedNeuronal

EJEMPLOS = [
    
    {"entrada": [0.9, 0.2, 0.6, 0.9, 0.5, 0.6], "esperado": [0.9, 0.1, 0.9]},
    
    {"entrada": [0.9, 0.9, 0.6, 0.9, 0.5, 0.6], "esperado": [0.2, 0.2, 0.6]},
    
    {"entrada": [0.2, 0.2, 0.8, 0.2, 0.5, 0.5], "esperado": [0.2, 0.1, 0.2]},
    
    {"entrada": [0.0, 0.0, 0.8, 0.0, 0.5, 0.8], "esperado": [0.0, 0.9, 0.1]},
    
    {"entrada": [0.5, 0.5, 0.2, 0.5, 0.5, 0.5], "esperado": [0.5, 0.3, 0.5]},
    
    {"entrada": [0.4, 0.3, 0.6, 0.3, 0.9, 0.5], "esperado": [0.6, 0.2, 0.4]},
    
    {"entrada": [1.0, 0.4, 0.4, 1.0, 0.5, 0.3], "esperado": [0.8, 0.8, 0.9]},

    {"entrada": [0.0, 0.0, 0.0, 0.4, 0.5, 0.6], "esperado": [0.0, 0.7, 0.1]},
    
    {"entrada": [0.6, 0.1, 0.7, 0.6, 0.5, 0.6], "esperado": [0.8, 0.1, 0.6]},
    
    {"entrada": [0.1, 0.4, 1.0, 0.1, 0.5, 0.5], "esperado": [0.1, 0.4, 0.1]},
    
    {"entrada": [0.8, 0.4, 0.5, 0.8, 0.5, 0.5], "esperado": [0.7, 0.1, 0.8]},
    
    {"entrada": [0.1, 0.1, 0.1, 0.1, 0.5, 0.5], "esperado": [0.1, 0.1, 0.1]},
]

def calcular_error(red):
    error_total = 0
    for e in EJEMPLOS:
        r = red.pensar(e["entrada"])
        pred = r["_salida"]
        error_total += sum(abs(pred[i] - e["esperado"][i]) for i in range(3))
    return error_total

def probar(red, titulo="PRUEBA"):
    print(f"\n=== {titulo} ===")
    error_total = 0
    for e in EJEMPLOS:
        r = red.pensar(e["entrada"])
        pred = r["_salida"]
        pred_mostrar = [round(x, 4) for x in pred]
        error = sum(abs(pred[i] - e["esperado"][i]) for i in range(3))
        error_total += error
        print(f"Esperado {e['esperado']} -> Red dice {pred_mostrar} | Error {round(error, 4)}")
    print(f"Error total: {round(error_total, 4)}")
    return error_total

def entrenar(vueltas=500, tasa=0.3):
    red = RedNeuronal()
    red.cargar("pesos_bia.json")
    error_antes = probar(red, "ANTES DE ENTRENAR")
    print(f"\n--- Entrenando {vueltas} vueltas con {len(EJEMPLOS)} ejemplos ---")
    for vuelta in range(vueltas):
        for e in EJEMPLOS:
            red.aprender(e["entrada"], e["esperado"], tasa=tasa)
        if vuelta % 100 == 0:
            error_vuelta = calcular_error(red)
            print(f"Vuelta {vuelta} - Error: {round(error_vuelta, 4)}")
    error_despues = probar(red, "DESPUES DE ENTRENAR")
    print(f"\n=== RESULTADO FINAL ===")
    print(f"Error antes: {round(error_antes, 4)}")
    print(f"Error despues: {round(error_despues, 4)}")
    if error_despues < error_antes:
        print("SI APRENDIO - El error bajo con medicion precisa y comparable")
    else:
        print("NO APRENDIO - Hay que revisar tasa o ejemplos")
    
    ok = red.guardar("pesos_bia.json")

    if ok:
        print("Memoria guardada correctamente")

        print("\n=== PRUEBA DE RECUPERACION DE MEMORIA ===")

        red_nueva = RedNeuronal()

        if red_nueva.cargar("pesos_bia.json"):
            print("Memoria cargada correctamente")

            datos_prueba = EJEMPLOS[0]["entrada"]

            resultado_original = red.pensar(datos_prueba)["_salida"]
            resultado_cargado = red_nueva.pensar(datos_prueba)["_salida"]

            print("Red original:", resultado_original)
            print("Red recuperada:", resultado_cargado)

            diferencias = [
                abs(resultado_original[i] - resultado_cargado[i])
                for i in range(3)
            ]

            if max(diferencias) < 0.000001:
                print("PRUEBA SUPERADA: La memoria se recupero correctamente")
            else:
                print("ERROR: Los resultados no coinciden")
        else:
            print("ERROR: No se pudo recuperar la memoria")
    else:
        print("FALLO al guardar memoria")
    return red

        

if __name__ == "__main__":
    entrenar(vueltas=500, tasa=0.3)
