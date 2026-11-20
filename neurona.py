
import math
import random

class Neurona:
    def __init__(self, entradas, salidas_siguiente=1, id_neurona=0, id_capa=0, semilla=42):
        
        limite = math.sqrt(6.0 / (entradas + salidas_siguiente)) if (entradas + salidas_siguiente) > 0 else 1.0

        semilla_unica = semilla + (id_capa * 10000) + (id_neurona * 1000) + (entradas * 10) + salidas_siguiente
        rnd = random.Random(semilla_unica)

        self.pesos = [rnd.uniform(-limite, limite) for _ in range(entradas)]

        self.sesgo = 0.0

        self.ultima_salida = 0.0
        self.ultimas_entradas = []

    def procesar(self, datos):
        if len(datos) != len(self.pesos):
            raise ValueError("Cantidad de entradas incorrecta")
        suma = self.sesgo
        for dato, peso in zip(datos, self.pesos):
            suma += dato * peso
        return suma

    def activacion(self, suma):
        
        try:
            return 1 / (1 + math.exp(-suma))
        except OverflowError:
            return 0.0 if suma < 0 else 1.0

    def pensar(self, datos):
        self.ultimas_entradas = list(datos)
        self.ultima_salida = self.activacion(self.procesar(datos))
        return self.ultima_salida

    def derivada(self):
        return self.ultima_salida * (1 - self.ultima_salida)

    def aprender(self, delta, tasa=0.1):
        for i in range(len(self.pesos)):
            self.pesos[i] += tasa * delta * self.ultimas_entradas[i]
        self.sesgo += tasa * delta
        return self.pesos
import
