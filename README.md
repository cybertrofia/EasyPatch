# EasyPatch

Utilidad de escritorio para **Windows** hecha en Python (`CustomTkinter`) que permite resolver problemas frecuentes de conexión con un par de clics, sin depender de comandos en la terminal.

Pensada para usuarios con poca experiencia técnica, manteniendo un registro técnico visible para diagnóstico y un manejo seguro de la renovación de IP.

## Funciones principales

- **Limpiar caché DNS:** Ejecuta `ipconfig /flushdns` y muestra el resultado en lenguaje claro junto con la salida técnica.
- **Renovar IP de forma segura (multi-adaptador):**
  - Guarda un respaldo previo de los adaptadores activos en `%LOCALAPPDATA%\EasyPatch\ip_backup.json`.
  - Intenta renovar primero sin soltar la IP actual (`ipconfig /renew`).
  - Si no obtiene respuesta, aplica `ipconfig /release` verificando explícitamente su éxito antes de volver a renovar.
  - Como último recurso, reinicia la interfaz con `netsh` (requiere permisos de Administrador).
  - Omite adaptadores con IP estática o sin DHCP detectado, y distingue resultados **completos**, **parciales** y **errores**.
- **Restablecer Winsock:** Ejecuta `netsh winsock reset` (requiere permisos de Administrador y reinicio del equipo para aplicar cambios).
- **Interfaz clara:** Indicador de modo de permisos, ejecución en segundo plano (sin congelar la ventana) y estados visuales en verde, amarillo y rojo.

## Requisitos

- **Sistema operativo:** Windows 10 / 11
- **Para ejecutar desde código fuente:**
  - Python 3.10+
  - Dependencias en `requirements.txt` (`customtkinter`, `pillow` y `pyinstaller` si vas a compilar)

## Uso desde el ejecutable (`.exe`)

1. Descargar el paquete `.zip` desde la sección **Releases** de este repositorio y extraer en una carpeta local (no ejecutar el .exe desde dentro del .zip).
2. Abrir `EasyPatch.exe` y aceptar el aviso de **Control de cuentas de usuario (UAC)** para habilitar las acciones que requieren Administrador.
3. Si Windows SmartScreen muestra una advertencia porque el binario no cuenta con firma comercial de código, seleccionar **Más información → Ejecutar de todas formas**.

*(Opcional)* Verificar la integridad del `.zip` en PowerShell comparando su hash con el archivo `.sha256` adjunto en la Release:
```powershell
(Get-FileHash .\EasyPatch-v0.1.0-win64.zip -Algorithm SHA256).Hash.ToLower()
```
## Ejecución desde código fuente
```bash
git clone https://github.com/cybertrofia/EasyPatch
cd EasyPatch
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
## Compilar el `.exe` con PyInstaller

Desde la carpeta raíz del proyecto en Windows:
```powershell
pyinstaller --onefile --noconsole --clean --uac-admin --collect-all customtkinter --name "EasyPatch" --icon "assets\EasyPatch.ico" --add-data "assets;assets" app.py
```
## Estructura del proyecto
```text
EasyPatch/
├── app.py              # Interfaz gráfica (CustomTkinter) e hilos de ejecución
├── network_tools.py    # Lógica de comandos de red (ipconfig / netsh) y backup
├── assets/
│   ├── EasyPatch.ico   # Ícono del ejecutable y la ventana
│   ├── icono.png       # Logo del encabezado
│   ├── fondo.png       # Fondo de la aplicación
│   └── logo.png        # Imagen adicional del proyecto
├── requirements.txt
├── SECURITY.md
└── LICENSE
```
## Seguridad y transparencia

- Los comandos de sistema se ejecutan mediante `subprocess.run` con listas de argumentos (sin `shell=True`) y con `timeout`.
- Los binarios compilados con PyInstaller (`--onefile` + `--uac-admin`) que invocan utilidades de red como `netsh` suelen generar **falsos positivos** en algunos antivirus. Siempre podés revisar el código y compilar tu propio `.exe` desde fuente.
- Para reportar vulnerabilidades en privado, revisá `SECURITY.md`.

## Limitaciones conocidas

- Exclusivo para **Windows** (`ipconfig` / `netsh`).
- Si el servidor DHCP del router o ISP no responde, la app no puede asignar una IP válida; en ese caso conserva el respaldo y muestra el error para facilitar el diagnóstico.

## Licencia

Distribuido bajo la licencia [MIT](LICENSE). Copyright (c) 2026 Camilo Piñero Chiappe (cybertrofia).