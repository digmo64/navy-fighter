# Navy Fighter 3D

Aplicación web multijugador de estrategia naval por turnos desarrollada en **Python** y **Flask** bajo una arquitectura modular **MVC** (`models`, `controllers`, `views`). Integra combate naval 3D (`Three.js` y modelos `.glb`), sistema competitivo de **Copas** con divisiones, **Pase de Batalla** con desbloqueables persistentes, panel de **Opciones**, motor de audio procedimental con **Web Audio API**, persistencia relacional en **SQLite**, serialización de partidas y procesamiento concurrente en segundo plano.

---

## Problema

Las implementaciones básicas de juegos de estrategia naval por turnos suelen ejecutarse únicamente en memoria local, sin separación clara de responsabilidades, sin soporte multijugador en red, sin progresión competitiva ni persistencia real. Esto impide que dos jugadores compitan desde dispositivos distintos, reanuden partidas interrumpidas, conserven personalizaciones estéticas o mantengan un historial y ranking verificables.

## Objetivo General

Desarrollar una aplicación web multijugador de estrategia naval en 3D con Python y Flask que permita gestionar salas en red local o internet, incorporando arquitectura MVC, sistema clasificatorio de Copas, Pase de Batalla, configuración persistente, audio dinámico, base de datos relacional, serialización de estados y ejecución concurrente.

---

## Funcionalidades Principales

- **Multijugador por turnos (LAN e Internet):** Creación de salas públicas y privadas mediante códigos únicos de 4 caracteres, enlaces de invitación, reconexión ante desconexiones temporales y sincronización asíncrona entre jugadores.
- **Arena de Copas y Ligas (`/copas`):** Emparejamiento rápido clasificatorio, divisiones competitivas (`Grumete de Puerto` hasta `Gran Almirante`), barra de progreso de liga, salas de Copas activas y tabla de clasificación por trofeos (`+30` por victoria y `-15` por derrota).
- **Pase de Batalla y Modelos 3D:** Economía de monedas ganadas en partida y por victoria para desbloquear y equipar apariencias especiales barco por barco (`Destructor`, `Submarino`, `Acorazado`, `Portaaviones`), modelos 3D `.glb` y efectos visuales de caída de proyectiles.
- **Despliegue táctico de flota:** Posicionamiento manual (horizontal o vertical) o automático en tableros de distintos tamaños (`5x5` a `12x12`) con validación de límites y colisiones.
- **Panel de Opciones (`/opciones`):** Configuración guardada en `localStorage` para música de fondo, volumen de efectos (`SFX`), pulso de sonar, calidad de renderizado 3D, vibración de cámara, animaciones de bomba y coordenadas.
- **Música y efectos con Web Audio API (`audio.js`):** Música atmosférica para menús y ritmo táctico para combate, además de efectos generados en tiempo real para disparos, explosiones de impacto, hundimientos con sirena, chapuzones de agua al fallar, sonar, victoria y derrota.
- **Gestión CRUD completa:** Administración de comandantes (registro, inicio de sesión, cierre de sesión, cambio de nombre) y plantillas de flota personalizadas en SQLite.
- **Persistencia, serialización y concurrencia:** Registro de partidas y movimientos en base de datos, guardado/reanudación en `.pkl` y `.json`, exportación de rankings a `.csv` mediante `threading` y `queue`, y monitoreo de inactividad y desconexiones.

---

## Tecnologías Utilizadas

- **Lenguaje:** Python 3.10+
- **Framework Web:** Flask 3.0.3
- **ORM y Base de Datos:** SQLAlchemy 2.0.36 + SQLite (`flota_tactica.db`)
- **Frontend 3D y UI:** HTML5, CSS3, JavaScript (`Fetch API`, `Three.js`, `<model-viewer>`, **Web Audio API**) y plantillas Jinja2
- **Concurrencia y Serialización:** Módulos estándar `threading`, `queue`, `pickle`, `json` y `csv`
- **Pruebas:** `unittest`

---

## Estructura General del Repositorio

```text
navy-fighter/
├── app/
│   ├── __init__.py                  # Fábrica de la aplicación Flask y registro de rutas
│   ├── controllers/
│   │   ├── __init__.py
│   │   ├── concurrency.py           # Monitor de salas en segundo plano y worker CSV
│   │   ├── game_controller.py       # Orquestación de partidas, Copas, Pase y economía
│   │   └── routes_controller.py     # Rutas HTML y endpoints REST/JSON
│   ├── models/
│   │   ├── barcos.py                # Clases de barcos, herencia y Patrón Factory
│   │   ├── cosmeticos.py           # Catálogo del Pase de Batalla y ligas de Copas
│   │   ├── database.py              # Configuración del motor y sesiones SQLAlchemy
│   │   ├── db_models.py             # Modelos ORM (Jugador, PlantillaFlota, PartidaDB, MovimientoDB)
│   │   ├── estados.py               # Patrón State (Esperando, Despliegue, En Curso, Finalizado)
│   │   ├── file_manager.py          # Carga de flotas JSON, serialización Pickle y exportación CSV
│   │   ├── partida.py               # Entidad de sala multijugador, turnos y presencia
│   │   ├── repositories.py          # Patrón Repository para consultas y persistencia CRUD
│   │   └── tablero.py               # Cuadrícula, colocación de flota y resolución de disparos
│   └── views/
│       ├── static/
│       │   ├── barcos_3d/           # Modelos .glb (clasico, pase y bases)
│       │   ├── css/style.css        # Estilos generales, portada, emblema y vistas
│       │   ├── img/                 # Imágenes de interfaz (portada.png, logo.png, copas.png)
│       │   └── js/
│       │       ├── audio.js         # Motor Web Audio API (música menú/batalla y SFX)
│       │       ├── game.js          # Lógica cliente del tablero, despliegue y disparos
│       │       ├── models3d.js      # Renderizado 3D con Three.js y efectos de impacto
│       │       └── ui.js            # Pantalla de carga, notificaciones toast y navegación
│       └── templates/
│           ├── base.html            # Plantilla base con barra superior, logo y audio
│           ├── copas.html           # Arena competitiva de Copas y ligas
│           ├── index.html           # Lobby multijugador, Pase de Batalla, historial y modales
│           ├── inicio.html          # Pantalla inicial con portada y accesos principales
│           ├── login.html           # Inicio de sesión y registro de comandantes
│           ├── opciones.html        # Configuración de audio, gráficos 3D y asistencia
│           └── sala.html            # Sala táctica de despliegue y combate 3D
├── data/
│   ├── input/
│   │   └── flotas_default.json      # Plantillas iniciales de flotas
│   ├── output/                      # Reportes exportados en CSV
│   ├── saves/                       # Partidas serializadas (.pkl y .json)
│   └── flota_tactica.db             # Base de datos SQLite local
├── documentation/
│   ├── evidence/                    # Capturas y evidencias del proyecto
│   └── project_report.pdf           # Documentación técnica del sistema
├── tests/
│   ├── __init__.py
│   └── test_juego.py                # Pruebas unitarias y de flujo de juego
├── main.py                          # Punto de entrada de desarrollo local
├── wsgi.py                          # Punto de entrada para despliegue WSGI
├── requirements.txt                 # Dependencias del proyecto
└── README.md                        # Documentación principal del repositorio
