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
                    texto.replace("Z", "+00:00")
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

        return self._normalizar_identificador(
            entidad_id
        )

    # ---------------------------------------------------------
    # PERIODOS
    # ---------------------------------------------------------

    def _periodo_evidencia(self, evidencia):
        periodo = evidencia.get("periodo")

        if not isinstance(periodo, str):
            return None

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

        if unidad is None:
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
