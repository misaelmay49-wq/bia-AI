from conector_maestro import ConectorMaestro

class BIAAI:

    def __init__(self):
        self.maestro = ConectorMaestro()
        self.conocimientos_maestro = []

    def sincronizar_maestro(self):
        datos = self.maestro.obtener_todos()

        self.conocimientos_maestro = datos

        return {
            "ok": True,
            "total": len(self.conocimientos_maestro)
        }

    def consultar_conocimientos(self):
        return list(self.conocimientos_maestro)
