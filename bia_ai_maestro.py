from datetime import datetime
import json
import os
import uuid
import tempfile
import psycopg2
from psycopg2.extras import RealDictCursor

ARCHIVO = "conocimiento_maestro.json"
TIPOS_VALIDOS = ["temporada", "proveedor", "margen", "comportamiento"]

class Maestro:
    def __init__(self):
      self.database_url = os.environ.get("BIA_CORE_DATABASE_URL")

      if not self.database_url:
          raise RuntimeError("Falta BIA_CORE_DATABASE_URL")

      self._crear_tabla()

    def _nombre_backup(self, tipo):
        return f"{ARCHIVO}.{tipo}.{datetime.now().strftime('%Y%m%d%H%M%S')}.{uuid.uuid4().hex[:8]}.json"

    def _cargar_seguro(self):
        if not os.path.exists(ARCHIVO):
            return []
        try:
            with open(ARCHIVO, "r", encoding="utf-8") as f:
                datos = json.load(f)
                if not isinstance(datos, list):
                    raise ValueError("No es lista")

                originales = len(datos)
                filtrados = [c for c in datos if isinstance(c, dict)]
                
                if len(filtrados) != originales:
                    backup = self._nombre_backup("parcial")
                    try:
                        with open(backup, "w", encoding="utf-8") as b:
                            json.dump(datos, b, indent=2, ensure_ascii=False)
                        print(f"⚠️ {originales - len(filtrados)} registros dañados. Backup en {backup}")
                    except Exception as e:
                        self._escritura_bloqueada = True
                        self._motivo_bloqueo = f"No se pudo crear backup parcial {backup}: {e}"
                        print(f"❌ {self._motivo_bloqueo}")
                        print("❌ Escritura BLOQUEADA para no perder datos.")
                        return datos
                return filtrados

        except (json.JSONDecodeError, ValueError, IOError, UnicodeDecodeError) as e:
            backup = self._nombre_backup("corrupto")
            try:
                if os.path.exists(ARCHIVO):
                    os.rename(ARCHIVO, backup)
                    print(f"⚠️ Archivo corrupto -> backup en {backup}")
            except Exception as e2:
                # CORRECCION FINAL: Bloquear también aquí si falla el rename
                self._escritura_bloqueada = True
                self._motivo_bloqueo = f"No se pudo respaldar archivo corrupto {ARCHIVO}: {e2}"
                print(f"❌ {self._motivo_bloqueo}")
                print("❌ Escritura BLOQUEADA para proteger los datos.")
                # Importante: no devolver [] si no pudimos respaldar
                # Devolvemos [] pero bloqueado, así no sobrescribe
            return []

    def _guardado_atomico(self, datos):
        if self._escritura_bloqueada:
            raise IOError(f"Escritura bloqueada: {self._motivo_bloqueo}")

        fd, temp_path = tempfile.mkstemp(dir=".")
        try:
            with os.fdopen(fd, 'w', encoding="utf-8") as tmp:
                json.dump(datos, tmp, indent=2, ensure_ascii=False)
            os.replace(temp_path, ARCHIVO)
        except Exception:
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            except OSError:
                pass
            raise

    def ensenar(self, texto, tipo):
        if not isinstance(texto, str):
            return {"ok": False, "error": "Debe ser texto"}
        texto_limpio = texto.strip()
        if not texto_limpio or len(texto_limpio) < 10:
            return {"ok": False, "error": "Texto muy corto (mín 10 caracteres)"}
        if not isinstance(tipo, str):
            return {"ok": False, "error": "Tipo inválido"}
        tipo = tipo.strip().lower()
        if tipo not in TIPOS_VALIDOS: 
            return {"ok": False, "error": f"Usa: {', '.join(TIPOS_VALIDOS)}"}

        max_id = max(
            (
                c["id_numerico"]
                for c in self.conocimiento
                if isinstance(c, dict)
                and isinstance(c.get("id_numerico"), int)
                and not isinstance(c.get("id_numerico"), bool)
            ),
            default=0
        )

        registro = {
            "id_unico": str(uuid.uuid4()),
            "id_numerico": max_id + 1,
            "texto": texto_limpio,
            "tipo": tipo,
            "origen": "MAESTRO",
            "estado": "REGISTRADO",
            "fecha": datetime.now().astimezone().isoformat()
        }
        
        self.conocimiento.append(registro)
        try:
            self._guardado_atomico(self.conocimiento)
        except Exception as e:
            self.conocimiento.pop()
            return {"ok": False, "error": f"Error al guardar: {e}"}
        return {
          "ok": True,
          "mensaje": f"Aprendido [{tipo}] #{registro['id_numerico']}",
          "registro": dict(registro)
        }

    def ver_todo(self):
        return [dict(c) for c in self.conocimiento if isinstance(c, dict)]

    def buscar(self, termino):
     if not isinstance(termino, str):
        return []

     termino = termino.lower().strip()
     if not termino:
         return []

     return [
         c for c in self.ver_todo()
         if termino in str(c.get("texto", "")).lower()
         or termino in str(c.get("tipo", "")).lower()
     ]

    def contar(self):
        return len(self.ver_todo())
        
if __name__ == "__main__":
    print("--- BIA AI V3.8 ---")
    bia = Maestro()
    while True:
        t = input("\n¿Qué le enseñas? (salir): ")
        if t.strip().lower() == "salir":
            break
        tp = input(f"Tipo {TIPOS_VALIDOS}: ")
        print(bia.ensenar(t, tp))
