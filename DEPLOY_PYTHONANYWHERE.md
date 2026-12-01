# Despliegue de Navy Fighter en PythonAnywhere

Cuando hagas `git pull` con los cambios de tu compañero, el proyecto ya está preparado para subirlo directo a **PythonAnywhere** sin tocar código.

## Pasos rápidos en PythonAnywhere

1. **Subir la carpeta `navy-fighter`** (o clonar tu repositorio desde la consola Bash de PythonAnywhere):
   ```bash
   git clone <URL_DE_TU_REPO> navy-fighter
   cd navy-fighter
   pip install --user -r requirements.txt
   ```
   *(Si ya la subiste como carpeta/ZIP en la pestaña **Files**, abre una consola Bash en `navy-fighter` y ejecuta `pip install --user -r requirements.txt`.)*

2. **Crear la Web App:**
   - Pestaña **Web** → **Add a new web app** → **Manual configuration** → elige **Python 3.10** (o superior).

3. **Configurar el archivo WSGI** (clic en el enlace *WSGI configuration file* en la pestaña **Web**):
   Reemplaza el contenido por estas 4 líneas (cambiando `TU_USUARIO` por tu usuario de PythonAnywhere):
   ```python
   import sys
   path = '/home/TU_USUARIO/navy-fighter'
   if path not in sys.path:
       sys.path.insert(0, path)

   from wsgi import application
   ```

4. **Configurar archivos estáticos** (en la sección **Static files** de la pestaña **Web**):
   - **URL:** `/static/`
   - **Directory:** `/home/TU_USUARIO/navy-fighter/app/views/static`

5. **Pulsa el botón verde `Reload`** y abre `https://TU_USUARIO.pythonanywhere.com`.

> Todas las rutas de `data/navy_fighter.db`, `data/input/`, `data/saves/` y `data/output/` ya se resuelven de forma absoluta respecto a la carpeta del proyecto, y los hilos en segundo plano se adaptan automáticamente al entorno WSGI de PythonAnywhere.
