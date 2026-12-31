import copy
import hashlib
import json
import math
import re
import unicodedata
import uuid

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
from zoneinfo import ZoneInfo
from collections import defaultdict, deque


class EvaluadorEvidencias:

    VERSION = "2.3.4"

    ZONA_HORARIA = ZoneInfo("America/Mexico_City")

    DIRECCIONES = {
        "favorable",
        "contraria",
        "neutral",
        "desconocida"
    }

    TIPOS_RELACION = {
        "directa",
        "indirecta",
        "correlacional",
        "temporal",
        "contextual",
        "desconocida"
    }

    DIMENSIONES_CALIDAD = (
        "integridad",
        "consistencia",
        "precision",
        "trazabilidad",
        "relevancia"
    )

    ALIAS_DIRECCIONES = {
        "a_favor": "favorable",
        "favor": "favorable",
        "positiva": "favorable",
        "apoya": "favorable",
        "en_contra": "contraria",
        "contra": "contraria",
        "negativa": "contraria",
        "refuta": "contraria",
        "sin_direccion": "neutral",
        "indeterminada": "desconocida",
        "no_determinada": "desconocida"
    }

    UNIDADES = {
        "masa": {
            "kg": Decimal("1"),
            "g": Decimal("0.001"),
            "mg": Decimal("0.000001")
        },
        "longitud": {
            "m": Decimal("1"),
            "cm": Decimal("0.01"),
            "mm": Decimal("0.001"),
            "km": Decimal("1000")
        },
        "volumen": {
            "l": Decimal("1"),
            "ml": Decimal("0.001")
        },
        "tiempo": {
            "s": Decimal("1"),
            "min": Decimal("60"),
            "h": Decimal("3600"),
            "dia": Decimal("86400"),
            "dias": Decimal("86400")
        },
        "moneda_mxn": {
            "mxn": Decimal("1"),
            "peso_mxn": Decimal("1"),
            "pesos_mxn": Decimal("1")
        },
        "moneda_usd": {
            "usd": Decimal("1"),
            "dolar_usd": Decimal("1"),
            "dolares_usd": Decimal("1")
        },
        "conteo": {
            "unidad": Decimal("1"),
            "unidades": Decimal("1"),
            "pieza": Decimal("1"),
            "piezas": Decimal("1")
        }
    }

    ALIAS_UNIDADES = {
        "kilogramo": "kg",
        "kilogramos": "kg",
        "gramo": "g",
        "gramos": "g",
        "miligramo": "mg",
        "miligramos": "mg",
        "metro": "m",
        "metros": "m",
        "centimetro": "cm",
        "centimetros": "cm",
        "milimetro": "mm",
        "milimetros": "mm",
        "kilometro": "km",
        "kilometros": "km",
        "litro": "l",
        "litros": "l",
        "mililitro": "ml",
        "mililitros": "ml",
        "segundo": "s",
        "segundos": "s",
        "minuto": "min",
        "minutos": "min",
        "hora": "h",
        "horas": "h",
        "día": "dia",
        "días": "dias",
        "unidad": "unidad",
        "unidades": "unidades",
        "pieza": "pieza",
        "piezas": "piezas",
        "pesos": "pesos_mxn",
        "peso": "peso_mxn",
        "dólar": "dolar_usd",
        "dólares": "dolares_usd"
    }

    LONGITUD_MAXIMA_IDENTIFICADOR = 256
    EXPONENTE_MAXIMO_IDENTIFICADOR = 256

    LONGITUD_MAXIMA_DECIMAL = 4096
    EXPONENTE_MAXIMO_DECIMAL = 4096

    LONGITUD_MAXIMA_ENTERO_SERIALIZACION = 4096

    PROFUNDIDAD_MAXIMA_OBJETO = 128

    PRECISION_MAXIMA_CONVERSION = 256

    def __init__(self):
        self.historial = []
        self.resultados_reales = []
        self.aprendizajes = []
        self.antiguedad_referencia_dias = 365
        self.minimo_fuentes_independientes = 2
        self.minimo_evidencias_evaluables = 1
        self.max_historial_evaluaciones = 1000
        self.estado = "preparado"
        self.ultima_evaluacion = None
        self.historial_evaluaciones = []

    # ---------------------------------------------------------
    # COPIAS SEGURAS
    # ---------------------------------------------------------

    def _copiar_seguro(self, valor, predeterminado=None):
        try:
            return copy.deepcopy(valor), True

        except Exception:
            return predeterminado, False

    def _lista(self, valor):
        if isinstance(valor, list):
            copia, correcta = self._copiar_seguro(
                valor,
                []
            )

            return copia if correcta else []

        if isinstance(valor, tuple):
            copia, correcta = self._copiar_seguro(
                valor,
                ()
            )

            return list(copia) if correcta else []

        return []

    def _diccionario(self, valor):
        if isinstance(valor, dict):
            copia, correcta = self._copiar_seguro(
                valor,
                {}
            )

            return copia if correcta else {}

        return {}

    # ---------------------------------------------------------
    # VALIDACIÓN Y NORMALIZACIÓN BÁSICA
    # ---------------------------------------------------------

    def _es_texto(self, valor):
        return (
            isinstance(valor, str)
            and bool(valor.strip())
        )

    def _numero(self, valor):
        if isinstance(valor, bool):
            return None

        if isinstance(valor, Decimal):
            if not valor.is_finite():
                return None

            if (
                valor > Decimal("1e308")
                or valor < Decimal("-1e308")
            ):
                return None

            try:
                numero = float(valor)

            except (
                TypeError,
                ValueError,
                OverflowError
            ):
                return None

            if numero == 0.0 and not valor.is_zero():
                return None

            return numero if math.isfinite(numero) else None

        if isinstance(valor, (int, float)):
            try:
                numero = float(valor)

            except (
                TypeError,
                ValueError,
                OverflowError
            ):
                return None

            return numero if math.isfinite(numero) else None

        if isinstance(valor, str):
            texto = valor.strip()

            if not texto:
                return None

            try:
                decimal = Decimal(texto)

                if not decimal.is_finite():
                    return None

                numero = float(decimal)

            except (
                InvalidOperation,
                TypeError,
                ValueError,
                OverflowError
            ):
                return None

            if numero == 0.0 and not decimal.is_zero():
                return None

            return numero if math.isfinite(numero) else None

        return None

    def _normalizar_texto(self, valor):
        if not isinstance(valor, str):
            return None

        return unicodedata.normalize(
            "NFC",
            valor.strip()
        )

    def _decimal_canonico(
        self,
        decimal,
        limitar_identificador=True
    ):
        """
        Representación decimal exacta sin Decimal.normalize().
        Comprueba los límites antes de construir cadenas grandes.
        No depende de la precisión del contexto decimal.
        """

        if not isinstance(decimal, Decimal):
            return None

        if not decimal.is_finite():
            return None

        if decimal.is_zero():
            return "0"

        if limitar_identificador:
            longitud_maxima = self.LONGITUD_MAXIMA_IDENTIFICADOR
            exponente_maximo = self.EXPONENTE_MAXIMO_IDENTIFICADOR
        else:
            longitud_maxima = self.LONGITUD_MAXIMA_DECIMAL
            exponente_maximo = self.EXPONENTE_MAXIMO_DECIMAL

        signo, digitos, exponente = decimal.as_tuple()

        cantidad_digitos = len(digitos)

        digitos_utiles = cantidad_digitos
        exponente_efectivo = exponente

        while (
            digitos_utiles > 0
            and digitos[digitos_utiles - 1] == 0
        ):
            digitos_utiles -= 1
            exponente_efectivo += 1

        if abs(exponente_efectivo) > exponente_maximo:
            return None

        if digitos_utiles == 0:
            return "0"

        if exponente_efectivo >= 0:
            longitud_estimada = (
                digitos_utiles + exponente_efectivo
            )
        else:
            posicion = (
                digitos_utiles + exponente_efectivo
            )

            if posicion > 0:
                longitud_estimada = digitos_utiles + 1
            else:
                longitud_estimada = (
                    2
                    + abs(posicion)
                    + digitos_utiles
                )

        if signo:
            longitud_estimada += 1

        if longitud_estimada > longitud_maxima:
            return None

        cifras = "".join(
            str(digitos[indice])
            for indice in range(digitos_utiles)
        )

        if exponente_efectivo >= 0:
            resultado = (
                cifras
                + ("0" * exponente_efectivo)
            )

        else:
            posicion = (
                len(cifras) + exponente_efectivo
            )

            if posicion > 0:
                resultado = (
                    cifras[:posicion]
                    + "."
                    + cifras[posicion:]
                )
            else:
                resultado = (
                    "0."
                    + ("0" * abs(posicion))
                    + cifras
                )

        if signo:
            resultado = "-" + resultado

        if len(resultado) > longitud_maxima:
            return None

        return resultado

    def _normalizar_identificador(self, valor):
        if valor is None or isinstance(valor, bool):
            return None

        if isinstance(valor, int):
            limite_bits = int(
                self.LONGITUD_MAXIMA_IDENTIFICADOR * 3.322
            ) + 2

            if valor.bit_length() > limite_bits:
                return None

            texto = str(valor)

            if len(texto) > self.LONGITUD_MAXIMA_IDENTIFICADOR:
                return None

            return texto

        if isinstance(valor, (Decimal, float)):
            if isinstance(valor, float):
                if not math.isfinite(valor):
                    return None

                try:
                    decimal = Decimal(repr(valor))

                except (InvalidOperation, ValueError):
                    return None

            else:
                decimal = valor

            if not decimal.is_finite():
                return None

            return self._decimal_canonico(
                decimal,
                limitar_identificador=True
            )

        if isinstance(valor, str):
            texto = unicodedata.normalize(
                "NFC",
                valor.strip()
            )

            if not texto:
                return None

            if len(texto) > self.LONGITUD_MAXIMA_IDENTIFICADOR:
                return None

            if texto.casefold() in {
                "nan",
                "+nan",
                "-nan",
                "infinity",
                "+infinity",
                "-infinity",
                "inf",
                "+inf",
                "-inf"
            }:
                return None

            # Los identificadores recibidos como texto conservan
            # los ceros iniciales porque pueden formar parte de su
            # identidad. Los enteros se representan de forma canónica.

            if re.fullmatch(r"[+-]?\d+", texto):
                signo = ""

                if texto.startswith("-"):
                    signo = "-"
                elif texto.startswith("+"):
                    signo = ""

                cuerpo = texto.lstrip("+-")

                if len(cuerpo) > 1 and cuerpo.startswith("0"):
                    return texto.casefold()

                cuerpo_normalizado = cuerpo.lstrip("0")

                if not cuerpo_normalizado:
                    return "0"

                return signo + cuerpo_normalizado

            return texto.casefold()

        return None

    def _normalizar_objeto_determinista(
        self,
        valor,
        _activos=None,
        _profundidad=0
    ):
        """
        Convierte tipos admitidos a estructuras estables.

        Detecta referencias circulares y limita la profundidad
        para evitar RecursionError por estructuras excesivamente
        anidadas.
        """

        if _activos is None:
            _activos = set()

        if _profundidad > self.PROFUNDIDAD_MAXIMA_OBJETO:
            raise ValueError(
                "Se superó la profundidad máxima permitida "
                "para la serialización determinista."
            )

        if valor is None:
            return None

        if isinstance(valor, bool):
            return valor

        if isinstance(valor, str):
            return unicodedata.normalize("NFC", valor)

        if isinstance(valor, int):
            limite_digitos = (
                self.LONGITUD_MAXIMA_ENTERO_SERIALIZACION
            )

            limite_bits = int(
                limite_digitos * 3.322
            ) + 2

            if valor.bit_length() > limite_bits:
                raise ValueError(
                    "El entero supera la longitud máxima "
                    "permitida para serialización."
                )

            try:
                longitud = len(str(abs(valor)))

            except (ValueError, OverflowError):
                raise ValueError(
                    "No se pudo validar la longitud del entero."
                )

            if longitud > limite_digitos:
                raise ValueError(
                    "El entero supera la longitud máxima "
                    "permitida para serialización."
                )

            return valor

        if isinstance(valor, float):
            if not math.isfinite(valor):
                raise ValueError(
                    "No se permiten valores numéricos no finitos."
                )

            return valor

        if isinstance(valor, Decimal):
            decimal = self._decimal_canonico(
                valor,
                limitar_identificador=False
            )

            if decimal is None:
                raise ValueError(
                    "El Decimal no puede representarse dentro de los límites."
                )

            return {
                "__decimal__": decimal
            }

        if isinstance(valor, datetime):
            if valor.tzinfo is None:
                valor = valor.replace(
                    tzinfo=self.ZONA_HORARIA
                )

            try:
                convertido = valor.astimezone(timezone.utc)

            except (OverflowError, ValueError, TypeError):
                raise ValueError(
                    "No se pudo normalizar la fecha."
                )

            return {
                "__datetime__": convertido.isoformat()
            }

        if isinstance(valor, date):
            return {
                "__date__": valor.isoformat()
            }

        if isinstance(valor, (dict, list, tuple, set, frozenset)):
            identidad = id(valor)

            if identidad in _activos:
                raise ValueError(
                    "Se detectó una referencia circular."
                )

            _activos.add(identidad)

            try:
                siguiente_profundidad = _profundidad + 1

                if isinstance(valor, dict):
                    claves = list(valor.keys())

                    if not all(
                        isinstance(clave, str)
                        for clave in claves
                    ):
                        raise ValueError(
                            "Las claves de los diccionarios deben ser texto."
                        )

                    resultado = {}
                    claves_normalizadas = {}

                    for clave in claves:
                        clave_normalizada = unicodedata.normalize(
                            "NFC",
                            clave
                        )

                        if clave_normalizada in claves_normalizadas:
                            raise ValueError(
                                "Hay claves duplicadas después de normalizar Unicode."
                            )

                        claves_normalizadas[clave_normalizada] = clave

                    for clave_normalizada in sorted(claves_normalizadas):
                        clave_original = claves_normalizadas[
                            clave_normalizada
                        ]

                        resultado[clave_normalizada] = (
                            self._normalizar_objeto_determinista(
                                valor[clave_original],
                                _activos,
                                siguiente_profundidad
                            )
                        )

                    return resultado

                if isinstance(valor, (set, frozenset)):
                    elementos = [
                        self._normalizar_objeto_determinista(
                            item,
                            _activos,
                            siguiente_profundidad
                        )
                        for item in valor
                    ]

                    representaciones = [
                        json.dumps(
                            item,
                            ensure_ascii=False,
                            sort_keys=True,
                            separators=(",", ":"),
                            allow_nan=False
                        )
                        for item in elementos
                    ]

                    if len(representaciones) != len(set(representaciones)):
                        raise ValueError(
                            "Dos elementos distintos del conjunto "
                            "producen la misma representación normalizada."
                        )

                    elementos_ordenados = sorted(
                        zip(representaciones, elementos),
                        key=lambda elemento: elemento[0]
                    )

                    return [
                        elemento
                        for _, elemento in elementos_ordenados
                    ]

                return [
                    self._normalizar_objeto_determinista(
                        item,
                        _activos,
                        siguiente_profundidad
                    )
                    for item in valor
                ]

            finally:
                _activos.remove(identidad)

        raise ValueError(
            "Tipo no admitido para serialización determinista: "
            + type(valor).__name__
        )

    def _serializar(self, valor):
        normalizado = self._normalizar_objeto_determinista(
            valor
        )

        return json.dumps(
            normalizado,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False
        )

    def _firma(self, valor):
        contenido = self._serializar(valor)

        return hashlib.sha256(
            contenido.encode("utf-8")
        ).hexdigest()

    def _fecha(self, valor):
        if isinstance(valor, datetime):
            fecha = valor

        elif isinstance(valor, date):
            fecha = datetime(
                valor.year,
                valor.month,
                valor.day
            )

        elif isinstance(valor, str):
            texto = valor.strip()

            if not texto:
                return None

            try:
                fecha = datetime.fromisoformat(
                    texto[:-1] + "+00:00" if texto.endswith("Z") else texto
                )

            except (
                TypeError,
                ValueError,
                OverflowError
            ):
                return None

        else:
            return None

        if fecha.tzinfo is None:
            fecha = fecha.replace(
                tzinfo=self.ZONA_HORARIA
            )

        try:
            return fecha.astimezone(timezone.utc)

        except (
            OverflowError,
            ValueError,
            TypeError
        ):
            return None

    def _valor_disponible(self, valor):
        if valor is None or isinstance(valor, bool):
            return False

        if isinstance(valor, (dict, list, tuple, set)):
            return False

        if isinstance(valor, str):
            return bool(valor.strip())

        if isinstance(valor, (int, float, Decimal)):
            return self._numero(valor) is not None

        return False

    def _normalizar_nombre_variable(self, nombre):
        if not isinstance(nombre, str):
            return None

        nombre = unicodedata.normalize(
            "NFC",
            nombre.strip()
        ).casefold()
        if nombre.startswith("datos."):
            nombre = nombre[6:]

        return nombre or None

    def _normalizar_mapa_variables(
        self,
        valores,
        colisiones=None,
        errores_copia=None
    ):
        if not isinstance(valores, dict):
            return {}

        resultado = {}
        claves_originales = {}

        for clave, valor in valores.items():
            if not isinstance(clave, str):
                if errores_copia is not None:
                    errores_copia.append({
                        "campo": repr(clave),
                        "problema": (
                            "La clave de la variable debe ser texto."
                        ),
                        "estado": "clave_no_textual",
                        "valor_original_disponible": True
                    })

                continue
                
            nombre = self._normalizar_nombre_variable(
                clave
            )

            if nombre is None:
                continue         

            if nombre in resultado:
                if colisiones is not None:
                    colisiones.append({
                        "nombre_normalizado": nombre,
                        "claves_originales": [
                            claves_originales[nombre],
                            clave
                        ],
                        "problema": (
                            "Dos claves producen la misma variable "
                            "después de normalizar Unicode y mayúsculas."
                        )
                    })

                continue

            copia, correcta = self._copiar_seguro(
                valor,
                None
            )

            if not correcta:
                if errores_copia is not None:
                    errores_copia.append({
                        "campo": nombre,
                        "problema": (
                            "No se pudo copiar de forma segura el valor."
                        ),
                        "estado": "descartada_por_error_de_copia",
                        "valor_original_disponible": False
                    })

                continue

            resultado[nombre] = copia
            claves_originales[nombre] = clave

        return resultado

    def _normalizar_direccion(self, direccion):
        if not isinstance(direccion, str):
            return "desconocida"

        direccion = unicodedata.normalize(
            "NFC",
            direccion.strip().lower()
        )

        direccion = self.ALIAS_DIRECCIONES.get(
            direccion,
            direccion
        )

        if direccion not in self.DIRECCIONES:
            return "desconocida"

        return direccion

    def _normalizar_tipo_relacion(self, tipo):
        if not isinstance(tipo, str):
            return "desconocida"

        tipo = unicodedata.normalize(
            "NFC",
            tipo.strip().lower()
        )

        if tipo not in self.TIPOS_RELACION:
            return "desconocida"

        return tipo

    # ---------------------------------------------------------
    # IDENTIDAD DE ENTIDADES
    # ---------------------------------------------------------

    def _identidad_entidad(self, evidencia):
        entidad_id = evidencia.get("entidad_id")

        if entidad_id is None:
            entidad_id = evidencia.get("producto_id")

        if entidad_id is None:
            entidad_id = evidencia.get("id_entidad")

        if entidad_id is None:
            entidad = evidencia.get("entidad", {})
            
            if isinstance(entidad, dict):
                entidad_id = entidad.get("id")

        if entidad_id is None:
            relacion = evidencia.get("relacion") or {}
            if isinstance(relacion, dict):
                entidad_id = relacion.get("entidad_id")

        return self._normalizar_identificador(
            entidad_id
        )

    # ---------------------------------------------------------
    # PERIODOS
    # ---------------------------------------------------------

    def _periodo_evidencia(self, evidencia):
        periodo = evidencia.get("periodo")

        if not isinstance(periodo, str):
            fecha = self._fecha(evidencia.get("fecha"))
            if fecha is not None:
                return fecha.strftime("%Y-%m")
            return None
 
        if not isinstance(periodo, str) or not periodo.strip():
            periodo = None

        periodo = unicodedata.normalize(
            "NFC",
            periodo.strip().casefold()
        )

        if not periodo:
            return None

        if re.fullmatch(r"\d{4}", periodo):
            anio = int(periodo)

            if anio < 1 or anio > 9999:
                return None

            return periodo

        coincidencia = re.fullmatch(
            r"(\d{4})-(0[1-9]|1[0-2])",
            periodo
        )

        if coincidencia:
            anio = int(coincidencia.group(1))

            if not 1 <= anio <= 9999:
                return None

            return periodo

        coincidencia = re.fullmatch(
            r"(\d{4})-q([1-4])",
            periodo
        )

        if coincidencia:
            anio = int(coincidencia.group(1))

            if not 1 <= anio <= 9999:
                return None

            return periodo

        coincidencia = re.fullmatch(
            r"(\d{4})-w(\d{2})",
            periodo
        )

        if coincidencia:
            anio = int(coincidencia.group(1))
            semana = int(coincidencia.group(2))

            try:
                date.fromisocalendar(
                    anio,
                    semana,
                    1
                )

            except ValueError:
                return None

            return periodo

        fecha = evidencia.get("fecha")
        
        if isinstance(fecha, (datetime, date)):
            
            return fecha.strftime("%Y-%m")

        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", periodo):
            try:
                date.fromisoformat(periodo)

            except ValueError:
                return None

            return periodo

        return None

    # ---------------------------------------------------------
    # UNIDADES
    # ---------------------------------------------------------

    def _normalizar_unidad(self, unidad):
        if not isinstance(unidad, str):
            return None

        unidad = unicodedata.normalize(
            "NFC",
            unidad.strip().casefold()
        )

        if not unidad:
            return None

        return self.ALIAS_UNIDADES.get(
            unidad,
            unidad
        )

    def _unidad_evidencia(
        self,
        evidencia,
        variable,
        devolver_estado=False
    ):
        estado = self._estado_unidad_evidencia(
            evidencia,
            variable
        )

        if devolver_estado:
            return estado

        if estado["estado"] == "disponible":
            return estado["unidad"]

        return None

    def _estado_unidad_evidencia(self, evidencia, variable):
        variable = self._normalizar_nombre_variable(
            variable
        )

        if variable is None:
            return {
                "estado": "invalida",
                "unidad": None,
                "motivo": "El nombre de la variable no es válido."
            }

        unidades = evidencia.get("unidades", {})

        if not isinstance(unidades, dict):
            return {
                "estado": "invalida",
                "unidad": None,
                "motivo": "El mapa de unidades no es válido."
            }

        colisiones = []
        errores_copia = []

        unidades_normalizadas = self._normalizar_mapa_variables(
            unidades,
            colisiones,
            errores_copia
        )

        colisiones_variable = [
            colision
            for colision in colisiones
            if colision.get("nombre_normalizado") == variable
        ]

        if colisiones_variable:
            return {
                "estado": "ambigua",
                "unidad": None,
                "motivo": (
                    "Existen varias unidades para la variable "
                    "después de normalizar sus nombres."
                ),
                "colisiones": colisiones_variable
            }

        error_copia = next(
            (
                error
                for error in errores_copia
                if error.get("campo") == variable
            ),
            None
        )

        if error_copia is not None:
            return {
                "estado": "descartada_por_error_de_copia",
                "unidad": None,
                "motivo": (
                    "La unidad existía, pero no pudo copiarse "
                    "de forma segura."
                ),
                "error": error_copia
            }

        if variable not in unidades_normalizadas:
            return {
                "estado": "ausente",
                "unidad": None,
                "motivo": (
                    "No se proporcionó una unidad para la variable."
                )
            }

        unidad_original = unidades_normalizadas[variable]

        if unidad_original is None:
            return {
                "estado": "invalida",
                "unidad": None,
                "motivo": "La unidad proporcionada no es válida."
            }

        unidad = self._normalizar_unidad(unidad_original)

        if unidad is None or self._informacion_unidad(unidad) is None:
            return {
                "estado": "invalida",
                "unidad": None,
                "motivo": "La unidad proporcionada no es válida."
            }

        return {
            "estado": "disponible",
            "unidad": unidad,
            "motivo": None
        }

    def _informacion_unidad(self, unidad):
        if unidad is None:
            return None

        unidad = self._normalizar_unidad(unidad)

        if unidad is None:
            return None

        for dimension, unidades in self.UNIDADES.items():
            if unidad in unidades:
                return {
                    "unidad": unidad,
                    "dimension": dimension,
                    "factor_base": unidades[unidad]
                }

        return None

    def _comparar_unidades(self, unidad_a, unidad_b):
        unidad_a = self._normalizar_unidad(unidad_a)
        unidad_b = self._normalizar_unidad(unidad_b)

        if unidad_a is None or unidad_b is None:
            return {
                "estado": "desconocida",
                "factor_conversion": None,
                "factor_conversion_decimal": None,
                "coincidencia_textual": False,
                "compatibilidad_verificada": False,
                "motivo": (
                    "Falta información de una o ambas unidades."
                )
            }

        info_a = self._informacion_unidad(unidad_a)
        info_b = self._informacion_unidad(unidad_b)

        if unidad_a == unidad_b:
            if info_a is None or info_b is None:
                return {
                    "estado": "desconocida",
                    "factor_conversion": None,
                    "factor_conversion_decimal": None,
                    "coincidencia_textual": True,
                    "compatibilidad_verificada": False,
                    "motivo": (
                        "Las unidades coinciden textualmente, "
                        "pero no existe una definición dimensional "
                        "que permita verificar su compatibilidad."
                    )
                }

            return {
                "estado": "identica",
                "factor_conversion": Decimal("1"),
                "factor_conversion_decimal": "1",
                "coincidencia_textual": True,
                "compatibilidad_verificada": True,
                "motivo": "Las unidades son iguales y conocidas."
            }

        if info_a is None or info_b is None:
            return {
                "estado": "desconocida",
                "factor_conversion": None,
                "factor_conversion_decimal": None,
                "coincidencia_textual": False,
                "compatibilidad_verificada": False,
                "motivo": (
                    "No existe una definición de conversión "
                    "para una o ambas unidades."
                )
            }

        if info_a["dimension"] != info_b["dimension"]:
            return {
                "estado": "incompatible",
                "factor_conversion": None,
                "factor_conversion_decimal": None,
                "coincidencia_textual": False,
                "compatibilidad_verificada": True,
                "motivo": (
                    "Las unidades pertenecen a dimensiones diferentes."
                )
            }

        try:
            factor_a = info_a["factor_base"]
            factor_b = info_b["factor_base"]

            digitos_a = len(factor_a.as_tuple().digits)
            digitos_b = len(factor_b.as_tuple().digits)

            diferencia_exponentes = abs(
                factor_a.as_tuple().exponent
                - factor_b.as_tuple().exponent
            )

            precision_necesaria = (
                digitos_a
                + digitos_b
                + diferencia_exponentes
                + 30
            )

            precision_solicitada = max(
                50,
                precision_necesaria
            )

            if precision_solicitada > self.PRECISION_MAXIMA_CONVERSION:
                return {
                    "estado": "desconocida",
                    "factor_conversion": None,
                    "factor_conversion_decimal": None,
                    "coincidencia_textual": False,
                    "compatibilidad_verificada": False,
                    "motivo": (
                        "La precisión necesaria supera el máximo "
                        "permitido para calcular la conversión."
                    )
                }

            with localcontext() as contexto:
                contexto.prec = precision_solicitada

                factor = factor_a / factor_b

                if not factor.is_finite():
                    raise InvalidOperation(
                        "El factor calculado no es finito."
                    )

        except (
            InvalidOperation,
            ZeroDivisionError,
            OverflowError,
            ValueError
        ):
            return {
                "estado": "desconocida",
                "factor_conversion": None,
                "factor_conversion_decimal": None,
                "coincidencia_textual": False,
                "compatibilidad_verificada": False,
                "motivo": (
                    "No se pudo calcular el factor de conversión "
                    "con la precisión disponible."
                )
            }

        return {
            "estado": "convertible",
            "factor_conversion": factor,
            "factor_conversion_decimal": str(factor),
            "coincidencia_textual": False,
            "compatibilidad_verificada": True,
            "motivo": (
                "Las unidades pertenecen a la misma dimensión "
                "y existe un factor de conversión conocido."
            )
        }


    # =====================================================
    # 2. NORMALIZACIÓN DE EVIDENCIAS
    # =====================================================

    def _normalizar_evidencia(self, evidencia):

        if not isinstance(evidencia, dict):
            return None

        try:
            resultado, correcta = self._copiar_seguro(
                evidencia,
                {}
            )
        except Exception:
            return None

        if not correcta or not isinstance(resultado, dict):
            return None

        identificador = resultado.get("id")

        identificador_normalizado = (
            self._normalizar_identificador(identificador)
            if identificador is not None
            else None
        )

        if identificador_normalizado is not None:
            resultado["id"] = identificador_normalizado
        else:
            try:
                resultado["id"] = self._firma(resultado)
            except (TypeError, ValueError, OverflowError):
                return None

        direccion = self._normalizar_direccion(
            resultado.get("direccion", "desconocida")
        )

        resultado["direccion"] = direccion

        tipo_relacion = self._normalizar_tipo_relacion(
            resultado.get("tipo_relacion", "desconocida")
        )

        resultado["tipo_relacion"] = tipo_relacion

        if not isinstance(resultado.get("datos"), dict):
            resultado["datos"] = {}

        if not isinstance(resultado.get("calidad"), dict):
            resultado["calidad"] = {}

        if not isinstance(resultado.get("contexto"), dict) or not resultado["contexto"]:
            resultado["contexto"] = {
                "usuario_id": resultado.get("usuario_id"),
                "entidad_tipo": resultado.get("entidad_tipo"),
                "entidad_id": resultado.get("entidad_id")
            }

        if not isinstance(resultado.get("unidades"), dict):
            resultado["unidades"] = {}

        datos = resultado["datos"]
        variables = resultado.get("variables", [])

        if not isinstance(variables, list):
            variables = []

        identificadas = set()

        for variable in variables:
            nombre = self._normalizar_nombre_variable(
                variable
            )

            if nombre is not None:
                identificadas.add(nombre)

        if "cantidad" in datos:
            identificadas.add("inventario")

        for variable in datos:
            nombre = self._normalizar_nombre_variable(
                variable
            )

            if nombre is not None:
                identificadas.add(nombre)

        resultado["variables_identificadas"] = sorted(
            identificadas
        )

        variables_con_valor = set()

        for variable, valor in datos.items():

            nombre = self._normalizar_nombre_variable(
                variable
            )

            if (
                nombre is not None
                and self._valor_disponible(valor)
            ):
                variables_con_valor.add(nombre)

        if "cantidad" in datos and self._valor_disponible(datos["cantidad"]):
            variables_con_valor.add("inventario")
 
        resultado["variables_con_valor"] = sorted(
            variables_con_valor
        )

        fecha_original = (
            resultado.get("fecha")
            or resultado.get("fecha_evento")
            or resultado.get("fecha_registro")
        )

        fecha = self._fecha(fecha_original)
        resultado["fecha"] = fecha_original

        resultado["calidad"]["fecha_valida"] = (
            fecha is not None
        )

        resultado["calidad"]["fuente_identificada"] = (
            self._identidad_fuente(resultado) is not None
        )

        resultado["observaciones_evaluacion"] = []

        return resultado

    # =====================================================
    # 3. IDENTIDAD Y DEPENDENCIA DE FUENTES
    # =====================================================

    def _identidad_fuente(self, evidencia):

        if not isinstance(evidencia, dict):
            return None

        fuente_id = evidencia.get("fuente_id")

        if fuente_id is not None:
            identidad = self._normalizar_identificador(
                fuente_id
            )

            if identidad is not None:
                return identidad

        fuente = evidencia.get("fuente")

        if fuente is not None:
            identidad = self._normalizar_identificador(
                fuente
            )

            if identidad is not None:
                return identidad

        return None

    def _grupo_dependencia(self, evidencia):

        if not isinstance(evidencia, dict):
            return None

        grupo = evidencia.get("grupo_dependencia")

        if grupo is not None:
            identidad = self._normalizar_identificador(
                grupo
            )

            if identidad is not None:
                return identidad

        return self._identidad_fuente(evidencia)

    def _analizar_fuentes(self, evidencias):

        fuentes = defaultdict(list)
        grupos = defaultdict(list)
        sin_identidad = []

        for evidencia in evidencias:

            identidad = self._identidad_fuente(
                evidencia
            )

            grupo = self._grupo_dependencia(
                evidencia
            )

            if identidad is None:
                sin_identidad.append(
                    evidencia["id"]
                )
            else:
                fuentes[identidad].append(
                    evidencia["id"]
                )

            if grupo is not None:
                grupos[grupo].append(
                    evidencia["id"]
                )

        return {
            "fuentes_identificadas": dict(fuentes),
            "grupos_dependencia": dict(grupos),
            "total_fuentes_identificadas": len(fuentes),
            "total_grupos_independientes": len(grupos),
            "evidencias_sin_fuente": sin_identidad,
            "independencia_suficiente": (
                len(grupos) >= self.minimo_fuentes_independientes
            ),
            "independencia_estimada": (
                len(grupos) >= self.minimo_fuentes_independientes
            ),
            "advertencia": (
                "La independencia se estima mediante los metadatos "
                "de procedencia. No puede demostrarse únicamente "
                "a partir de identificadores."
            )
        }

    # =====================================================
    # 4. CALIDAD Y FIABILIDAD
    # =====================================================

    def _evaluar_calidad(self, evidencia, hipotesis=None):

        calidad_original = evidencia.get(
            "calidad", {}
        )

        if not isinstance(calidad_original, dict):
            calidad_original = {}

        dimensiones = {}
        observaciones = []
        valores = []
        faltantes = []
        invalidos = []

        dimensiones_originales = calidad_original.get(
            "dimensiones", {}
        )

        if not isinstance(dimensiones_originales, dict):
            dimensiones_originales = {}

        calculadas = {}

        calculadas["integridad"] = (
            self._evaluar_integridad(evidencia)
        )

        datos = evidencia.get("datos", {})

        if isinstance(datos, dict) and datos:
            validos = [
                valor for valor in datos.values()
                if self._valor_disponible(valor)
            ]

            calculadas["precision"] = (
                len(validos) / len(datos)
            )

        fuente = self._identidad_fuente(evidencia)

        calculadas["trazabilidad"] = (
            1.0 if fuente is not None else None
        )

        if isinstance(hipotesis, dict):
            relacion = hipotesis.get("relacion", {})
            variables_h = relacion.get("variables", [])
            variables_e = evidencia.get(
                "variables_identificadas", []
            )

            normalizar = self._normalizar_nombre_variable

            vars_h = {
                normalizar(str(v).rsplit(".", 1)[-1])
                for v in variables_h
            } if isinstance(variables_h, list) else set()

            vars_e = {
                normalizar(v) for v in variables_e
            } if isinstance(variables_e, list) else set()

            vars_h.discard(None)
            vars_e.discard(None)

            calculadas["relevancia"] = (
                len(vars_h & vars_e) / len(vars_h)
                if vars_h else None
            )

        for dimension in self.DIMENSIONES_CALIDAD:

            original = calculadas.get(dimension)

            if original is None:
                original = dimensiones_originales.get(
                    dimension
                )

            if original is None:
                dimensiones[dimension] = None
                faltantes.append(dimension)
                continue

            valor = self._numero(original)

            if valor is None or not 0 <= valor <= 1:
                dimensiones[dimension] = None
                invalidos.append(dimension)
                continue

            dimensiones[dimension] = valor
            valores.append(valor)
        

        cobertura = (
            len(valores) / len(self.DIMENSIONES_CALIDAD)
            if self.DIMENSIONES_CALIDAD
            else 0
        )

        if valores:

            promedio = sum(valores) / len(valores)

            puntuacion_ajustada = promedio * cobertura

            if (
                promedio >= 0.80
                and cobertura >= 0.80
            ):
                nivel = "alta"

            elif (
                promedio >= 0.60
                and cobertura >= 0.60
            ):
                nivel = "media"

            elif puntuacion_ajustada >= 0.40:
                nivel = "baja"

            else:
                nivel = "muy_baja"

        else:
            promedio = None
            nivel = "desconocida"

        fecha = self._fecha(
            evidencia.get("fecha")
            or evidencia.get("fecha_evento")
            or evidencia.get("fecha_registro")
        )

        fecha_valida = fecha is not None
        antiguedad = None

        if not fecha_valida:

            observaciones.append(
                "No existe una fecha válida o verificable."
            )

        else:

            ahora = datetime.now(
                self.ZONA_HORARIA
            )

            fecha_local = fecha.astimezone(
                self.ZONA_HORARIA
            )

            if fecha_local > ahora:

                fecha_valida = False

                observaciones.append(
                    "La fecha de la evidencia está en el futuro."
                )

            else:

                antiguedad = (
                    ahora - fecha_local
                ).total_seconds() / 86400

                if antiguedad > self.antiguedad_referencia_dias:

                    observaciones.append(
                        "La evidencia supera la antigüedad de referencia."
                    )

        fuente = self._identidad_fuente(
            evidencia
        )

        if fuente is None:

            observaciones.append(
                "No se identificó la procedencia de la evidencia."
            )

        return {
            "nivel": nivel,
            "fecha_valida": fecha_valida,
            "fuente_identificada": fuente is not None,
            "puntuacion_media": (
                round(float(promedio), 4)
                if promedio is not None
                else None
            ),
            "dimensiones": dimensiones,
            "dimensiones_evaluadas": len(valores),
            "dimensiones_faltantes": faltantes,
            "dimensiones_invalidas": invalidos,
            "cobertura": round(
                cobertura,
                4
            ),
            "antiguedad_dias": (
                round(antiguedad, 2)
                if antiguedad is not None
                else None
            ),
            "observaciones": observaciones
        }

    def _evaluar_integridad(self, evidencia):

        if not isinstance(evidencia, dict):
            return None

        datos = evidencia.get("datos", {})

        if not isinstance(datos, dict) or not datos:
            return None

        identificadas = evidencia.get(
            "variables_identificadas", []
        )

        con_valor = evidencia.get(
            "variables_con_valor", []
        )

        if not isinstance(identificadas, list):
            return None

        if not isinstance(con_valor, list):
            return None

        if not identificadas:
            return None

        if not con_valor:
            return 0.0

        identificadas = {
            self._normalizar_nombre_variable(v)
            for v in identificadas
        }

        identificadas.discard(None)

        con_valor = {
            self._normalizar_nombre_variable(v)
            for v in con_valor
        }

        con_valor.discard(None)

        datos_validos = {
            self._normalizar_nombre_variable(k)
            for k, v in datos.items()
            if self._valor_disponible(v)
        }

        datos_validos.discard(None)

        if not identificadas:
            return None

        cobertura = len(
            identificadas & con_valor & datos_validos
        ) / len(identificadas)

        return round(cobertura, 4)

    # =====================================================
    # 5. DUPLICADOS
    # =====================================================

    def _firma_evidencia(self, evidencia):

        contenido = {
            "fuente_id": evidencia.get("fuente_id"),
            "fuente": evidencia.get("fuente"),
            "tipo": evidencia.get("tipo"),
            "descripcion": evidencia.get("descripcion"),
            "datos": evidencia.get("datos"),
            "direccion": evidencia.get("direccion"),
            "fecha": evidencia.get("fecha"),
            "contexto": evidencia.get("contexto"),
            "unidad": evidencia.get("unidad"),
            "unidades": evidencia.get("unidades"),
            "entidad_id": evidencia.get("entidad_id"),
            "entidad_tipo": evidencia.get("entidad_tipo")
        }

        return self._firma(contenido)

    def _detectar_duplicados(self, evidencias):

        vistos = {}
        validas = []
        duplicados = []

        for evidencia in evidencias:

            try:
                firma = self._firma_evidencia(
                    evidencia
                )
            except (TypeError, ValueError, OverflowError):

                evidencia.setdefault(
                    "observaciones_evaluacion", []
                ).append(
                    "No fue posible calcular la firma de duplicidad."
                )

                validas.append(evidencia)
                continue

            if firma in vistos:

                duplicados.append({
                    "evidencia_id": evidencia["id"],
                    "duplicado_de": vistos[firma]
                })

                continue

            vistos[firma] = evidencia["id"]
            validas.append(evidencia)

        return validas, duplicados

    # =====================================================
    # 6. ANÁLISIS TEMPORAL
    # =====================================================

    def _analizar_temporalidad(self, evidencias):

        registros = []
        fechas_invalidas = []
        evidencias_antiguas = []

        ahora = datetime.now(
            self.ZONA_HORARIA
        )

        for evidencia in evidencias:

            fecha = self._fecha(
                evidencia.get("fecha")
            )

            if fecha is None:

                fechas_invalidas.append(
                    evidencia["id"]
                )

                continue

            fecha_local = fecha.astimezone(
                self.ZONA_HORARIA
            )

            if fecha_local > ahora:

                fechas_invalidas.append(
                    evidencia["id"]
                )

                continue

            calidad = evidencia.get("calidad", {})

            if calidad.get("antiguedad_dias") is not None:
                if calidad["antiguedad_dias"] > self.antiguedad_referencia_dias:
                    evidencias_antiguas.append({
                        "id": evidencia["id"],
                        "antiguedad_dias": calidad["antiguedad_dias"],
                        "advertencia": "La evidencia supera la antigüedad de referencia."
                    })

            registros.append({
                "id": evidencia["id"],
                "fecha": fecha,
                "direccion": evidencia["direccion"]
            })

        registros.sort(
            key=lambda registro: registro["fecha"]
        )

        return {
            "orden_cronologico": [
                {
                    "id": registro["id"],
                    "fecha": registro["fecha"].isoformat(),
                    "direccion": registro["direccion"]
                }
                for registro in registros
            ],
            "fechas_invalidas": fechas_invalidas,
            "total_fechas_validas": len(registros),
            "evidencias_antiguas": evidencias_antiguas,
            "fecha_analisis": ahora.isoformat(),
            "limitacion": (
                "La secuencia temporal no demuestra causalidad."
            )
        }

    # =====================================================
    # 7. COMPATIBILIDAD DE CONTEXTO
    # =====================================================

    def _mismo_contexto(self, primero, segundo):

        contexto_1 = primero.get(
            "contexto", {}
        )

        contexto_2 = segundo.get(
            "contexto", {}
        )

        if not isinstance(contexto_1, dict):
            contexto_1 = {}

        if not isinstance(contexto_2, dict):
            contexto_2 = {}

        if not contexto_1 or not contexto_2:
            return False

        claves_compartidas = (
            set(contexto_1).intersection(contexto_2)
        )

        if not claves_compartidas:
            return False

        for clave in claves_compartidas:

            try:
                iguales = (
                    self._serializar(contexto_1[clave])
                    == self._serializar(contexto_2[clave])
                )
            except (TypeError, ValueError, OverflowError):
                return False

            if not iguales:
                return False

        return True

    def _comparar_compatibilidad(
        self,
        primero,
        segundo,
        variable=None
    ):

        problemas = []

        entidad_1 = self._identidad_entidad(
            primero
        )

        entidad_2 = self._identidad_entidad(
            segundo
        )

        tipo_1 = primero.get("entidad_tipo")
        tipo_2 = segundo.get("entidad_tipo")

        mismo_tipo = (
            self._normalizar_texto(tipo_1)
            == self._normalizar_texto(tipo_2)
            if self._es_texto(tipo_1)
            and self._es_texto(tipo_2)
            else None
        )

        if entidad_1 is None or entidad_2 is None:

            problemas.append(
                "No se puede verificar la identidad de ambas entidades."
            )

        elif entidad_1 != entidad_2:

            problemas.append(
                "Las evidencias corresponden a entidades diferentes."
            )

        if mismo_tipo is None:

            problemas.append(
                "No se puede verificar el tipo de ambas entidades."
            )

        elif mismo_tipo is False:

            problemas.append(
                "Las evidencias corresponden a tipos de entidad diferentes."
            )

        unidad_1 = self._unidad_evidencia(
            primero,
            variable
        )

        unidad_2 = self._unidad_evidencia(
            segundo,
            variable
        )

        comparacion_unidades = None
        estado_unidades = "desconocida"

        if unidad_1 is not None and unidad_2 is not None:

            comparacion_unidades = self._comparar_unidades(
                unidad_1,
                unidad_2
            )

            estado_unidades = comparacion_unidades.get(
                "estado",
                "desconocida"
            )

            if estado_unidades == "incompatible":

                problemas.append(
                    "Las unidades de medición son incompatibles."
                )

            elif estado_unidades == "desconocida":

                problemas.append(
                    "No se pudo determinar la compatibilidad de las unidades."
                )

        elif unidad_1 is None and unidad_2 is not None:

            problemas.append(
                "La primera evidencia no tiene una unidad verificable."
            )

        elif unidad_2 is None and unidad_1 is not None:

            problemas.append(
                "La segunda evidencia no tiene una unidad verificable."
            )

        else:

            datos_1 = primero.get("datos", {})
            datos_2 = segundo.get("datos", {})

            if (
                isinstance(datos_1, dict)
                and isinstance(datos_2, dict)
                and variable in datos_1
                and variable in datos_2
                and self._numero(datos_1[variable]) is not None
                and self._numero(datos_2[variable]) is not None
            ):

                problemas.append(
                    "No se pueden comparar valores cuantitativos "
                    "sin unidades verificables."
                )

        if not self._mismo_contexto(
            primero,
            segundo
        ):

            problemas.append(
                "No se puede verificar que los contextos sean comparables."
            )

        periodo_1 = self._periodo_evidencia(
            primero
        )

        periodo_2 = self._periodo_evidencia(
            segundo
        )

        mismo_periodo = (
            periodo_1 == periodo_2
            if periodo_1 is not None
            and periodo_2 is not None
            else False
        )

        if periodo_1 is None or periodo_2 is None:

            problemas.append(
                "No se puede verificar la comparabilidad temporal."
            )

        elif not mismo_periodo:

            problemas.append(
                "Las evidencias pertenecen a periodos diferentes."
            )

        return {
            "compatible": not problemas,
            "problemas": problemas,
            "misma_entidad": (
                entidad_1 == entidad_2
                if entidad_1 is not None
                and entidad_2 is not None
                else None
            ),
            "mismo_tipo_entidad": mismo_tipo,
            "misma_unidad": (
                estado_unidades == "identica"
                if unidad_1 is not None
                and unidad_2 is not None
                else None
            ),
            "estado_unidades": estado_unidades,
            "comparacion_unidades": comparacion_unidades,
            "mismo_periodo": mismo_periodo,
            "periodo_1": periodo_1,
            "periodo_2": periodo_2
        }


    # =====================================================
    # 8. CLASIFICACIÓN DE EVIDENCIAS
    # =====================================================

    def _clasificar_evidencias(self, evidencias):

        completas = []
        parciales = []
        insuficientes = []

        for evidencia in evidencias:

            calidad = evidencia.get(
                "calidad", {}
            )

            variables = evidencia.get(
                "variables_identificadas", []
            )

            valores = evidencia.get(
                "variables_con_valor", []
            )

            tiene_fecha = calidad.get(
                "fecha_valida", False
            )

            tiene_fuente = calidad.get(
                "fuente_identificada", False
            )

            if (
                len(variables) >= 2
                and len(valores) >= 2
                and tiene_fecha
                and tiene_fuente
                and calidad.get("nivel") in {"alta", "media", "baja"}
            ):

                completas.append(evidencia)

            elif (
                len(variables) >= 1
                and len(valores) >= 1
                and tiene_fecha
                and tiene_fuente
                and calidad.get("nivel") in {"alta", "media", "baja"}
            ):

                parciales.append(evidencia)

            else:

                insuficientes.append(evidencia)

        return {
            "completas": completas,
            "parciales": parciales,
            "insuficientes": insuficientes,
            "advertencia": (
                "Una evidencia completa contiene información suficiente "
                "para analizarse, pero no demuestra causalidad."
            )
        }

    # =====================================================
    # 9. RELACIÓN ENTRE EVIDENCIAS E HIPÓTESIS
    # =====================================================

    def _variables_hipotesis(self, hipotesis):

        if not isinstance(hipotesis, dict):
            return set()

        variables = hipotesis.get(
            "variables", []
        )

        if not isinstance(variables, list):
            variables = []

        resultado = set()

        for variable in variables:

            nombre = self._normalizar_nombre_variable(
                str(variable).rsplit(".", 1)[-1]
            )

            if nombre is not None:
                resultado.add(nombre)

        return resultado

    def _analizar_relaciones(self, hipotesis, evidencias):

        esperadas = self._variables_hipotesis(
            hipotesis
        )

        relacionadas = []
        parciales = []
        sin_relacion = []

        for evidencia in evidencias:

            identidad_hipotesis = self._identidad_entidad(hipotesis)
            identidad_evidencia = self._identidad_entidad(evidencia)

            if (
                identidad_hipotesis is not None
                and identidad_evidencia is not None
                and identidad_hipotesis != identidad_evidencia
            ):
                sin_relacion.append({
                    "evidencia_id": evidencia.get("id"),
                    "motivo": "La evidencia pertenece a otra entidad."
                })
                continue

            identificadas = set(
                evidencia.get(
                    "variables_identificadas", []
                )
            )

            valores = set(
                evidencia.get(
                    "variables_con_valor", []
                )
            )

            if evidencia.get("entidad", {}).get("id") is not None:
                identificadas.update(
                    variable
                    for variable in esperadas
                    if variable.rsplit(".", 1)[-1] in identificadas
            )

            if evidencia.get("entidad", {}).get("id") is not None:
                valores.update(
                    variable
                    for variable in esperadas
                    if variable.rsplit(".", 1)[-1] in valores
                )
        
            coincidentes = identificadas.intersection(
                esperadas
            )

            con_valor = valores.intersection(
                esperadas
            )

            if not coincidentes:

                sin_relacion.append({
                    "evidencia_id": evidencia["id"],
                    "motivo": (
                        "No contiene variables de la hipótesis."
                    )
                })

                continue

            registro = {
                "evidencia_id": evidencia["id"],
                "variables_relacionadas": sorted(
                    coincidentes
                ),
                "variables_con_valor": sorted(
                    con_valor
                ),
                "direccion": evidencia.get(
                    "direccion", "desconocida"
                ),
                "tipo_relacion": evidencia.get(
                    "tipo_relacion", "desconocida"
                )
            }

            if (
                esperadas
                and esperadas.issubset(con_valor)
            ):
                relacionadas.append(registro)

            else:
                parciales.append(registro)               

        return {
            "relacionadas": relacionadas,
            "parciales": parciales,
            "sin_relacion": sin_relacion,
            "advertencia": (
                "La coincidencia de variables no demuestra una "
                "relación causal ni confirma una hipótesis."
            )
        }

    # =====================================================
    # 10. CONTRADICCIONES
    # =====================================================

    def _detectar_contradicciones(self, evidencias):

        contradicciones = []
        diferencias_temporales = []
        comparaciones_no_validas = []
        diferencias_valores = []

        for i, primero in enumerate(evidencias):

            for segundo in evidencias[i + 1:]:

                direccion_1 = primero.get(
                    "direccion"
                )

                direccion_2 = segundo.get(
                    "direccion"
                )

                opuestas = (
                    direccion_1 == "favorable"
                    and direccion_2 == "contraria"
                ) or (
                    direccion_1 == "contraria"
                    and direccion_2 == "favorable"
                )

                if not opuestas:
                    continue

                datos_1 = primero.get(
                    "datos", {}
                )

                datos_2 = segundo.get(
                    "datos", {}
                )

                if (
                    not isinstance(datos_1, dict)
                    or not isinstance(datos_2, dict)
                ):
                    continue

                mapa_1 = {}
                mapa_2 = {}
                colisiones = []

                for clave, valor in datos_1.items():

                    nombre = self._normalizar_nombre_variable(
                        clave
                    )

                    if nombre is None:
                        continue

                    if nombre in mapa_1:
                        colisiones.append(nombre)
                    else:
                        mapa_1[nombre] = (clave, valor)

                for clave, valor in datos_2.items():

                    nombre = self._normalizar_nombre_variable(
                        clave
                    )

                    if nombre is None:
                        continue

                    if nombre in mapa_2:
                        colisiones.append(nombre)
                    else:
                        mapa_2[nombre] = (clave, valor)

                if colisiones:

                    comparaciones_no_validas.append({
                        "evidencia_1": primero["id"],
                        "evidencia_2": segundo["id"],
                        "variables": sorted(set(colisiones)),
                        "problemas": [
                            "Existen claves que se vuelven ambiguas "
                            "al normalizar sus nombres."
                        ]
                    })

                    continue

                variables_comunes = (
                    set(mapa_1).intersection(mapa_2)
                )

                for nombre_variable in variables_comunes:

                    clave_1, valor_1 = mapa_1[nombre_variable]
                    clave_2, valor_2 = mapa_2[nombre_variable]

                    if (
                        not self._valor_disponible(valor_1)
                        or not self._valor_disponible(valor_2)
                    ):
                        continue

                    compatibilidad = self._comparar_compatibilidad(
                        primero,
                        segundo,
                        clave_1
                    )

                    if not compatibilidad["compatible"]:

                        problemas = compatibilidad["problemas"]

                        if (
                            compatibilidad.get("misma_entidad")
                            and compatibilidad.get("mismo_tipo_entidad")
                            and compatibilidad.get("misma_unidad")
                            and not compatibilidad.get("mismo_periodo")
                            and compatibilidad.get("periodo_1") is not None
                            and compatibilidad.get("periodo_2") is not None
                        ):

                            diferencias_temporales.append({
                                "evidencia_1": primero["id"],
                                "evidencia_2": segundo["id"],
                                "variable": nombre_variable,
                                "periodo_1": compatibilidad["periodo_1"],
                                "periodo_2": compatibilidad["periodo_2"],
                                "problemas": problemas
                            })

                        else:

                            comparaciones_no_validas.append({
                                "evidencia_1": primero["id"],
                                "evidencia_2": segundo["id"],
                                "variable": nombre_variable,
                                "problemas": problemas
                            })
                            
                        continue                        

                    numero_1 = self._numero(valor_1)
                    numero_2 = self._numero(valor_2)

                    unidad_convertible = (
                        compatibilidad.get("estado_unidades")
                        == "convertible"
                    )

                    if (
                        unidad_convertible
                        and numero_1 is not None
                        and numero_2 is not None
                    ):

                        comparacion = compatibilidad.get(
                            "comparacion_unidades"
                        )

                        factor = (
                            comparacion.get("factor_conversion_decimal")
                            if isinstance(comparacion, dict)
                            else None
                        )

                        if factor is None and isinstance(comparacion, dict):
                            factor = comparacion.get(
                                "factor_conversion"
                            )

                        try:
                            decimal_1 = Decimal(str(valor_1))
                            decimal_2 = Decimal(str(valor_2))
                            decimal_factor = Decimal(str(factor))

                            if (
                                not decimal_1.is_finite()
                                or not decimal_2.is_finite()
                                or not decimal_factor.is_finite()
                                or decimal_factor <= 0
                            ):
                                raise ValueError(
                                    "Valores decimales no válidos."
                                )

                            with localcontext() as contexto_decimal:

                                contexto_decimal.prec = max(
                                    28,
                                    min(
                                        self.PRECISION_MAXIMA_CONVERSION,
                                        256
                                    )
                                )

                                valor_2_comparable = (
                                    decimal_2 / decimal_factor
                                )

                                valores_diferentes = (
                                    decimal_1 != valor_2_comparable
                                )

                        except (
                            TypeError,
                            ValueError,
                            ArithmeticError,
                            InvalidOperation,
                        ):

                            comparaciones_no_validas.append({
                                "evidencia_1": primero["id"],
                                "evidencia_2": segundo["id"],
                                "variable": nombre_variable,
                                "problemas": [
                                    "No fue posible convertir los valores "
                                    "a una unidad común con precisión válida."
                                ]
                            })

                            continue

                    elif numero_1 is not None and numero_2 is not None:

                        try:
                            decimal_1 = Decimal(str(valor_1))
                            decimal_2 = Decimal(str(valor_2))

                            valores_diferentes = (
                                decimal_1 != decimal_2
                            )

                        except (
                            TypeError,
                            ValueError,
                            ArithmeticError,
                            InvalidOperation,
                        ):

                            comparaciones_no_validas.append({
                                "evidencia_1": primero["id"],
                                "evidencia_2": segundo["id"],
                                "variable": nombre_variable,
                                "problemas": [
                                    "No fue posible comparar los valores "
                                    "numéricos con precisión válida."
                                ]
                            })

                            continue

                    else:

                        try:
                            valores_diferentes = (
                                self._serializar(valor_1)
                                != self._serializar(valor_2)
                            )
                        except (
                            TypeError,
                            ValueError,
                            OverflowError
                        ):

                            comparaciones_no_validas.append({
                                "evidencia_1": primero["id"],
                                "evidencia_2": segundo["id"],
                                "variable": nombre_variable,
                                "problemas": [
                                    "No fue posible comparar los valores."
                                ]
                            })

                            continue

                    if valores_diferentes:

                        diferencias_valores.append({
                            "evidencia_1": primero["id"],
                            "evidencia_2": segundo["id"],
                            "variable": nombre_variable,
                            "valor_1": valor_1,
                            "valor_2": valor_2,
                            "periodo": compatibilidad["periodo_1"],
                            "problemas": [
                                "Los valores son diferentes, pero esa "
                                "diferencia no demuestra por sí sola "
                                "una contradicción lógica."
                            ]
                        })

        return {
            "contradicciones": contradicciones,
            "diferencias_temporales": diferencias_temporales,
            "diferencias_valores": diferencias_valores,
            "comparaciones_no_validas": comparaciones_no_validas,
            "advertencia": (
                "Las diferencias entre registros no son necesariamente "
                "contradicciones. Se requiere una incompatibilidad "
                "lógica entre afirmaciones comparables."
            )
        }

    # =====================================================
    # 11. COMPARACIÓN DE HIPÓTESIS
    # =====================================================

    def _comparar_hipotesis(
        self,
        hipotesis,
        hipotesis_alternativas,
        evidencias
    ):

        resultados = []

        direcciones_favorables = {
            "favorable",
            "apoya",
            "positiva"
        }

        direcciones_contrarias = {
            "contraria",
            "refuta",
            "negativa"
        }

        hipotesis_evaluadas = []

        if isinstance(hipotesis, dict):
            hipotesis_evaluadas.append(
                (hipotesis, True)
            )

        for alternativa in hipotesis_alternativas:

            if isinstance(alternativa, dict):
                hipotesis_evaluadas.append(
                    (alternativa, False)
                )

        for alternativa, es_principal in hipotesis_evaluadas:

            variables_alternativa = self._variables_hipotesis(
                alternativa
            )

            favorables = []
            contrarias = []
            no_evaluables = []
            grupos_favorables = set()
            grupos_contrarios = set()

            for evidencia in evidencias:

                direccion = evidencia.get(
                    "direccion"
                )

                variables = set(
                    evidencia.get(
                        "variables_con_valor", []
                    )
                )

                coincidentes = variables.intersection(
                    variables_alternativa
                )

                if not coincidentes:
                    continue

                calidad = evidencia.get(
                    "calidad", {}
                )

                evaluable = (
                    calidad.get("fecha_valida", False)
                    and calidad.get("fuente_identificada", False)
                    and bool(coincidentes)
                )

                if not evaluable:

                    no_evaluables.append(
                        evidencia["id"]
                    )

                    continue

                grupo = self._grupo_dependencia(
                    evidencia
                )

                if direccion in direcciones_favorables:

                    favorables.append(
                        evidencia["id"]
                    )

                    if grupo is not None:
                        grupos_favorables.add(grupo)

                elif direccion in direcciones_contrarias:

                    contrarias.append(
                        evidencia["id"]
                    )

                    if grupo is not None:
                        grupos_contrarios.add(grupo)

                else:

                    no_evaluables.append(
                        evidencia["id"]
                    )

            resultados.append({
                "hipotesis_id": alternativa.get(
                    "id",
                    alternativa.get("hipotesis_id")
                ),
                "es_principal": es_principal,
                "descripcion": alternativa.get(
                    "descripcion"
                ),
                "evidencias_favorables": favorables,
                "evidencias_contrarias": contrarias,
                "evidencias_no_evaluables": no_evaluables,
                "grupos_favorables": len(grupos_favorables),
                "grupos_contrarios": len(grupos_contrarios),
                "limitacion": (
                    "La coincidencia de variables y direcciones "
                    "no permite determinar por sí sola cuál "
                    "hipótesis explica mejor los hechos. "
                    "Los grupos de dependencia no equivalen "
                    "a una demostración de independencia."
                )
            })

        return resultados

    # =====================================================
    # 12. VACÍOS DE INFORMACIÓN
    # =====================================================

    def _analizar_vacios(self, hipotesis, evidencias):

        esperadas = self._variables_hipotesis(
            hipotesis
        )

        identificadas = set()
        con_valor = set()
        entidades = set()
        contextos = set()
        periodos = set()

        evidencias_compatibles = []

        for evidencia in evidencias:

            entidad = self._identidad_entidad(
                evidencia
            )

            contexto = evidencia.get(
                "contexto", {}
            )

            periodo = self._periodo_evidencia(
                evidencia
            )

            if entidad is None:
                continue

            if not isinstance(contexto, dict) or not contexto:
                continue

            if periodo is None:
                continue

            evidencias_compatibles.append(evidencia)

            entidades.add(entidad)

            try:
                contextos.add(
                    self._firma(contexto)
                )
                periodos.add(
                    self._firma(periodo)
                )
            except (TypeError, ValueError, OverflowError):
                evidencias_compatibles.remove(evidencia)
                continue

            identificadas.update(
                evidencia.get(
                    "variables_identificadas", []
                )
            )

            con_valor.update(
                evidencia.get(
                    "variables_con_valor", []
                )
            )

        if len(entidades) > 1 or len(periodos) > 1:
     
            identificadas = set()
            con_valor = set()

            grupos = defaultdict(list)

            for evidencia in evidencias_compatibles:

                clave = (
                    evidencia.get("contexto", {}).get("usuario_id"),
                    self._normalizar_texto(evidencia.get("entidad_tipo"))
                    if self._es_texto(evidencia.get("entidad_tipo"))
                    else None,
                    self._identidad_entidad(evidencia),
                    self._periodo_evidencia(evidencia)
                )

                grupos[clave].append(evidencia)

            if grupos:

                grupo_principal = max(
                    grupos.values(),
                    key=lambda grupo: (
                        len(
                            esperadas.intersection(
                                set().union(*[
                                    set(evidencia.get("variables_con_valor", []))
                                    for evidencia in grupo
                                ])
                           )
                        ),
                        len(
                            set().union(*[
                                set(evidencia.get("variables_con_valor", []))
                                for evidencia in grupo
                            ])
                        )
                     )
                 )                    

                for evidencia in grupo_principal:

                    identificadas.update(
                        evidencia.get(
                            "variables_identificadas", []
                        )
                    )

                    con_valor.update(
                        evidencia.get(
                            "variables_con_valor", []
                        )
                    )

        faltantes = sorted(
            esperadas - identificadas
        )

        sin_valor = sorted(
            esperadas.intersection(identificadas) - con_valor
        )

        cobertura = (
            len(esperadas.intersection(con_valor))
            / len(esperadas)
            if esperadas
            else 0
        )

        return {
            "variables_esperadas": sorted(esperadas),
            "variables_identificadas": sorted(
                esperadas.intersection(identificadas)
            ),
            "variables_con_valor": sorted(
                esperadas.intersection(con_valor)
            ),
            "variables_faltantes": faltantes,
            "variables_sin_valor": sin_valor,
            "cobertura": round(cobertura, 4),
            "limitacion": (
                "La cobertura utiliza un grupo de evidencias "
                "con entidad, contexto y periodo compatibles. "
                "Mide disponibilidad de datos, no calidad "
                "ni capacidad explicativa."
            )
        }


    # =====================================================
    # 13. INCERTIDUMBRE
    # =====================================================

    def _evaluar_incertidumbre(
        self,
        evidencias,
        contradicciones,
        vacios,
        fuentes
    ):

        problemas = []

        fechas_invalidas = []
        fuentes_sin_identidad = []
        calidad_desconocida = []
        evidencias_antiguas = []

        for evidencia in evidencias:

            calidad = evidencia.get("calidad")
            if not isinstance(calidad, dict):
                calidad = {}
                
            if not calidad.get("fecha_valida", False):

                fechas_invalidas.append(
                    evidencia["id"]
                )

            if not calidad.get("fuente_identificada", False):

                fuentes_sin_identidad.append(
                    evidencia["id"]
                )

            if calidad.get("nivel") == "desconocida":

                calidad_desconocida.append(
                    evidencia["id"]
                )

            antiguedad = calidad.get(
                "antiguedad_dias"
            )

            if (
                antiguedad is not None
                and antiguedad > self.antiguedad_referencia_dias
            ):

                evidencias_antiguas.append(
                    evidencia["id"]
                )

        if fechas_invalidas:

            problemas.append(
                "Existen evidencias sin fecha válida."
            )

        if fuentes_sin_identidad:

            problemas.append(
                "Existen evidencias sin procedencia identificada."
            )

        if calidad_desconocida:

            problemas.append(
                "Existen evidencias cuya calidad no pudo evaluarse."
            )

        if evidencias_antiguas:

            problemas.append(
                "Existen evidencias que superan la antigüedad de referencia."
            )

        if contradicciones.get("contradicciones"):

            problemas.append(
                "Se detectaron posibles contradicciones."
            )

        comparaciones_no_validas = contradicciones.get(
            "comparaciones_no_validas", []
        )

        if comparaciones_no_validas:

            problemas.append(
                "Existen comparaciones que no pudieron validarse."
            )

        if vacios.get("variables_faltantes"):

            problemas.append(
                "Faltan variables necesarias para evaluar la hipótesis."
            )

        if vacios.get("variables_sin_valor"):

            problemas.append(
                "Hay variables identificadas sin valores disponibles."
            )

        if not fuentes.get("independencia_suficiente"):

            problemas.append(
                "No se alcanza el mínimo configurado de grupos de fuentes."
            )

        if not evidencias:

            nivel = "muy_alta"

        elif len(problemas) >= 5:

            nivel = "muy_alta"

        elif len(problemas) >= 3:

            nivel = "alta"

        elif len(problemas) >= 1:

            nivel = "moderada"

        else:

            nivel = "no_detectada"

        return {
            "nivel": nivel,
            "problemas": problemas,
            "fechas_invalidas": fechas_invalidas,
            "fuentes_sin_identidad": fuentes_sin_identidad,
            "calidad_desconocida": calidad_desconocida,
            "evidencias_antiguas": evidencias_antiguas,
            "comparaciones_no_validas": len(
                comparaciones_no_validas
            ),
            "total_problemas": len(problemas),
            "advertencia": (
                "El nivel es una clasificación cualitativa de "
                "limitaciones detectadas, no una probabilidad "
                "estadística de que la hipótesis sea falsa."
            )
        }

    # =====================================================
    # 14. RESPALDO DE LA HIPÓTESIS
    # =====================================================

    def _determinar_respaldo(
        self,
        clasificacion,
        relaciones,
        contradicciones,
        fuentes
    ):

        completas = len(
            clasificacion["completas"]
        )

        parciales = len(
            clasificacion["parciales"]
        )

        insuficientes = len(
            clasificacion["insuficientes"]
        )

        relacionadas_ids = {
            registro["evidencia_id"]
            for registro in relaciones["relacionadas"]
        }

        parciales_ids = {
            registro["evidencia_id"]
            for registro in relaciones["parciales"]
        }

        evidencias_por_id = {}

        for evidencia in (
            clasificacion["completas"]
            + clasificacion["parciales"]
            + clasificacion["insuficientes"]
        ):
            evidencias_por_id[evidencia["id"]] = evidencia

        grupos_relacionados = set()

        for identificador in relacionadas_ids:

            evidencia = evidencias_por_id.get(
                identificador
            )

            if evidencia is None:
                continue

            grupo = self._grupo_dependencia(
                evidencia
            )

            if grupo is not None:
                grupos_relacionados.add(grupo)

        grupos_parciales = set()

        for identificador in parciales_ids:

            evidencia = evidencias_por_id.get(
                identificador
            )

            if evidencia is None:
                continue

            grupo = self._grupo_dependencia(
                evidencia
            )

            if grupo is not None:
                grupos_parciales.add(grupo)

        relacionadas = len(relacionadas_ids)
        relacionadas_parciales = len(parciales_ids)

        total_evaluables = completas + parciales

        cantidad_contradicciones = len(
            contradicciones["contradicciones"]
        )

        fuentes_suficientes = fuentes[
            "independencia_suficiente"
        ]

        independencia_estimada = fuentes.get(         
            "independencia_estimada",
        False
        )

        if (
            total_evaluables
            < self.minimo_evidencias_evaluables
        ):

            nivel = "insuficiente"

        elif cantidad_contradicciones > 0:

            nivel = "conflictivo"

        elif (
            relacionadas == 0
            and relacionadas_parciales == 0
        ):

            nivel = "sin_respaldo_identificado"

        elif not fuentes_suficientes:

            nivel = "limitado"

        elif (
            len(grupos_relacionados)
            >= self.minimo_fuentes_independientes           
        ):

            nivel = "respaldo_documental"

        else:

            nivel = "parcial"

        return {
            "nivel": nivel,
            "evidencias_completas": completas,
            "evidencias_parciales": parciales,
            "evidencias_insuficientes": insuficientes,
            "evidencias_relacionadas": relacionadas,
            "relaciones_parciales": relacionadas_parciales,
            "grupos_relacionados": len(grupos_relacionados),
            "grupos_parciales": len(grupos_parciales),
            "contradicciones": cantidad_contradicciones,
            "grupos_de_fuentes": (
                fuentes["total_grupos_independientes"]
            ),
            "independencia_suficiente": fuentes_suficientes,
            "independencia_estimada": independencia_estimada,
            "conclusion": (
                "El respaldo documental describe la información "
                "disponible. No confirma causalidad ni demuestra "
                "que la hipótesis sea verdadera."
            )
        }

    # =====================================================
    # 15. CONFIGURACIÓN Y ESTADO DE LA EVALUACIÓN
    # =====================================================

    def _asegurar_configuracion(self):

        valores = {
            "antiguedad_referencia_dias": 365,
            "minimo_fuentes_independientes": 2,
            "minimo_evidencias_evaluables": 1,
            "max_historial_evaluaciones": 1000
        }

        for nombre, valor in valores.items():

            actual = getattr(
                self,
                nombre,
                None
            )

            if (
                not isinstance(actual, int)
                or isinstance(actual, bool)
                or actual < 1
            ):

                setattr(
                    self,
                    nombre,
                    valor
                )

        if not isinstance(
            getattr(self, "estado", None),
            str
        ):
            self.estado = "preparado"

        if not hasattr(
            self,
            "ultima_evaluacion"
        ):
            self.ultima_evaluacion = None

        if not isinstance(
            getattr(self, "historial_evaluaciones", None),
            list
        ):
            self.historial_evaluaciones = []

        if not isinstance(
            getattr(self, "aprendizajes", None),
            list
        ):
            self.aprendizajes = []

        if not isinstance(
            getattr(self, "resultados_reales", None),
            list
        ):
            self.resultados_reales = []

    # =====================================================
    # 16. EVALUACIÓN PRINCIPAL
    # =====================================================

    def evaluar(
        self,
        hipotesis,
        evidencias=None,
        hipotesis_alternativas=None,
        preguntas_investigacion=None
    ):

        self._asegurar_configuracion()

        if not isinstance(hipotesis, dict):

            raise ValueError(
                "La hipótesis debe ser un diccionario."
            )

        if evidencias is None:
            evidencias = []

        if not isinstance(evidencias, list):

            raise ValueError(
                "Las evidencias deben proporcionarse como una lista."
            )

        if hipotesis_alternativas is None:
            hipotesis_alternativas = []

        if not isinstance(hipotesis_alternativas, list):

            raise ValueError(
                "Las hipótesis alternativas deben ser una lista."
            )

        if preguntas_investigacion is None:
            preguntas_investigacion = []

        if not isinstance(preguntas_investigacion, list):

            raise ValueError(
                "Las preguntas de investigación deben ser una lista."
            )

        try:
            hipotesis, correcta = self._copiar_seguro(
                hipotesis,
                {}
            )
        except Exception as error:

            raise ValueError(
                "No fue posible copiar la hipótesis de forma segura."
            ) from error

        if not correcta or not isinstance(hipotesis, dict):

            raise ValueError(
                "La hipótesis no pudo normalizarse correctamente."
            )

        normalizadas = []
        rechazadas = []

        for indice, evidencia in enumerate(evidencias):

            if not isinstance(evidencia, dict):

                rechazadas.append({
                    "indice": indice,
                    "motivo": "La evidencia no es un diccionario."
                })

                continue

            normalizada = self._normalizar_evidencia(
                evidencia
            )

            if normalizada is None:

                rechazadas.append({
                    "indice": indice,
                    "motivo": (
                        "No fue posible normalizar la evidencia."
                    )
                })

                continue

            calidad = self._evaluar_calidad(
                normalizada,
                hipotesis 
            )

            normalizada["calidad"] = calidad

            normalizadas.append(
                normalizada
            )

        evidencias_unicas, duplicados = (
            self._detectar_duplicados(
                normalizadas
            )
        )

        clasificacion = self._clasificar_evidencias(
            evidencias_unicas
        )

        relaciones = self._analizar_relaciones(
            hipotesis,
            evidencias_unicas
        )

        contradicciones = self._detectar_contradicciones(
            evidencias_unicas
        )

        fuentes = self._analizar_fuentes(
            evidencias_unicas
        )

        temporalidad = self._analizar_temporalidad(
            evidencias_unicas
        )

        vacios = self._analizar_vacios(
            hipotesis,
            evidencias_unicas
        )

        incertidumbre = self._evaluar_incertidumbre(
            evidencias_unicas,
            contradicciones,
            vacios,
            fuentes
        )

        respaldo = self._determinar_respaldo(
            clasificacion,
            relaciones,
            contradicciones,
            fuentes
        )

        alternativas = self._comparar_hipotesis(
            hipotesis,
            hipotesis_alternativas,
            evidencias_unicas
        )

        preguntas = [
            pregunta.strip()
            for pregunta in preguntas_investigacion
            if self._es_texto(pregunta)
        ]

        resultado = {
            "evaluacion_id": str(uuid.uuid4()),
            "version": self.VERSION,
            "fecha_evaluacion": datetime.now(
                self.ZONA_HORARIA
            ).isoformat(),

            "hipotesis": hipotesis,

            "respaldo": respaldo,

            "clasificacion": {
                "completas": [
                    evidencia["id"]
                    for evidencia in clasificacion["completas"]
                ],
                "parciales": [
                    evidencia["id"]
                    for evidencia in clasificacion["parciales"]
                ],
                "insuficientes": [
                    evidencia["id"]
                    for evidencia in clasificacion["insuficientes"]
                ],
                "advertencia": clasificacion["advertencia"]
            },

            "relaciones": relaciones,

            "contradicciones": contradicciones,

            "fuentes": fuentes,

            "temporalidad": temporalidad,

            "vacios": vacios,

            "incertidumbre": incertidumbre,

            "hipotesis_alternativas": alternativas,

            "preguntas_investigacion": preguntas,

            "duplicados": duplicados,

            "evidencias": evidencias_unicas,

            "estadisticas": {
                "recibidas": len(evidencias),
                "normalizadas": len(normalizadas),
                "unicas": len(evidencias_unicas),
                "duplicadas": len(duplicados),
                "rechazadas": len(rechazadas),
                "evaluables": (
                    len(clasificacion["completas"])
                    + len(clasificacion["parciales"])
                )
            },

            "evidencias_rechazadas": rechazadas,

            "limitaciones": [
                "La coincidencia de variables no demuestra causalidad.",
                "La dirección declarada no demuestra que una evidencia sea correcta.",
                "La identificación de fuentes no demuestra independencia.",
                "El respaldo documental no equivale a confirmación de la hipótesis.",
                "Los datos ausentes limitan la capacidad de evaluación."
            ]
        }

        try:
            copia_resultado, correcta = self._copiar_seguro(
                resultado,
                {}
            )
        except Exception as error:

            raise ValueError(
                "No fue posible guardar la evaluación de forma segura."
            ) from error

        if not correcta or not isinstance(copia_resultado, dict):

            raise ValueError(
                "La evaluación no pudo copiarse correctamente."
            )

        self.ultima_evaluacion = copia_resultado

        copia_historial, correcta = self._copiar_seguro(
            resultado,
            {}
        )

        if not correcta or not isinstance(copia_historial, dict):

            raise ValueError(
                "No fue posible guardar la evaluación en el historial."
            )

        self.historial_evaluaciones.append(
            copia_historial
        )

        if (
            len(self.historial_evaluaciones)
            > self.max_historial_evaluaciones
        ):

            self.historial_evaluaciones = (
                self.historial_evaluaciones[
                    -self.max_historial_evaluaciones:
                ]
            )

        self.estado = "evaluado"

        return resultado
