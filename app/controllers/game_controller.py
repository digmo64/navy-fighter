import os
import queue
import random
import string
import threading
import time
from app.models.partida import PartidaJuego
from app.models.database import db_session
from app.models.repositories import JugadorRepository, FlotaRepository, PartidaRepository
from app.models.file_manager import FileManager
from app.models.cosmeticos import (
    CATALOGO_PASE_BATALLA,
    ITEMS_POR_ID,
    MONEDAS_POR_TICK,
    SEGUNDOS_POR_TICK,
    MONEDAS_POR_VICTORIA,
    TIMEOUT_RECONEXION_SEGUNDOS,
    COPAS_POR_VICTORIA,
    COPAS_POR_DERROTA,
    LIGAS_COPAS,
    calcular_liga_copas,
)
from app.controllers.concurrency import MonitorSalasThread, ExportadorCSVWorker

EN_PYTHONANYWHERE = (
    "PYTHONANYWHERE_DOMAIN" in os.environ or "PYTHONANYWHERE_SITE" in os.environ
)


class GameController:
    def __init__(self):
        self.salas_activas: dict[str, PartidaJuego] = {}
        self._lock = threading.Lock()
        self.cola_exportacion: queue.Queue = queue.Queue()

        self.worker_csv = ExportadorCSVWorker(self.cola_exportacion)
        self.monitor_salas = MonitorSalasThread(self)

        # En PythonAnywhere WSGI los hilos daemon en background están restringidos
        if not EN_PYTHONANYWHERE:
            self.worker_csv.start()
            self.monitor_salas.start()

    def inicializar_datos_base(self) -> None:
        session = db_session()
        try:
            flota_repo = FlotaRepository(session)
            if not flota_repo.listar_todas():
                for item in FileManager.leer_flotas_iniciales():
                    flota_repo.crear(
                        nombre=item["nombre"],
                        descripcion=item.get("descripcion", ""),
                        tamano_tablero=item.get("tamano_tablero", 8),
                        barcos=item["barcos"],
                    )
        finally:
            db_session.remove()

    def _generar_codigo_sala(self) -> str:
        while True:
            codigo = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
            if codigo not in self.salas_activas:
                return codigo

    # --- CRUD JUGADORES Y AUTENTICACIÓN ---
    def listar_jugadores(self) -> list[dict]:
        session = db_session()
        try:
            return [j.to_dict() for j in JugadorRepository(session).listar_todos()]
        finally:
            db_session.remove()

    def obtener_jugador(self, jugador_id: int | None) -> dict | None:
        if not jugador_id:
            return None
        session = db_session()
        try:
            j = JugadorRepository(session).obtener_por_id(int(jugador_id))
            return j.to_dict() if j else None
        finally:
            db_session.remove()

    def crear_jugador(self, username: str, password: str = "") -> dict:
        if not username or not username.strip():
            raise ValueError("El nombre de comandante es obligatorio.")
        session = db_session()
        try:
            repo = JugadorRepository(session)
            if repo.obtener_por_username(username):
                raise ValueError("Ese nombre de comandante ya existe.")
            return repo.crear(username, password=password).to_dict()
        finally:
            db_session.remove()

    def registrar_comandante(self, username: str, password: str) -> dict:
        if not username or len(username.strip()) < 2:
            raise ValueError("El nombre de comandante debe tener al menos 2 caracteres.")
        if not password or len(password) < 4:
            raise ValueError("La contraseña debe tener al menos 4 caracteres.")
        return self.crear_jugador(username, password=password)

    def iniciar_sesion_comandante(self, username: str, password: str) -> dict:
        if not username or not username.strip() or not password:
            raise ValueError("Ingresa tu nombre de comandante y contraseña.")
        session = db_session()
        try:
            jugador = JugadorRepository(session).autenticar(username, password)
            return jugador.to_dict()
        finally:
            db_session.remove()

    def actualizar_jugador(self, jugador_id: int, username: str) -> dict:
        if not username or not username.strip():
            raise ValueError("El nuevo nombre es obligatorio.")
        session = db_session()
        try:
            repo = JugadorRepository(session)
            existente = repo.obtener_por_username(username)
            if existente and existente.id != jugador_id:
                raise ValueError("Ya existe otro comandante con ese nombre.")
            return repo.actualizar_nombre(jugador_id, username).to_dict()
        finally:
            db_session.remove()

    def eliminar_jugador(self, jugador_id: int) -> None:
        session = db_session()
        try:
            JugadorRepository(session).eliminar(jugador_id)
        finally:
            db_session.remove()

    # --- CRUD PLANTILLAS DE FLOTA ---
    def listar_flotas(self) -> list[dict]:
        session = db_session()
        try:
            return [f.to_dict() for f in FlotaRepository(session).listar_todas()]
        finally:
            db_session.remove()

    def crear_flota(self, nombre: str, descripcion: str, tamano_tablero: int, barcos: list[dict]) -> dict:
        if not nombre or not barcos:
            raise ValueError("Nombre y lista de barcos son obligatorios.")
        session = db_session()
        try:
            return FlotaRepository(session).crear(nombre, descripcion, tamano_tablero, barcos).to_dict()
        finally:
            db_session.remove()

    def actualizar_flota(self, flota_id: int, nombre: str, descripcion: str, tamano_tablero: int, barcos: list[dict]) -> dict:
        session = db_session()
        try:
            return FlotaRepository(session).actualizar(flota_id, nombre, descripcion, tamano_tablero, barcos).to_dict()
        finally:
            db_session.remove()

    def eliminar_flota(self, flota_id: int) -> None:
        session = db_session()
        try:
            FlotaRepository(session).eliminar(flota_id)
        finally:
            db_session.remove()

    # --- GESTIÓN DE SALAS MULTIJUGADOR ---
    def crear_sala(
        self,
        jugador_id: int,
        flota_id: int,
        es_privada: bool = False,
        es_copas: bool = False,
    ) -> dict:
        if es_copas:
            es_privada = False
        session = db_session()
        try:
            jugador = JugadorRepository(session).obtener_por_id(jugador_id)
            flota = FlotaRepository(session).obtener_por_id(flota_id)
            if not jugador or not flota:
                raise ValueError("Jugador o plantilla de flota inválidos.")

            flota_dict = flota.to_dict()
            with self._lock:
                codigo = self._generar_codigo_sala()
                partida = PartidaJuego(
                    codigo=codigo,
                    nombre_flota=flota_dict["nombre"],
                    tamano_tablero=flota_dict["tamano_tablero"],
                    config_barcos=flota_dict["barcos"],
                    es_privada=bool(es_privada),
                    es_copas=bool(es_copas),
                )
                partida.registrar_jugador(jugador.id, jugador.username)
                self.salas_activas[codigo] = partida

            PartidaRepository(session).crear_registro(codigo, jugador.id)
            return partida.serializar_vista(jugador.id)
        finally:
            db_session.remove()

    def _registrar_victoria_y_recompensa(self, partida: PartidaJuego) -> int:
        """Persiste el resultado final y otorga monedas (y copas si es sala competitiva) una sola vez."""
        partida._asegurar_campos_presencia()
        if partida.estado.nombre != "FINALIZADO" or partida.recompensa_victoria_pagada:
            return 0
        partida.recompensa_victoria_pagada = True
        ganador_id = partida.ganador_id
        jugadores_ids = list(partida.jugadores.keys())

        session = db_session()
        try:
            j_repo = JugadorRepository(session)
            p_repo = PartidaRepository(session)
            p_repo.actualizar_estado(partida.codigo, "FINALIZADO", ganador_id=ganador_id)
            if len(jugadores_ids) >= 1 and ganador_id:
                j2 = jugadores_ids[1] if len(jugadores_ids) > 1 else None
                j_repo.registrar_resultado_partida(jugadores_ids[0], j2, ganador_id)
                j_repo.sumar_monedas(ganador_id, MONEDAS_POR_VICTORIA)
                ganador_nombre = partida.jugadores.get(ganador_id, "Comandante")
                partida.registrar_evento(
                    f"🪙 {ganador_nombre} recibió +{MONEDAS_POR_VICTORIA} monedas por la victoria."
                )

                if getattr(partida, "es_copas", False):
                    j_repo.actualizar_copas(ganador_id, COPAS_POR_VICTORIA)
                    partida.registrar_evento(
                        f"🏆 {ganador_nombre} ganó +{COPAS_POR_VICTORIA} copas en Liga."
                    )
                    perdedor_id = next((pid for pid in jugadores_ids if pid != ganador_id), None)
                    if perdedor_id:
                        j_repo.actualizar_copas(perdedor_id, COPAS_POR_DERROTA)
                        perdedor_nombre = partida.jugadores.get(perdedor_id, "Rival")
                        partida.registrar_evento(
                            f"📉 {perdedor_nombre} perdió {abs(COPAS_POR_DERROTA)} copas."
                        )

                return MONEDAS_POR_VICTORIA
            return 0
        finally:
            db_session.remove()

    def _verificar_abandono_partida_bloqueada(self, partida: PartidaJuego) -> bool:
        """Debe llamarse dentro de self._lock. Devuelve True si la partida se cerró por abandono."""
        partida.actualizar_desconexiones_silenciosas()
        if partida.estado.nombre not in ("DESPLIEGUE", "EN_CURSO"):
            return False

        if not partida.hay_algun_jugador_en_sala():
            from app.models.estados import EstadoFinalizado
            partida.registrar_evento("🚫 Ambos comandantes abandonaron la batalla. Sala cerrada.")
            partida.cambiar_estado(EstadoFinalizado())
            return True

        ahora = time.time()
        for jid, desde in list(partida.desconectado_desde.items()):
            if (ahora - desde) >= TIMEOUT_RECONEXION_SEGUNDOS:
                ganador_id = next((pid for pid in partida.jugadores if pid != jid), None)
                if ganador_id and not partida.esta_desconectado(ganador_id):
                    rival_nombre = partida.jugadores.get(jid, "El rival")
                    ganador_nombre = partida.jugadores.get(ganador_id, "Comandante")
                    partida.forzar_victoria_por_abandono(
                        ganador_id,
                        f"🏆 {rival_nombre} tardó más de {TIMEOUT_RECONEXION_SEGUNDOS}s en volver. ¡Victoria para {ganador_nombre}!",
                    )
                    return True
        return False

    def unirse_sala(self, codigo: str, jugador_id: int) -> dict:
        codigo = codigo.strip().upper()
        session = db_session()
        try:
            jugador = JugadorRepository(session).obtener_por_id(jugador_id)
            if not jugador:
                raise ValueError("Jugador no encontrado.")

            finalizada_por_abandono = False
            with self._lock:
                partida = self.salas_activas.get(codigo)
                if not partida:
                    raise ValueError("Sala no encontrada o ya finalizada.")
                finalizada_por_abandono = self._verificar_abandono_partida_bloqueada(partida)
                if partida.estado.nombre == "FINALIZADO":
                    if finalizada_por_abandono:
                        pass
                    else:
                        raise ValueError("Esta partida ya finalizó y no admite nuevos ingresos.")
                else:
                    partida.unirse(jugador.id, jugador.username)
                    estado_actual = partida.estado.nombre
                    vista = partida.serializar_vista(jugador.id)

            if finalizada_por_abandono:
                self._registrar_victoria_y_recompensa(partida)
                raise ValueError("El tiempo de reconexión (40s) expiró o la sala quedó vacía.")

            PartidaRepository(session).actualizar_estado(codigo, estado_actual, jugador2_id=jugador.id)
            return vista
        finally:
            db_session.remove()

    def salir_sala(self, codigo: str, jugador_id: int) -> dict:
        codigo = codigo.strip().upper()
        finalizada = False
        partida_ref = None
        with self._lock:
            partida = self.salas_activas.get(codigo)
            if not partida:
                return {"mensaje": "Sala ya no activa."}
            partida.marcar_salida(jugador_id)
            finalizada = self._verificar_abandono_partida_bloqueada(partida)
            partida_ref = partida

        if finalizada and partida_ref:
            self._registrar_victoria_y_recompensa(partida_ref)
        return {"mensaje": "Salida registrada."}

    def obtener_sala_reconexion(self, jugador_id: int) -> dict | None:
        finalizadas = []
        encontrada = None
        with self._lock:
            for partida in self.salas_activas.values():
                if self._verificar_abandono_partida_bloqueada(partida):
                    finalizadas.append(partida)
                    continue
                if (
                    jugador_id in partida.jugadores
                    and partida.estado.nombre in ("DESPLIEGUE", "EN_CURSO")
                    and partida.hay_algun_jugador_en_sala()
                ):
                    restantes = partida.segundos_restantes_reconexion(jugador_id)
                    rival_id = next((pid for pid in partida.jugadores if pid != jugador_id), None)
                    encontrada = {
                        "codigo": partida.codigo,
                        "estado": partida.estado.nombre,
                        "es_copas": getattr(partida, "es_copas", False),
                        "rival": partida.jugadores.get(rival_id, "Rival") if rival_id else "Rival",
                        "segundos_restantes": restantes if restantes is not None else TIMEOUT_RECONEXION_SEGUNDOS,
                    }
                    break
        for p in finalizadas:
            self._registrar_victoria_y_recompensa(p)
        return encontrada

    # --- MODO COMPETITIVO DE COPAS ---
    def buscar_o_crear_sala_copas(self, jugador_id: int) -> dict:
        codigo_abierto = None
        vista_propia_en_espera = None
        with self._lock:
            for p in self.salas_activas.values():
                if getattr(p, "es_copas", False) and p.estado.nombre == "ESPERANDO_RIVAL":
                    if jugador_id in p.jugadores:
                        vista_propia_en_espera = p.serializar_vista(jugador_id)
                        break
                    if len(p.jugadores) == 1:
                        codigo_abierto = p.codigo
                        break

        if vista_propia_en_espera:
            return vista_propia_en_espera

        if codigo_abierto:
            return self.unirse_sala(codigo_abierto, jugador_id)

        flotas = self.listar_flotas()
        if not flotas:
            raise ValueError("No hay plantillas de flota disponibles.")
        flota_estandar = next((f for f in flotas if f["tamano_tablero"] == 8), flotas[0])
        return self.crear_sala(jugador_id, flota_estandar["id"], es_privada=False, es_copas=True)

    def obtener_datos_copas(self, jugador_id: int) -> dict:
        jugador = self.obtener_jugador(jugador_id)
        if not jugador:
            raise ValueError("Comandante no encontrado.")
        session = db_session()
        try:
            ranking = [j.to_dict() for j in JugadorRepository(session).listar_ranking_copas(limite=15)]
        finally:
            db_session.remove()

        with self._lock:
            salas_copas = [
                {
                    "codigo": p.codigo,
                    "estado": p.estado.nombre,
                    "flota": p.nombre_flota,
                    "tamano_tablero": p.tamano_tablero,
                    "jugadores": list(p.jugadores.values()),
                    "cantidad_jugadores": len(p.jugadores),
                }
                for p in self.salas_activas.values()
                if getattr(p, "es_copas", False) and p.estado.nombre != "FINALIZADO"
            ]

        return {
            "jugador": jugador,
            "liga": calcular_liga_copas(jugador["copas"]),
            "ligas": LIGAS_COPAS,
            "ranking": ranking,
            "salas_copas": salas_copas,
            "copas_victoria": COPAS_POR_VICTORIA,
            "copas_derrota": COPAS_POR_DERROTA,
        }

    def desplegar_flota(self, codigo: str, jugador_id: int, ubicaciones: list[dict] | None) -> dict:
        codigo = codigo.strip().upper()
        session = db_session()
        try:
            with self._lock:
                partida = self.salas_activas.get(codigo)
                if not partida:
                    raise ValueError("Sala no encontrada.")
                partida.desplegar(jugador_id, ubicaciones)
                estado_actual = partida.estado.nombre
                vista = partida.serializar_vista(jugador_id)

            PartidaRepository(session).actualizar_estado(codigo, estado_actual)
            return vista
        finally:
            db_session.remove()

    def ejecutar_disparo(self, codigo: str, jugador_id: int, fila: int, col: int) -> dict:
        codigo = codigo.strip().upper()
        session = db_session()
        try:
            with self._lock:
                partida = self.salas_activas.get(codigo)
                if not partida:
                    raise ValueError("Sala no encontrada.")
                resultado = partida.disparar(jugador_id, fila, col)
                estado_actual = partida.estado.nombre
                ganador_id = partida.ganador_id
                turno = partida.numero_turno
                vista = partida.serializar_vista(jugador_id)

            j_repo = JugadorRepository(session)
            p_repo = PartidaRepository(session)
            j_repo.registrar_disparo(jugador_id, resultado["resultado"] in ("IMPACTO", "HUNDIDO"))
            p_repo.registrar_movimiento(codigo, jugador_id, fila, col, resultado["resultado"], turno)

            if estado_actual == "FINALIZADO":
                self._registrar_victoria_y_recompensa(partida)
                vista = partida.serializar_vista(jugador_id)
                j_actualizado = j_repo.obtener_por_id(jugador_id)
                if j_actualizado:
                    vista["monedas_actuales"] = j_actualizado.monedas or 0
                    vista["monedas_recibidas"] = MONEDAS_POR_VICTORIA if ganador_id == jugador_id else 0

            return {"disparo": resultado, "estado_sala": vista}
        finally:
            db_session.remove()

    def obtener_estado_sala(self, codigo: str, jugador_id: int) -> dict:
        monedas_recibidas = 0
        finalizada_ahora = False
        with self._lock:
            partida = self.salas_activas.get(codigo.strip().upper())
            if not partida:
                raise ValueError("Sala no encontrada.")

            if jugador_id in partida.jugadores:
                partida.marcar_presencia(jugador_id)

            finalizada_ahora = self._verificar_abandono_partida_bloqueada(partida)

            if jugador_id in partida.jugadores and partida.estado.nombre in ("DESPLIEGUE", "EN_CURSO"):
                ahora = time.time()
                ultimo = partida.ultimo_pago_monedas.get(jugador_id)
                if ultimo is None:
                    partida.ultimo_pago_monedas[jugador_id] = ahora
                else:
                    transcurrido = ahora - ultimo
                    if transcurrido >= SEGUNDOS_POR_TICK:
                        ticks = min(int(transcurrido // SEGUNDOS_POR_TICK), 3)
                        monedas_recibidas = ticks * MONEDAS_POR_TICK
                        partida.ultimo_pago_monedas[jugador_id] = ultimo + (ticks * SEGUNDOS_POR_TICK)

            vista = partida.serializar_vista(jugador_id)

        if finalizada_ahora:
            bono = self._registrar_victoria_y_recompensa(partida)
            if bono > 0 and partida.ganador_id == jugador_id:
                monedas_recibidas += bono
            vista = partida.serializar_vista(jugador_id)

        session = db_session()
        try:
            j_repo = JugadorRepository(session)
            if monedas_recibidas > 0 and jugador_id and not finalizada_ahora:
                jugador = j_repo.sumar_monedas(jugador_id, monedas_recibidas)
            else:
                jugador = j_repo.obtener_por_id(jugador_id) if jugador_id else None

            if jugador:
                vista["monedas_actuales"] = jugador.monedas or 0
                vista["monedas_recibidas"] = monedas_recibidas
                vista["skin_barco"] = jugador.skin_barco or "clasico"
                vista["barcos_equipados"] = jugador.obtener_barcos_equipados()
                vista["efecto_bomba"] = jugador.efecto_bomba or "clasica"
            else:
                vista["monedas_actuales"] = 0
                vista["monedas_recibidas"] = 0
                vista["skin_barco"] = "clasico"
                vista["barcos_equipados"] = {
                    "destructor": "clasico",
                    "submarino": "clasico",
                    "acorazado": "clasico",
                    "portaaviones": "clasico",
                }
                vista["efecto_bomba"] = "clasica"
            return vista
        finally:
            db_session.remove()

    # --- PASE DE BATALLA Y COSMÉTICOS ---
    def obtener_pase_batalla(self, jugador_id: int) -> dict:
        jugador = self.obtener_jugador(jugador_id)
        if not jugador:
            raise ValueError("Comandante no encontrado.")
        return {
            "monedas": jugador["monedas"],
            "skin_barco": jugador["skin_barco"],
            "barcos_equipados": jugador["barcos_equipados"],
            "efecto_bomba": jugador["efecto_bomba"],
            "desbloqueados": jugador["desbloqueados"],
            "catalogo": CATALOGO_PASE_BATALLA,
            "monedas_por_tick": MONEDAS_POR_TICK,
            "segundos_por_tick": int(SEGUNDOS_POR_TICK),
        }

    def desbloquear_item_pase(self, jugador_id: int, item_id: str) -> dict:
        item = ITEMS_POR_ID.get(item_id)
        if not item:
            raise ValueError("Elemento del Pase de Batalla no válido.")
        session = db_session()
        try:
            jugador = JugadorRepository(session).desbloquear_cosmetico(
                jugador_id=jugador_id,
                item_id=item["id"],
                costo=item["costo"],
                categoria=item["categoria"],
                tipo_barco=item.get("tipo_barco"),
            )
            return {"item": item, "jugador": jugador.to_dict()}
        finally:
            db_session.remove()

    def equipar_item_pase(self, jugador_id: int, item_id: str, usar_clasico: bool = False) -> dict:
        item = ITEMS_POR_ID.get(item_id)
        if not item:
            raise ValueError("Elemento del Pase de Batalla no válido.")
        session = db_session()
        try:
            jugador = JugadorRepository(session).equipar_cosmetico(
                jugador_id=jugador_id,
                item_id=item["id"],
                categoria=item["categoria"],
                tipo_barco=item.get("tipo_barco"),
                usar_clasico=bool(usar_clasico),
            )
            return {"item": item, "jugador": jugador.to_dict()}
        finally:
            db_session.remove()

    def listar_salas_disponibles(self, solo_publicas: bool = True) -> list[dict]:
        with self._lock:
            return [
                {
                    "codigo": p.codigo,
                    "estado": p.estado.nombre,
                    "flota": p.nombre_flota,
                    "tamano_tablero": p.tamano_tablero,
                    "es_privada": getattr(p, "es_privada", False),
                    "es_copas": getattr(p, "es_copas", False),
                    "jugadores": list(p.jugadores.values()),
                    "cantidad_jugadores": len(p.jugadores),
                }
                for p in self.salas_activas.values()
                if p.estado.nombre != "FINALIZADO"
                and (not solo_publicas or not getattr(p, "es_privada", False))
            ]

    def listar_historial_jugador(self, jugador_id: int, limite: int = 20) -> list[dict]:
        session = db_session()
        try:
            j_repo = JugadorRepository(session)
            nombres = {j.id: j.username for j in j_repo.listar_todos()}
            partidas = PartidaRepository(session).listar_historial_por_jugador(jugador_id, limite=limite)
            resultado = []
            for p in partidas:
                rival_id = p.jugador2_id if p.jugador1_id == jugador_id else p.jugador1_id
                rival_nombre = nombres.get(rival_id, "Sin rival aún") if rival_id else "Esperando rival"
                if p.estado == "FINALIZADO":
                    if p.ganador_id == jugador_id:
                        desenlace = "VICTORIA"
                    elif p.ganador_id is not None:
                        desenlace = "DERROTA"
                    else:
                        desenlace = "FINALIZADA"
                else:
                    desenlace = p.estado
                resultado.append({
                    "id": p.id,
                    "codigo": p.codigo_sala,
                    "estado": p.estado,
                    "desenlace": desenlace,
                    "rival": rival_nombre,
                    "fecha": p.fecha_inicio.strftime("%d/%m/%Y %H:%M") if p.fecha_inicio else "-",
                })
            return resultado
        finally:
            db_session.remove()

    # --- SERIALIZACIÓN Y EXPORTACIÓN ASÍNCRONA ---
    def guardar_partida(self, codigo: str) -> str:
        with self._lock:
            partida = self.salas_activas.get(codigo.strip().upper())
            if not partida:
                raise ValueError("Sala no encontrada.")
            return FileManager.guardar_partida_serializada(partida)

    def reanudar_partida(self, codigo: str) -> dict:
        partida = FileManager.cargar_partida_serializada(codigo)
        with self._lock:
            self.salas_activas[partida.codigo] = partida
            primer_jugador = next(iter(partida.jugadores.keys()))
            return partida.serializar_vista(primer_jugador)

    def encolar_exportacion_csv(self) -> str:
        datos = self.listar_jugadores()
        if EN_PYTHONANYWHERE:
            ruta = FileManager.exportar_ranking_csv(datos)
            self.worker_csv.ultimo_reporte = ruta
            return f"Ranking exportado correctamente ({os.path.basename(ruta)})."
        self.cola_exportacion.put({"tipo": "EXPORTAR_RANKING", "datos": datos})
        return "Exportación CSV encolada en segundo plano."

    def verificar_inactividad_salas(self, timeout_segundos: int) -> None:
        ahora = time.time()
        finalizadas = []
        with self._lock:
            for partida in self.salas_activas.values():
                if self._verificar_abandono_partida_bloqueada(partida):
                    finalizadas.append(partida)
                    continue
                if partida.estado.nombre == "EN_CURSO" and (ahora - partida.ultima_actividad) > timeout_segundos:
                    ganador = partida.obtener_rival_id(partida.turno_actual_id)
                    partida.forzar_victoria_por_abandono(
                        ganador,
                        "⏱️ Tiempo máximo de turno excedido. Victoria asignada automáticamente.",
                    )
                    finalizadas.append(partida)
        for p in finalizadas:
            self._registrar_victoria_y_recompensa(p)


game_controller = GameController()