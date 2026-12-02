"""Catálogo del Pase de Batalla: 1 flota especial desbloqueable barco por barco + efectos de caída de bomba + Ligas de Copas."""

CATALOGO_PASE_BATALLA = [
    {
        "id": "clasica",
        "nivel": 0,
        "categoria": "bomba",
        "tipo_barco": None,
        "nombre": "Proyectil Naval Clásico",
        "descripcion": "Bomba naval tradicional con explosión cálida.",
        "costo": 0,
        "icono": "💣",
    },
    {
        "id": "barco_destructor",
        "nivel": 1,
        "categoria": "barco",
        "tipo_barco": "destructor",
        "tamano": 2,
        "nombre": "Destructor Élite (2 casillas)",
        "descripcion": "Apariencia especial del Pase de Batalla para tu Destructor.",
        "costo": 120,
        "icono": "🚤",
    },
    {
        "id": "bomba_plasma",
        "nivel": 2,
        "categoria": "bomba",
        "tipo_barco": None,
        "nombre": "Rayo de Plasma",
        "descripcion": "Descarga eléctrica cian-violeta que cae desde el cielo.",
        "costo": 180,
        "icono": "⚡",
    },
    {
        "id": "barco_submarino",
        "nivel": 3,
        "categoria": "barco",
        "tipo_barco": "submarino",
        "tamano": 3,
        "nombre": "Submarino Élite (3 casillas)",
        "descripcion": "Apariencia especial del Pase de Batalla para tu Submarino.",
        "costo": 280,
        "icono": "🛥️",
    },
    {
        "id": "bomba_meteorito",
        "nivel": 4,
        "categoria": "bomba",
        "tipo_barco": None,
        "nombre": "Meteorito Ígneo",
        "descripcion": "Bola de fuego volcánica con onda expansiva ardiente.",
        "costo": 360,
        "icono": "☄️",
    },
    {
        "id": "barco_acorazado",
        "nivel": 5,
        "categoria": "barco",
        "tipo_barco": "acorazado",
        "tamano": 3,
        "nombre": "Acorazado Élite (3 casillas)",
        "descripcion": "Apariencia especial del Pase de Batalla para tu Acorazado.",
        "costo": 480,
        "icono": "⛴️",
    },
    {
        "id": "bomba_hielo",
        "nivel": 6,
        "categoria": "bomba",
        "tipo_barco": None,
        "nombre": "Bomba Criogénica",
        "descripcion": "Cristal glacial descendente con estallido de escarcha.",
        "costo": 600,
        "icono": "❄️",
    },
    {
        "id": "barco_portaaviones",
        "nivel": 7,
        "categoria": "barco",
        "tipo_barco": "portaaviones",
        "tamano": 4,
        "nombre": "Portaaviones Élite (4 casillas)",
        "descripcion": "El buque insignia definitivo del Pase de Batalla.",
        "costo": 800,
        "icono": "🚢",
    },
    {
        "id": "bomba_arcoiris",
        "nivel": 8,
        "categoria": "bomba",
        "tipo_barco": None,
        "nombre": "Supernova Arcoíris",
        "descripcion": "Estrella prismática con onda supernova multicolor.",
        "costo": 950,
        "icono": "🎆",
    },
]

ITEMS_POR_ID = {item["id"]: item for item in CATALOGO_PASE_BATALLA}
DESBLOQUEADOS_DEFAULT = ["clasica"]
TIPOS_BARCO = ("destructor", "submarino", "acorazado", "portaaviones")
MONEDAS_POR_TICK = 2
SEGUNDOS_POR_TICK = 5.0
MONEDAS_POR_VICTORIA = 60
TIMEOUT_RECONEXION_SEGUNDOS = 40

COPAS_POR_VICTORIA = 30
COPAS_POR_DERROTA = -15

LIGAS_COPAS = [
    {"id": "grumete", "nombre": "Grumete de Puerto", "min": 0, "max": 99, "icono": "⚓", "color": "#94a3b8"},
    {"id": "teniente", "nombre": "Teniente de Navío", "min": 100, "max": 249, "icono": "🧭", "color": "#38bdf8"},
    {"id": "capitan", "nombre": "Capitán de Fragata", "min": 250, "max": 499, "icono": "🚢", "color": "#34d399"},
    {"id": "contralmirante", "nombre": "Contralmirante", "min": 500, "max": 899, "icono": "🎖️", "color": "#f59e0b"},
    {"id": "almirante", "nombre": "Gran Almirante", "min": 900, "max": None, "icono": "👑", "color": "#f43f5e"},
]


def calcular_liga_copas(copas: int) -> dict:
    puntos = max(0, int(copas or 0))
    actual = LIGAS_COPAS[0]
    siguiente = None
    for idx, liga in enumerate(LIGAS_COPAS):
        if liga["max"] is None or puntos <= liga["max"]:
            actual = liga
            siguiente = LIGAS_COPAS[idx + 1] if idx + 1 < len(LIGAS_COPAS) else None
            break

    if siguiente:
        rango = max(1, siguiente["min"] - actual["min"])
        progreso = min(100, int(((puntos - actual["min"]) / rango) * 100))
        faltan = max(0, siguiente["min"] - puntos)
    else:
        progreso = 100
        faltan = 0

    return {
        "actual": actual,
        "siguiente": siguiente,
        "progreso": progreso,
        "faltan": faltan,
    }