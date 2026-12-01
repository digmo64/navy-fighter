import os
from app import create_app

app = create_app()

if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "5000"))
    print("=" * 56)
    print("  NAVY FIGHTER - Servidor Multijugador Listo")
    print(f"  Local:       http://127.0.0.1:{port}")
    print(f"  Red / LAN:   http://{host}:{port}")
    print(f"  Dev Tunnel:  devtunnel host -p {port} --allow-anonymous")
    print("=" * 56)
    app.run(host=host, port=port, debug=False, threaded=True)