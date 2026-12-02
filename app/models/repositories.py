import json
from datetime import datetime
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from werkzeug.security import generate_password_hash, check_password_hash
from app.models.db_models import Jugador, PlantillaFlota, PartidaDB, MovimientoDB


class JugadorRepository:
    def __init__(self, session: Session):
        self.session = session

    def crear(self, username: str, password: str = "") -> Jugador:
        password_hash = generate_password_hash(password) if password else ""
        jugador = Jugador(username=username.strip(), password_hash=password_hash)
        self.session.add(jugador)
        self.session.commit()
        return jugador

    def listar_todos(self) -> list[Jugador]:
        return self.session.query(Jugador).order_by(Jugador.victorias.desc(), Jugador.id.asc()).all()

    def obtener_por_id(self, jugador_id: int) -> Jugador | None:
        return self.session.query(Jugador).filter_by(id=jugador_id).first()

    def obtener_por_username(self, username: str) -> Jugador | None:
        limpio = username.strip()
        return (
            self.session.query(Jugador)
            .filter(func.lower(Jugador.username) == limpio.lower())
            .first()
        )

    def autenticar(self, username: str, password: str) -> Jugador:
        jugador = self.obtener_por_username(username)
        if not jugador:
            raise ValueError("Comandante no encontrado. Regístrate primero.")
        if not jugador.password_hash:
            if len(password) < 4:
                raise ValueError("Establece una contraseña de al menos 4 caracteres para proteger tu cuenta.")
            jugador.password_hash = generate_password_hash(password)
            self.session.commit()
            return jugador
        if not check_password_hash(jugador.password_hash, password):
            raise ValueError("Contraseña incorrecta.")
        return jugador

    def actualizar_nombre(self, jugador_id: int, nuevo_username: str) -> Jugador:
        jugador = self.obtener_por_id(jugador_id)
        if not jugador:
            raise ValueError("Jugador no encontrado.")
        jugador.username = nuevo_username.strip()
        self.session.commit()
        return jugador

    def eliminar(self, jugador_id: int) -> None:
        jugador = self.obtener_por_id(jugador_id)
        if not jugador:
            raise ValueError("Jugador no encontrado.")
        self.session.delete(jugador)
        self.session.commit()

    def registrar_disparo(self, jugador_id: int, acierto: bool) -> None:
        jugador = self.obtener_por_id(jugador_id)
        if jugador:
            jugador.disparos_totales += 1
            if acierto:
                jugador.aciertos_totales += 1
            self.session.commit()

    def registrar_resultado_partida(self, jugador1_id: int, jugador2_id: int | None, ganador_id: int | None) -> None:
        for jid in (jugador1_id, jugador2_id):
            if jid:
                j = self.obtener_por_id(jid)
                if j:
                    j.partidas_jugadas += 1
                    if ganador_id == jid:
                        j.victorias += 1
        self.session.commit()

    def sumar_monedas(self, jugador_id: int, cantidad: int) -> Jugador | None:
        jugador = self.obtener_por_id(jugador_id)
        if not jugador:
            return None
        jugador.monedas = (jugador.monedas or 0) + int(cantidad)
        self.session.commit()
        return jugador

    def actualizar_copas(self, jugador_id: int, delta: int) -> Jugador | None:
        jugador = self.obtener_por_id(jugador_id)
        if not jugador:
            return None
        jugador.copas = max(0, (jugador.copas or 0) + int(delta))
        self.session.commit()
        return jugador

    def listar_ranking_copas(self, limite: int = 20) -> list[Jugador]:
        return (
            self.session.query(Jugador)
            .order_by(Jugador.copas.desc(), Jugador.victorias.desc(), Jugador.id.asc())
            .limit(limite)
            .all()
        )

    def desbloquear_cosmetico(
        self,
        jugador_id: int,
        item_id: str,
        costo: int,
        categoria: str,
        tipo_barco: str | None = None,
    ) -> Jugador:
        jugador = self.obtener_por_id(jugador_id)
        if not jugador:
            raise ValueError("Comandante no encontrado.")
        desbloqueados = jugador.obtener_desbloqueados()
        if item_id in desbloqueados:
            raise ValueError("Ya tienes desbloqueado este elemento del Pase de Batalla.")
        saldo = jugador.monedas or 0
        if saldo < costo:
            raise ValueError(f"Te faltan {costo - saldo} monedas para desbloquearlo.")
        jugador.monedas = saldo - costo
        desbloqueados.append(item_id)
        jugador.desbloqueados_json = json.dumps(desbloqueados, ensure_ascii=False)
        if categoria == "barco" and tipo_barco:
            equipados = jugador.obtener_barcos_equipados()
            equipados[tipo_barco] = "pase"
            jugador.barcos_equipados_json = json.dumps(equipados, ensure_ascii=False)
        elif categoria == "bomba":
            jugador.efecto_bomba = item_id
        self.session.commit()
        return jugador

    def equipar_cosmetico(
        self,
        jugador_id: int,
        item_id: str,
        categoria: str,
        tipo_barco: str | None = None,
        usar_clasico: bool = False,
    ) -> Jugador:
        jugador = self.obtener_por_id(jugador_id)
        if not jugador:
            raise ValueError("Comandante no encontrado.")
        if categoria == "barco" and tipo_barco:
            equipados = jugador.obtener_barcos_equipados()
            if usar_clasico:
                equipados[tipo_barco] = "clasico"
            else:
                if item_id not in jugador.obtener_desbloqueados():
                    raise ValueError("Primero debes desbloquear este barco en el Pase de Batalla.")
                equipados[tipo_barco] = "pase"
            jugador.barcos_equipados_json = json.dumps(equipados, ensure_ascii=False)
        elif categoria == "bomba":
            if item_id not in jugador.obtener_desbloqueados():
                raise ValueError("Primero debes desbloquear este efecto en el Pase de Batalla.")
            jugador.efecto_bomba = item_id
        self.session.commit()
        return jugador


class FlotaRepository:
    def __init__(self, session: Session):
        self.session = session

    def crear(self, nombre: str, descripcion: str, tamano_tablero: int, barcos: list[dict]) -> PlantillaFlota:
        flota = PlantillaFlota(
            nombre=nombre.strip(),
            descripcion=descripcion.strip(),
            tamano_tablero=int(tamano_tablero),
            configuracion_json=json.dumps(barcos, ensure_ascii=False),
        )
        self.session.add(flota)
        self.session.commit()
        return flota

    def listar_todas(self) -> list[PlantillaFlota]:
        return self.session.query(PlantillaFlota).order_by(PlantillaFlota.id.asc()).all()

    def obtener_por_id(self, flota_id: int) -> PlantillaFlota | None:
        return self.session.query(PlantillaFlota).filter_by(id=flota_id).first()

    def actualizar(self, flota_id: int, nombre: str, descripcion: str, tamano_tablero: int, barcos: list[dict]) -> PlantillaFlota:
        flota = self.obtener_por_id(flota_id)
        if not flota:
            raise ValueError("Plantilla de flota no encontrada.")
        flota.nombre = nombre.strip()
        flota.descripcion = descripcion.strip()
        flota.tamano_tablero = int(tamano_tablero)
        flota.configuracion_json = json.dumps(barcos, ensure_ascii=False)
        self.session.commit()
        return flota

    def eliminar(self, flota_id: int) -> None:
        flota = self.obtener_por_id(flota_id)
        if not flota:
            raise ValueError("Plantilla de flota no encontrada.")
        self.session.delete(flota)
        self.session.commit()


class PartidaRepository:
    def __init__(self, session: Session):
        self.session = session

    def crear_registro(self, codigo_sala: str, jugador1_id: int) -> PartidaDB:
        registro = PartidaDB(codigo_sala=codigo_sala, jugador1_id=jugador1_id, estado="ESPERANDO_RIVAL")
        self.session.add(registro)
        self.session.commit()
        return registro

    def obtener_por_codigo(self, codigo_sala: str) -> PartidaDB | None:
        return self.session.query(PartidaDB).filter_by(codigo_sala=codigo_sala).order_by(PartidaDB.id.desc()).first()

    def actualizar_estado(self, codigo_sala: str, estado: str, jugador2_id: int | None = None, ganador_id: int | None = None) -> None:
        registro = self.obtener_por_codigo(codigo_sala)
        if not registro:
            return
        registro.estado = estado
        if jugador2_id is not None:
            registro.jugador2_id = jugador2_id
        if ganador_id is not None:
            registro.ganador_id = ganador_id
            registro.fecha_fin = datetime.utcnow()
        self.session.commit()

    def registrar_movimiento(self, codigo_sala: str, jugador_id: int, fila: int, col: int, resultado: str, turno: int) -> None:
        registro = self.obtener_por_codigo(codigo_sala)
        if not registro:
            return
        mov = MovimientoDB(
            partida_id=registro.id,
            jugador_id=jugador_id,
            fila=fila,
            columna=col,
            resultado=resultado,
            turno_numero=turno,
        )
        self.session.add(mov)
        self.session.commit()

    def listar_historial(self, limite: int = 15) -> list[PartidaDB]:
        return self.session.query(PartidaDB).order_by(PartidaDB.id.desc()).limit(limite).all()

    def listar_historial_por_jugador(self, jugador_id: int, limite: int = 20) -> list[PartidaDB]:
        return (
            self.session.query(PartidaDB)
            .filter(or_(PartidaDB.jugador1_id == jugador_id, PartidaDB.jugador2_id == jugador_id))
            .order_by(PartidaDB.id.desc())
            .limit(limite)
            .all()
        )