# neurona.py - Paso 1
# y = f(x1*w1 + x2*w2 + b)

import math

class Neurona:
    def __init__(self, entradas):
        self.pesos = [0.5 for _ in range(entradas)]
        self.sesgo = 0.0

    def procesar(self, datos):
        if len(datos) != len(self.pesos):
            raise ValueError("Cantidad de entradas incorrecta")
        suma = self.sesgo
        for dato, peso in zip(datos, self.pesos):
            suma += dato * peso
        return suma

    def activacion(self, suma):
        # f(x) - convierte la suma a un numero entre 0 y 1
        try:
            return 1 / (1 + math.exp(-suma))
        except OverflowError:
            return 0.0 if suma < 0 else 1.0

    def pensar(self, datos):
        # Junta todo: y = f(x1*w1 + x2*w2 + b)
        return self.activacion(self.procesar(datos))

    def aprender(self, datos, error, tasa=0.1):
        # Corrige sus pesos segun el error, asi aprende
        for i in range(len(self.pesos)):
            self.pesos[i] += tasa * error * datos[i]
        self.sesgo += tasa * error
        return self.pesos
