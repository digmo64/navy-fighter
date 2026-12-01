import os
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "navy_fighter.db").replace("\\", "/")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)

SessionFactory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
db_session = scoped_session(SessionFactory)
Base = declarative_base()


def _migrar_esquema_jugadores() -> None:
    """Agrega columnas nuevas de forma segura si ya existe una BD previa."""
    inspector = inspect(engine)
    if "jugadores" not in inspector.get_table_names():
        return
    columnas = {col["name"] for col in inspector.get_columns("jugadores")}
    with engine.begin() as conn:
        if "password_hash" not in columnas:
            conn.execute(text("ALTER TABLE jugadores ADD COLUMN password_hash VARCHAR(255) NOT NULL DEFAULT ''"))
        if "copas" not in columnas:
            conn.execute(text("ALTER TABLE jugadores ADD COLUMN copas INTEGER NOT NULL DEFAULT 0"))
        if "monedas" not in columnas:
            conn.execute(text("ALTER TABLE jugadores ADD COLUMN monedas INTEGER NOT NULL DEFAULT 0"))
        if "skin_barco" not in columnas:
            conn.execute(text("ALTER TABLE jugadores ADD COLUMN skin_barco VARCHAR(40) NOT NULL DEFAULT 'clasico'"))
        if "efecto_bomba" not in columnas:
            conn.execute(text("ALTER TABLE jugadores ADD COLUMN efecto_bomba VARCHAR(40) NOT NULL DEFAULT 'clasica'"))
        if "desbloqueados_json" not in columnas:
            conn.execute(
                text(
                    "ALTER TABLE jugadores ADD COLUMN desbloqueados_json TEXT NOT NULL DEFAULT '[\"clasica\"]'"
                )
            )
        if "barcos_equipados_json" not in columnas:
            conn.execute(
                text(
                    "ALTER TABLE jugadores ADD COLUMN barcos_equipados_json TEXT NOT NULL DEFAULT '{}'"
                )
            )


def init_db() -> None:
    from app.models import db_models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    _migrar_esquema_jugadores()