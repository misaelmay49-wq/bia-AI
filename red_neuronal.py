
import json
import math
import os
import tempfile
from neurona import Neurona

class Capa:
    def __init__(self, num_neuronas, entradas_por_neurona, salidas_siguiente=1, id_capa=0):
        self.neuronas = [
            Neurona(
                entradas_por_neurona,
                salidas_siguiente=salidas_siguiente,
                id_neurona=i,
                id_capa=id_capa
            )
            for i in range(num_neuronas)
        ]

    def procesar(self, datos):
        return [n.pensar(datos) for n in self.neuronas]

class RedNeuronal:
    def __init__(self):
        self.ARQUITECTURA = {
            "entradas": 6,
            "oculta_neuronas": 5,
            "oculta_pesos_por_neurona": 6,
            "salida_neuronas": 3,
            "salida_pesos_por_neurona": 5,
            "version": "bia_v1"
        }

        self.capa_oculta = Capa(
            num_neuronas=5,
            entradas_por_neurona=6,
            salidas_siguiente=5,
            id_capa=0
        )

        self.capa_salida = Capa(
            num_neuronas=3,
            entradas_por_neurona=5,
            salidas_siguiente=3,
            id_capa=1
        )

    def _es_numero(self, x):
        if isinstance(x, bool):
            return False
        if not isinstance(x, (int, float)):
            return False
        return math.isfinite(float(x))

    def _validar_lista_numeros(self, datos, cantidad, nombre):
        if not isinstance(datos, (list, tuple)):
            raise ValueError(f"{nombre} debe ser lista, viene {type(datos).__name__}")
        if len(datos) != cantidad:
            raise ValueError(f"{nombre} debe tener {cantidad} valores, tiene {len(datos)}")
        for i, x in enumerate(datos):
            if not self._es_numero(x):
                raise ValueError(f"{nombre}[{i}] no es numero finito, viene {x}")
        return list(datos)

    def pensar(self, datos):
        datos = self._validar_lista_numeros(datos, 6, "Entrada pensar()")
        salida_oculta = self.capa_oculta.procesar(datos)
        salida_final = self.capa_salida.procesar(salida_oculta)
        return {
            "rentabilidad": round(salida_final[0], 4),
            "anomalia": round(salida_final[1], 4),
            "tendencia": round(salida_final[2], 4),
            "_oculta": salida_oculta,
            "_salida": salida_final,
        }

    def aprender(self, datos, esperados, tasa=0.1):
        datos = self._validar_lista_numeros(datos, 6, "Entrada aprender()")
        esperados = self._validar_lista_numeros(esperados, 3, "Esperados")
        if not self._es_numero(tasa):
            raise ValueError(f"Tasa debe ser numero finito, viene {tasa}")
        if tasa <= 0:
            raise ValueError(f"Tasa debe ser positiva, viene {tasa}")

        resultado = self.pensar(datos)
        salida_final = resultado["_salida"]
        pesos_viejos_salida = [list(n.pesos) for n in self.capa_salida.neuronas]

        deltas_salida = []
        for i, n in enumerate(self.capa_salida.neuronas):
            error = esperados[i] - salida_final[i]
            deltas_salida.append(error * n.derivada())

        deltas_oculta = []
        for j, n in enumerate(self.capa_oculta.neuronas):
            error_oculto = 0
            for i in range(3):
                error_oculto += deltas_salida[i] * pesos_viejos_salida[i][j]
            deltas_oculta.append(error_oculto * n.derivada())

        for i, n in enumerate(self.capa_salida.neuronas):
            n.aprender(deltas_salida[i], tasa)
        for j, n in enumerate(self.capa_oculta.neuronas):
            n.aprender(deltas_oculta[j], tasa)

        return [esperados[i] - salida_final[i] for i in range(3)]

     def obtener_datos(self):
         return {
             "arquitectura": self.ARQUITECTURA,
             "oculta": [
                 {"pesos": list(n.pesos), "sesgo": n.sesgo}
                 for n in self.capa_oculta.neuronas
             ],
             "salida": [
                 {"pesos": list(n.pesos), "sesgo": n.sesgo}
                 for n in self.capa_salida.neuronas
             ]
         }

    def guardar(self, archivo="pesos_bia.json"):
        
        datos = {
            "arquitectura": self.ARQUITECTURA,
            "oculta": [{"pesos": n.pesos, "sesgo": n.sesgo} for n in self.capa_oculta.neuronas],
            "salida": [{"pesos": n.pesos, "sesgo": n.sesgo} for n in self.capa_salida.neuronas],
        }

        ruta_tmp = None
        try:
            carpeta = os.path.dirname(os.path.abspath(archivo)) or "."
            fd, ruta_tmp = tempfile.mkstemp(dir=carpeta, suffix=".tmp", prefix="pesos_bia_")

            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(datos, f, indent=2, allow_nan=False)

            os.replace(ruta_tmp, archivo)
            print(f"Pesos guardados en {archivo} - Guardado seguro")
            return True

        except Exception as e:
            if ruta_tmp and os.path.exists(ruta_tmp):
                try:
                    os.remove(ruta_tmp)
                except:
                    pass
            print(f"Error al guardar: {e} - Se conservaron los pesos anteriores")
            return False

    def _validar_arquitectura(self, datos):
        if "arquitectura" not in datos:
            return False, "Falta 'arquitectura' en el archivo"
        arq = datos["arquitectura"]
        if not isinstance(arq, dict):
            return False, "Arquitectura debe ser un diccionario"
        esperada = self.ARQUITECTURA
        for campo in ["version", "entradas", "oculta_neuronas", "oculta_pesos_por_neurona", "salida_neuronas", "salida_pesos_por_neurona"]:
            if campo not in arq:
                return False, f"Arquitectura sin campo '{campo}'"
            if arq[campo] != esperada[campo]:
                return False, f"Arquitectura incorrecta: {campo} debe ser {esperada[campo]}, viene {arq[campo]}"
        return True, ""

    def _validar_capa(self, lista, num_neuronas, num_pesos, nombre):
        if not isinstance(lista, list):
            return False, f"{nombre} debe ser una lista"
        if len(lista) != num_neuronas:
            return False, f"{nombre} debe tener {num_neuronas} neuronas, tiene {len(lista)}"
        for i, n in enumerate(lista):
            if not isinstance(n, dict):
                return False, f"{nombre} neurona {i} debe ser diccionario, viene {type(n).__name__}"
            if "pesos" not in n or "sesgo" not in n:
                return False, f"{nombre} neurona {i} sin 'pesos' o 'sesgo'"
            if not isinstance(n["pesos"], list):
                return False, f"{nombre} neurona {i} 'pesos' debe ser lista"
            if len(n["pesos"]) != num_pesos:
                return False, f"{nombre} neurona {i} debe tener {num_pesos} pesos, tiene {len(n['pesos'])}"
            if not all(self._es_numero(x) for x in n["pesos"]):
                return False, f"{nombre} neurona {i} tiene pesos no validos (no numero, inf o nan)"
            if not self._es_numero(n["sesgo"]):
                return False, f"{nombre} neurona {i} sesgo no valido (no numero, inf o nan)"
        return True, ""

    def _validar_datos(self, datos):
        if not isinstance(datos, dict):
            return False, "El archivo no es un diccionario"
        if "oculta" not in datos or "salida" not in datos:
            return False, "Faltan 'oculta' o 'salida'"
        valido, motivo = self._validar_arquitectura(datos)
        if not valido:
            return False, motivo
        valido, motivo = self._validar_capa(datos["oculta"], 5, 6, "Oculta")
        if not valido:
            return False, motivo
        valido, motivo = self._validar_capa(datos["salida"], 3, 5, "Salida")
        if not valido:
            return False, motivo
        return True, ""

    def cargar(self, archivo="pesos_bia.json"):
        try:
            with open(archivo, "r", encoding="utf-8") as f:
                datos = json.load(f)
        except FileNotFoundError:
            print("No hay pesos guardados todavia, se usara Xavier inicial")
            return self
        except json.JSONDecodeError:
            print(f"Archivo {archivo} esta corrupto, se usara Xavier inicial")
            return self
        except Exception as e:
            print(f"Error al leer {archivo}: {e}, se usara Xavier inicial")
            return self

        valido, motivo = self._validar_datos(datos)
        if not valido:
            print(f"Archivo {archivo} RECHAZADO: {motivo}")
            print("Se usara Xavier inicial, no se cargo red defectuosa")
            return self

        oculta_nueva = [(list(d["pesos"]), d["sesgo"]) for d in datos["oculta"]]
        salida_nueva = [(list(d["pesos"]), d["sesgo"]) for d in datos["salida"]]

        for n, (pesos, sesgo) in zip(self.capa_oculta.neuronas, oculta_nueva):
            n.pesos = pesos; n.sesgo = sesgo
        for n, (pesos, sesgo) in zip(self.capa_salida.neuronas, salida_nueva):
            n.pesos = pesos; n.sesgo = sesgo

        print(f"Pesos cargados desde {archivo} - Validados y correctos")
        return self

    def cargar_desde_datos(self, datos):

        valido, motivo = self._validar_datos(datos)

        if not valido:
            print(f"Pesos de Neon RECHAZADOS: {motivo}")
            return False

        oculta_nueva = [
            (list(d["pesos"]), d["sesgo"])
            for d in datos["oculta"]
        ]

        salida_nueva = [
            (list(d["pesos"]), d["sesgo"])
            for d in datos["salida"]
        ]

        for n, (pesos, sesgo) in zip(
            self.capa_oculta.neuronas, oculta_nueva
        ):
            n.pesos = pesos
            n.sesgo = sesgo

        for n, (pesos, sesgo) in zip(
            self.capa_salida.neuronas, salida_nueva
        ):
            n.pesos = pesos
            n.sesgo = sesgo

        print("Pesos recuperados de Neon - Validados y correctos")
        return True
