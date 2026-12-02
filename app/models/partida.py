import time
from app.models.barcos import FlotaFactory, Barco
from app.models.tablero import Tablero
from app.models.estados import EstadoPartida, EstadoEsperandoRival
from app.models.cosmeticos import TIMEOUT_RECONEXION_SEGUNDOS


class PartidaJuego:
    def __init__(
        self,
        codigo: str,
        nombre_flota: str,
        tamano_tablero: int,
        config_barcos: list[dict],
        es_privada: bool = False,
        es_copas: bool = False,
    ):
        self.codigo = codigo
        self.nombre_flota = nombre_flota
        self.tamano_tablero = tamano_tablero
        self.config_barcos = config_barcos
        self.es_privada = bool(es_privada)
        self.es_copas = bool(es_copas)
        self.jugadores: dict[int, str] = {}
        self.tableros: dict[int, Tablero] = {}
        self.flotas_listas: dict[int, bool] = {}
        self.turno_actual_id: int | None = None
        self.ganador_id: int | None = None
        self.numero_turno: int = 0
        self.bitacora: list[str] = []
        self.estado: EstadoPartida = EstadoEsperandoRival()
        self.ultima_actividad: float = time.time()
        self.ultimo_pago_monedas: dict[int, float] = {}
        self.ultima_presencia: dict[int, float] = {}
        self.desconectado_desde: dict[int, float] = {}
        self.recompensa_victoria_pagada: bool = False

    def _asegurar_campos_presencia(self) -> None:
        if not hasattr(self, "ultima_presencia"):
            self.ultima_presencia = {}
        if not hasattr(self, "desconectado_desde"):
            self.desconectado_desde = {}
        if not hasattr(self, "ultimo_pago_monedas"):
            self.ultimo_pago_monedas = {}
        if not hasattr(self, "recompensa_victoria_pagada"):
            self.recompensa_victoria_pagada = False

    def registrar_jugador(self, jugador_id: int, username: str) -> None:
        self._asegurar_campos_presencia()
        self.jugadores[jugador_id] = username
        self.tableros[jugador_id] = Tablero(self.tamano_tablero)
        self.flotas_listas[jugador_id] = False
        self.ultima_presencia[jugador_id] = time.time()
        self.desconectado_desde.pop(jugador_id, None)
        self.registrar_evento(f"⚓ Comandante {username} tomó el mando en el sector {self.codigo}.")

    def marcar_presencia(self, jugador_id: int) -> None:
        self._asegurar_campos_presencia()
        if jugador_id not in self.jugadores:
            return
        estaba_fuera = jugador_id in self.desconectado_desde
        self.ultima_presencia[jugador_id] = time.time()
        self.desconectado_desde.pop(jugador_id, None)
        if estaba_fuera and self.estado.nombre in ("DESPLIEGUE", "EN_CURSO"):
            self.registrar_evento(f"📡 ¡{self.jugadores[jugador_id]} regresó al puente de mando!")

    def marcar_salida(self, jugador_id: int) -> None:
        self._asegurar_campos_presencia()
        if jugador_id not in self.jugadores:
            return
        if jugador_id not in self.desconectado_desde:
            self.desconectado_desde[jugador_id] = time.time()
            if self.estado.nombre in ("DESPLIEGUE", "EN_CURSO"):
                self.registrar_evento(
                    f"⚠️ {self.jugadores[jugador_id]} abandonó el puente. Tiene {TIMEOUT_RECONEXION_SEGUNDOS}s para volver."
                )

    def actualizar_desconexiones_silenciosas(self, umbral_segundos: float = 8.0) -> None:
        """Detecta si un jugador cerró la pestaña sin pulsar salir."""
        self._asegurar_campos_presencia()
        if self.estado.nombre not in ("DESPLIEGUE", "EN_CURSO"):
            return
        ahora = time.time()
        for jid in list(self.jugadores.keys()):
            if jid in self.desconectado_desde:
                continue
            ultima = self.ultima_presencia.get(jid)
            if ultima is not None and (ahora - ultima) > umbral_segundos:
                self.desconectado_desde[jid] = ultima + umbral_segundos
                self.registrar_evento(
                    f"⚠️ Señal perdida con {self.jugadores[jid]}. Cuenta regresiva de {TIMEOUT_RECONEXION_SEGUNDOS}s iniciada."
                )

    def esta_desconectado(self, jugador_id: int) -> bool:
        self._asegurar_campos_presencia()
        return jugador_id in self.desconectado_desde

    def hay_algun_jugador_en_sala(self) -> bool:
        self._asegurar_campos_presencia()
        if not self.jugadores:
            return False
        return any(jid not in self.desconectado_desde for jid in self.jugadores)

    def segundos_restantes_reconexion(self, jugador_id: int) -> int | None:
        self._asegurar_campos_presencia()
        desde = self.desconectado_desde.get(jugador_id)
        if desde is None:
            return None
        restantes = TIMEOUT_RECONEXION_SEGUNDOS - (time.time() - desde)
        return max(0, int(round(restantes)))

    def construir_flota_jugador(self) -> list[Barco]:
        return FlotaFactory.crear_flota_desde_config(self.config_barcos)

    def cambiar_estado(self, nuevo_estado: EstadoPartida) -> None:
        self.estado = nuevo_estado
        self.ultima_actividad = time.time()
        mensajes_inmersivos = {
            "DESPLIEGUE": "📡 ¡Flota enemiga detectada en el horizonte! Desplieguen sus barcos.",
            "EN_CURSO": "🎯 ¡Flota enemiga encontrada! Todos a sus puestos, ¡comienza la batalla!",
            "FINALIZADO": "🏁 ¡Operación naval finalizada!",
        }
        mensaje = mensajes_inmersivos.get(nuevo_estado.nombre)
        if mensaje:
            self.registrar_evento(mensaje)

    def registrar_evento(self, mensaje: str) -> None:
        self.ultima_actividad = time.time()
        self.bitacora.append(mensaje)
        if len(self.bitacora) > 30:
            self.bitacora.pop(0)

    def obtener_rival_id(self, jugador_id: int) -> int:
        for jid in self.jugadores:
            if jid != jugador_id:
                return jid
        raise ValueError("Aún no hay rival en la sala.")

    def unirse(self, jugador_id: int, username: str) -> None:
        self.estado.unirse(self, jugador_id, username)

    def desplegar(self, jugador_id: int, ubicaciones: list[dict] | None = None) -> None:
        self.estado.desplegar_flota(self, jugador_id, ubicaciones)

    def disparar(self, jugador_id: int, fila: int, col: int) -> dict:
        return self.estado.disparar(self, jugador_id, fila, col)

    def forzar_victoria_por_abandono(self, ganador_id: int, motivo: str) -> None:
        from app.models.estados import EstadoFinalizado
        self.ganador_id = ganador_id
        self.registrar_evento(motivo)
        self.cambiar_estado(EstadoFinalizado())

    def serializar_vista(self, jugador_id: int) -> dict:
        self._asegurar_campos_presencia()
        rival_id = next((jid for jid in self.jugadores if jid != jugador_id), None)
        tablero_propio = self.tableros[jugador_id].vista_propia() if jugador_id in self.tableros else []
        tablero_rival = self.tableros[rival_id].vista_enemiga() if rival_id and rival_id in self.tableros else []
        barcos_propios = (
            [b.to_dict() for b in self.tableros[jugador_id].barcos]
            if jugador_id in self.tableros
            else []
        )
        barcos_rival_hundidos = (
            [b.to_dict() for b in self.tableros[rival_id].barcos if b.esta_hundido()]
            if rival_id and rival_id in self.tableros
            else []
        )
        rival_desconectado = rival_id is not None and self.esta_desconectado(rival_id)
        segundos_reconexion = (
            self.segundos_restantes_reconexion(rival_id) if rival_desconectado else None
        )

        return {
            "codigo": self.codigo,
            "es_privada": getattr(self, "es_privada", False),
            "es_copas": getattr(self, "es_copas", False),
            "estado": self.estado.nombre,
            "tamano_tablero": self.tamano_tablero,
            "nombre_flota": self.nombre_flota,
            "config_barcos": self.config_barcos,
            "jugadores": self.jugadores,
            "flota_lista": self.flotas_listas.get(jugador_id, False),
            "rival_listo": self.flotas_listas.get(rival_id, False) if rival_id else False,
            "rival_desconectado": rival_desconectado,
            "segundos_reconexion": segundos_reconexion,
            "turno_actual_id": self.turno_actual_id,
            "es_mi_turno": self.turno_actual_id == jugador_id,
            "ganador_id": self.ganador_id,
            "ganador_nombre": self.jugadores.get(self.ganador_id) if self.ganador_id else None,
            "tablero_propio": tablero_propio,
            "tablero_rival": tablero_rival,
            "barcos_propios": barcos_propios,
            "barcos_rival_hundidos": barcos_rival_hundidos,
            "bitacora": self.bitacora[-14:],
        }