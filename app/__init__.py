import os
from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix
from app.models.database import init_db
from app.controllers.game_controller import game_controller
from app.controllers.routes_controller import web_bp


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder="views/templates",
        static_folder="views/static",
    )
    app.secret_key = os.environ.get("SECRET_KEY", "navy-fighter-udistrital-2026")
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    # Soporte para reverse proxy (PythonAnywhere HTTPS / Microsoft Dev Tunnels)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    init_db()
    game_controller.inicializar_datos_base()
    app.register_blueprint(web_bp)
    return app