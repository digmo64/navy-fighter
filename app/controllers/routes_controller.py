import os
from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from app.controllers.game_controller import game_controller
from app.models.file_manager import FileManager
from app.models.cosmeticos import CATALOGO_PASE_BATALLA
from app.models.database import db_session, BASE_DIR

web_bp = Blueprint("web", __name__)
BARCOS_3D_DIR = os.path.join(BASE_DIR, "app", "views", "static", "barcos_3d")
TIPOS_BARCO_3D = ("portaaviones", "acorazado", "submarino", "destructor")


def _clasificar_glb_en_carpeta(carpeta: str, url_prefix: str, destino: dict) -> None:
    """Escanea .glb sin distinguir mayúsculas/minúsculas (compatible con Linux/PythonAnywhere)."""
    for fname in sorted(os.listdir(carpeta)):
        ruta = os.path.join(carpeta, fname)
        if not os.path.isfile(ruta) or not fname.lower().endswith(".glb"):
            continue
        stem = os.path.splitext(fname)[0].lower()
        encontrado = False
        for tipo in TIPOS_BARCO_3D:
            if tipo in stem and tipo not in destino:
                destino[tipo] = f"{url_prefix}/{fname}"
                encontrado = True
                break
        if not encontrado and "barco" in stem and "default" not in destino:
            destino["default"] = f"{url_prefix}/{fname}"


def _escanear_carpeta_glb(carpeta: str, url_prefix: str, base: dict, skins: dict) -> None:
    if not os.path.isdir(carpeta):
        return
    _clasificar_glb_en_carpeta(carpeta, url_prefix, base)

    for entry in sorted(os.listdir(carpeta)):
        ruta_skin = os.path.join(carpeta, entry)
        if not os.path.isdir(ruta_skin):
            continue
        encontrados = skins.setdefault(entry.lower(), {})
        _clasificar_glb_en_carpeta(ruta_skin, f"{url_prefix}/{entry}", encontrados)


def _escanear_modelos_3d() -> dict:
    """Detecta automáticamente los archivos .glb en app/views/static/barcos_3d/."""
    os.makedirs(BARCOS_3D_DIR, exist_ok=True)
    base: dict[str, str] = {}
    skins: dict[str, dict[str, str]] = {}

    _escanear_carpeta_glb(BARCOS_3D_DIR, "/static/barcos_3d", base, skins)

    skins_limpios = {k: v for k, v in skins.items() if v}
    return {"base": base, "skins": skins_limpios}


def _obtener_comandante_sesion() -> dict | None:
    jid = session.get("jugador_id")
    if not jid:
        return None
    jugador = game_controller.obtener_jugador(jid)
    if not jugador:
        session.pop("jugador_id", None)
    return jugador


@web_bp.app_context_processor
def inyectar_comandante():
    jid_param = request.args.get("jugador_id", type=int)
    comandante = (
        game_controller.obtener_jugador(jid_param)
        if jid_param
        else _obtener_comandante_sesion()
    )
    nav_jugar_url = f"/jugar?jugador_id={comandante['id']}" if comandante else "/"
    return {"comandante_actual": comandante, "nav_jugar_url": nav_jugar_url}


# --- VISTAS PRINCIPALES ---
@web_bp.route("/")
def inicio():
    sala_invitada = request.args.get("sala", "").strip().upper()
    return render_template("inicio.html", sala_invitada=sala_invitada)


@web_bp.route("/login")
def vista_login():
    forzar = request.args.get("forzar") == "1"
    if forzar:
        session.pop("jugador_id", None)

    next_url = request.args.get("next", "/jugar")
    sala_invitada = request.args.get("sala", "").strip().upper()
    if sala_invitada and "sala=" not in next_url:
        sep = "&" if "?" in next_url else "?"
        next_url = f"{next_url}{sep}sala={sala_invitada}"
    if not forzar and _obtener_comandante_sesion():
        return redirect(next_url)
    total_comandantes = len(game_controller.listar_jugadores())
    return render_template(
        "login.html",
        next_url=next_url,
        sala_invitada=sala_invitada,
        total_comandantes=total_comandantes,
    )


@web_bp.route("/jugar")
def lobby():
    jugador_id_param = request.args.get("jugador_id", type=int)
    comandante = (
        game_controller.obtener_jugador(jugador_id_param)
        if jugador_id_param
        else _obtener_comandante_sesion()
    )
    sala_invitada = request.args.get("sala", "").strip().upper()
    if not comandante:
        destino = url_for("web.lobby", sala=sala_invitada) if sala_invitada else url_for("web.lobby")
        return redirect(url_for("web.vista_login", next=destino))
    return render_template(
        "index.html",
        comandante=comandante,
        jugadores=game_controller.listar_jugadores(),
        flotas=game_controller.listar_flotas(),
        salas_publicas=game_controller.listar_salas_disponibles(solo_publicas=True),
        sala_reconexion=game_controller.obtener_sala_reconexion(comandante["id"]),
        historial=game_controller.listar_historial_jugador(comandante["id"]),
        guardadas=FileManager.listar_partidas_guardadas(jugador_id=comandante["id"]),
        catalogo_pase=CATALOGO_PASE_BATALLA,
    )


@web_bp.route("/opciones")
def vista_opciones():
    return render_template("opciones.html")


@web_bp.route("/copas")
def vista_copas():
    comandante = _obtener_comandante_sesion()
    if not comandante:
        return redirect(url_for("web.vista_login", next=url_for("web.vista_copas")))
    datos_copas = game_controller.obtener_datos_copas(comandante["id"])
    return render_template("copas.html", comandante=comandante, datos_copas=datos_copas)


@web_bp.route("/sala/<codigo>")
def vista_sala(codigo: str):
    comandante = _obtener_comandante_sesion()
    jugador_id = request.args.get("jugador_id", type=int) or (comandante["id"] if comandante else None)
    if not jugador_id:
        return redirect(url_for("web.vista_login", next=url_for("web.lobby", sala=codigo.upper())))
    jugador_sala = game_controller.obtener_jugador(jugador_id)
    if not jugador_sala:
        return redirect(url_for("web.vista_login", next=url_for("web.lobby")))
    return render_template(
        "sala.html",
        codigo=codigo.upper(),
        jugador_id=jugador_id,
        jugador_sala=jugador_sala,
    )


# --- API AUTENTICACIÓN DE COMANDANTES ---
@web_bp.route("/api/auth/registro", methods=["POST"])
def api_auth_registro():
    try:
        data = request.get_json(force=True)
        jugador = game_controller.registrar_comandante(
            data.get("username", ""),
            data.get("password", ""),
        )
        session["jugador_id"] = jugador["id"]
        return jsonify(jugador), 201
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/auth/login", methods=["POST"])
def api_auth_login():
    try:
        data = request.get_json(force=True)
        jugador = game_controller.iniciar_sesion_comandante(
            data.get("username", ""),
            data.get("password", ""),
        )
        session["jugador_id"] = jugador["id"]
        return jsonify(jugador)
    except ValueError as e:
        return jsonify({"error": str(e)}), 401


@web_bp.route("/api/auth/logout", methods=["POST"])
def api_auth_logout():
    session.pop("jugador_id", None)
    return jsonify({"mensaje": "Sesión cerrada correctamente."})


@web_bp.route("/api/auth/me", methods=["GET"])
def api_auth_me():
    comandante = _obtener_comandante_sesion()
    if not comandante:
        return jsonify({"error": "No autenticado"}), 401
    return jsonify(comandante)


# --- API CRUD JUGADORES ---
@web_bp.route("/api/jugadores", methods=["GET", "POST"])
def api_jugadores():
    if request.method == "GET":
        return jsonify(game_controller.listar_jugadores())
    try:
        data = request.get_json(force=True)
        jugador = game_controller.crear_jugador(
            data.get("username", ""),
            password=data.get("password", ""),
        )
        return jsonify(jugador), 201
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/jugadores/<int:jugador_id>", methods=["PUT", "DELETE"])
def api_jugador_detalle(jugador_id: int):
    try:
        if request.method == "PUT":
            data = request.get_json(force=True)
            return jsonify(game_controller.actualizar_jugador(jugador_id, data.get("username", "")))
        game_controller.eliminar_jugador(jugador_id)
        if session.get("jugador_id") == jugador_id:
            session.pop("jugador_id", None)
        return jsonify({"mensaje": "Jugador eliminado"})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


# --- API CRUD FLOTAS ---
@web_bp.route("/api/flotas", methods=["GET", "POST"])
def api_flotas():
    if request.method == "GET":
        return jsonify(game_controller.listar_flotas())
    try:
        data = request.get_json(force=True)
        flota = game_controller.crear_flota(
            nombre=data.get("nombre", ""),
            descripcion=data.get("descripcion", ""),
            tamano_tablero=int(data.get("tamano_tablero", 8)),
            barcos=data.get("barcos", []),
        )
        return jsonify(flota), 201
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/flotas/<int:flota_id>", methods=["PUT", "DELETE"])
def api_flota_detalle(flota_id: int):
    try:
        if request.method == "PUT":
            data = request.get_json(force=True)
            flota = game_controller.actualizar_flota(
                flota_id=flota_id,
                nombre=data.get("nombre", ""),
                descripcion=data.get("descripcion", ""),
                tamano_tablero=int(data.get("tamano_tablero", 8)),
                barcos=data.get("barcos", []),
            )
            return jsonify(flota)
        game_controller.eliminar_flota(flota_id)
        return jsonify({"mensaje": "Plantilla eliminada"})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


# --- API MULTIJUGADOR, COPAS Y PARTIDAS ---
@web_bp.route("/api/copas/emparejar", methods=["POST"])
def api_copas_emparejar():
    comandante = _obtener_comandante_sesion()
    data = request.get_json(silent=True) or {}
    jugador_id = int(data.get("jugador_id") or (comandante["id"] if comandante else 0))
    if not jugador_id:
        return jsonify({"error": "Debes iniciar sesión para competir en Copas."}), 401
    try:
        vista = game_controller.buscar_o_crear_sala_copas(jugador_id)
        return jsonify(vista)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/salas/publicas", methods=["GET"])
def api_salas_publicas():
    return jsonify(game_controller.listar_salas_disponibles(solo_publicas=True))


@web_bp.route("/api/salas", methods=["POST"])
def api_crear_sala():
    try:
        data = request.get_json(force=True)
        jugador_id = int(data.get("jugador_id") or session.get("jugador_id"))
        es_privada = bool(data.get("es_privada", False))
        es_copas = bool(data.get("es_copas", False))
        vista = game_controller.crear_sala(
            jugador_id,
            int(data["flota_id"]),
            es_privada=es_privada,
            es_copas=es_copas,
        )
        return jsonify(vista), 201
    except (ValueError, KeyError, TypeError) as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/salas/<codigo>/unirse", methods=["POST"])
def api_unirse_sala(codigo: str):
    try:
        data = request.get_json(force=True)
        jugador_id = int(data.get("jugador_id") or session.get("jugador_id"))
        vista = game_controller.unirse_sala(codigo, jugador_id)
        return jsonify(vista)
    except (ValueError, KeyError, TypeError) as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/salas/<codigo>/salir", methods=["POST"])
def api_salir_sala(codigo: str):
    try:
        data = request.get_json(silent=True) or {}
        jugador_id = int(data.get("jugador_id") or request.args.get("jugador_id", type=int) or session.get("jugador_id"))
        return jsonify(game_controller.salir_sala(codigo, jugador_id))
    except (ValueError, KeyError, TypeError) as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/salas/<codigo>/estado", methods=["GET"])
def api_estado_sala(codigo: str):
    try:
        jugador_id = request.args.get("jugador_id", type=int) or session.get("jugador_id")
        return jsonify(game_controller.obtener_estado_sala(codigo, jugador_id))
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


@web_bp.route("/api/salas/<codigo>/desplegar", methods=["POST"])
def api_desplegar(codigo: str):
    try:
        data = request.get_json(force=True)
        jugador_id = int(data.get("jugador_id") or session.get("jugador_id"))
        vista = game_controller.desplegar_flota(codigo, jugador_id, data.get("ubicaciones"))
        return jsonify(vista)
    except (ValueError, KeyError, TypeError) as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/salas/<codigo>/disparar", methods=["POST"])
def api_disparar(codigo: str):
    try:
        data = request.get_json(force=True)
        jugador_id = int(data.get("jugador_id") or session.get("jugador_id"))
        resp = game_controller.ejecutar_disparo(codigo, jugador_id, int(data["fila"]), int(data["col"]))
        return jsonify(resp)
    except (ValueError, KeyError, TypeError) as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/salas/<codigo>/guardar", methods=["POST"])
def api_guardar_partida(codigo: str):
    try:
        ruta = game_controller.guardar_partida(codigo)
        return jsonify({"mensaje": f"Partida serializada en {ruta}"})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/salas/<codigo>/reanudar", methods=["POST"])
def api_reanudar_partida(codigo: str):
    try:
        vista = game_controller.reanudar_partida(codigo)
        return jsonify(vista)
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 404


@web_bp.route("/api/pase-batalla", methods=["GET"])
def api_pase_batalla():
    jugador_id = request.args.get("jugador_id", type=int) or session.get("jugador_id")
    if not jugador_id:
        return jsonify({"error": "Debes iniciar sesión."}), 401
    try:
        return jsonify(game_controller.obtener_pase_batalla(int(jugador_id)))
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


@web_bp.route("/api/pase-batalla/desbloquear", methods=["POST"])
def api_desbloquear_pase():
    data = request.get_json(force=True)
    jugador_id = data.get("jugador_id") or session.get("jugador_id")
    if not jugador_id:
        return jsonify({"error": "Debes iniciar sesión."}), 401
    try:
        resp = game_controller.desbloquear_item_pase(int(jugador_id), data.get("item_id", ""))
        return jsonify(resp)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/pase-batalla/equipar", methods=["POST"])
def api_equipar_pase():
    data = request.get_json(force=True)
    jugador_id = data.get("jugador_id") or session.get("jugador_id")
    if not jugador_id:
        return jsonify({"error": "Debes iniciar sesión."}), 401
    try:
        resp = game_controller.equipar_item_pase(
            int(jugador_id),
            data.get("item_id", ""),
            usar_clasico=bool(data.get("usar_clasico", False)),
        )
        return jsonify(resp)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@web_bp.route("/api/exportar-csv", methods=["POST"])
def api_exportar_csv():
    msg = game_controller.encolar_exportacion_csv()
    return jsonify({"mensaje": msg, "ultimo_archivo": game_controller.worker_csv.ultimo_reporte})


@web_bp.route("/api/modelos-3d", methods=["GET"])
def api_modelos_3d():
    return jsonify(_escanear_modelos_3d())


@web_bp.route("/api/health", methods=["GET"])
def api_health():
    return jsonify({"status": "ok", "service": "navy-fighter"})


@web_bp.route("/api/historial", methods=["GET"])
def api_historial():
    comandante = _obtener_comandante_sesion()
    if not comandante:
        return jsonify({"error": "Debes iniciar sesión para ver tu historial de partidas."}), 401
    return jsonify(game_controller.listar_historial_jugador(comandante["id"]))