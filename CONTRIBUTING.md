# Contribuir a EasyPatch

¡Gracias por tu interés en mejorar **EasyPatch**! Este documento resume cómo reportar problemas y proponer cambios de forma ordenada.

## Reportar un error (Bug)

Si encontrás un fallo, abrí un **Issue** en GitHub incluyendo:

- **Versión de Windows** (por ejemplo, Windows 10 o Windows 11).
- **Modo de ejecución:** si abriste la app como **Administrador** o como **Usuario estándar**.
- **Acción que disparó el error:** Limpiar caché DNS, Renovar IP o Restablecer Winsock.
- **Resultado mostrado:** color del estado y el texto relevante del cuadro de log técnico (revisá que no incluya datos privados antes de pegarlo).

> **Importante:** Para vulnerabilidades de seguridad, **no** abras un Issue público. Seguí las indicaciones de `SECURITY.md`.

## Proponer cambios (Pull Request)

1. Hacé un **fork** del repositorio y creá una rama nueva desde `main`:
   ```bash
   git checkout -b fix/descripcion-corta
   ```
2. Realizá cambios pequeños y enfocados en un solo problema o mejora.
3. Probá la aplicación en Windows ejecutando `python app.py` desde un entorno virtual con `requirements.txt`.
4. Abrí un **Pull Request** explicando qué cambia y por qué.

## Guías básicas del código

- **Separación de responsabilidades:**
  - `app.py`: interfaz gráfica (`CustomTkinter`) e hilos de ejecución.
  - `network_tools.py`: comandos de red (`ipconfig` / `netsh`) y manejo del backup.
- **Seguridad:** los comandos del sistema deben ejecutarse con `subprocess.run` usando listas de argumentos (sin `shell=True`) y con `timeout`.
- **Rutas:** evitá rutas absolutas fijas de una máquina; usá variables de entorno como `LOCALAPPDATA` y la función `_recurso_app` para recursos en `assets/`.
- **Dependencias:** no agregues librerías nuevas sin justificar por qué son necesarias, ya que afectan el tamaño y los posibles falsos positivos del `.exe`.

## Licencia

Al contribuir a este repositorio, aceptás que tus cambios se distribuyan bajo la misma licencia [MIT](LICENSE) del proyecto.
