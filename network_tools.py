# pyright: reportUnreachable=false
import ctypes 
import os
import subprocess
from dataclasses import asdict, dataclass
import json
import re
import time
from pathlib import Path
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) # No mostrar la terminal
LOCAL_APP_DATA = os.environ.get("LOCALAPPDATA")
USER_PROFILE = os.environ.get("USERPROFILE")
LOCAL_BASE = (
    Path(LOCAL_APP_DATA)
    if LOCAL_APP_DATA
    else (
        Path(USER_PROFILE) / "AppData" / "Local"
        if USER_PROFILE
        else Path.home() / "AppData" / "Local"
    )
)
BACKUP_PATH: Path = LOCAL_BASE / "EasyPatch" / "ip_backup.json"
_ultimo_backup_ok: bool = False
IGNORAR_ADAPTADORES: tuple[str, ...] = ("isatap", "teredo", "loopback", "6to4")
@dataclass
class AdaptadorSnapshot:
    nombre: str
    ipv4: str | None = None
    dhcp_habilitado: bool = True
    dhcp_detectado: bool = False
    gateway: str | None = None
def admin_check() -> bool: # Verifica permisos
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return False
    try:
        return bool(windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False
def _ejecutar_comando(comando: list[str], timeout: int = 20) -> tuple[bool, str]: # Operador CMD, devuelve resultado y log
    try:
        resultado = subprocess.run(
            comando,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=NO_WINDOW,
            encoding="cp850",
            errors="replace",
        )
        salida = (resultado.stdout + "\n" + resultado.stderr).strip()
        return resultado.returncode == 0, salida
    except subprocess.TimeoutExpired:
        return False, f"El comando superó el tiempo límite ({timeout}s)."
    except FileNotFoundError:
        return False, f"No se encontró el ejecutable '{comando[0]}'."
    except OSError as error:
        return False, f"No se pudo ejecutar '{comando[0]}': {error}"
def flush_dns() -> tuple[bool, str, str]: #comando flushdns
    ok, salida = _ejecutar_comando(["ipconfig", "/flushdns"])
    if ok:
        return True, "Caché DNS limpiada correctamente.", salida
    return False, "No se pudo limpiar la caché DNS.", salida
def resetear_winsock() -> tuple[bool, str, str]:
    if not admin_check():
        return (
            False,
            "Permisos insuficientes para 'netsh winsock reset'.",
            "Esta acción requiere ejecutar el programa como Administrador.",
        )
    ok, salida = _ejecutar_comando(["netsh", "winsock", "reset"])
    if ok:
        return True, "Winsock restablecido. Reiniciá la PC para aplicar los cambios.", salida
    return False, "No se pudo restablecer Winsock.", salida
def _normalizar_nombre_adaptador(nombre: str) -> str:
    nombre = nombre.strip()
    prefijos = (
        r"^ethernet adapter\s+",
        r"^wireless lan adapter\s+",
        r"^adaptador de ethernet\s+",
        r"^adaptador lan inalámbrico\s+",
        r"^adaptador de lan inalámbrica\s+",
        r"^adaptador local\s+",
    )
    for prefijo in prefijos:
        nombre = re.sub(prefijo, "", nombre, flags=re.IGNORECASE)
    return nombre.strip()
def _parsear_adaptadores_ipconfig(salida: str) -> list[AdaptadorSnapshot]:
    adaptadores: list[AdaptadorSnapshot] = []
    actual: AdaptadorSnapshot | None = None
    dhcp_visto: bool = False
    for linea in salida.splitlines():
        if not linea.strip():
            continue
        linea_limpia = linea.strip()
        if linea_limpia.endswith(":"):
            encabezado_low = linea_limpia.lower()
            if any(
                texto in encabezado_low
                for texto in ("windows ip configuration", "configuración ip de windows")
            ):
                actual = None
                continue
            if (
                "adapter" in encabezado_low
                or "adaptador" in encabezado_low
                or "conexión de área local" in encabezado_low
            ):
                nombre = _normalizar_nombre_adaptador(linea_limpia[:-1])
                if not nombre:
                    actual = None
                    continue
                actual = AdaptadorSnapshot(nombre=nombre)
                adaptadores.append(actual)
                dhcp_visto = False
                continue
        if actual is None or ":" not in linea:
            continue
        clave, valor = [p.strip() for p in linea.split(":", 1)]
        clave_low = clave.lower()
        valor_low = valor.lower()
        if "dhcp" in clave_low and ("habilitado" in clave_low or "enabled" in clave_low):
            actual.dhcp_habilitado = any(
                k in valor_low for k in ("sí", "si", "yes", "enabled")
            )
            actual.dhcp_detectado = True
            dhcp_visto = True
        if "ipv4" in clave_low:
            match_ip: re.Match[str] | None = re.search(r"(\d+\.\d+\.\d+\.\d+)", valor)
            if match_ip is not None:
                ip = match_ip.group(1)
                actual.ipv4 = None if ip.startswith("169.254.") else ip
        if "puerta de enlace" in clave_low or "default gateway" in clave_low:
            match_gw: re.Match[str] | None = re.search(r"(\d+\.\d+\.\d+\.\d+)", valor)
            if match_gw is not None:
                actual.gateway = match_gw.group(1)
        if not dhcp_visto and (
            "autoconfiguration" in clave_low
            or "autoconfiguración" in clave_low
        ):
            actual.dhcp_habilitado = True
            actual.dhcp_detectado = True
    filtrados: list[AdaptadorSnapshot] = []
    for snap in adaptadores:
        nombre_low = snap.nombre.lower()
        if any(tag in nombre_low for tag in IGNORAR_ADAPTADORES):
            continue
        if not snap.ipv4 and not snap.gateway:
            continue
        if snap.ipv4 or snap.gateway or snap.dhcp_detectado:
            filtrados.append(snap)
    return filtrados
def guardar_backup_ips(ruta_backup: Path = BACKUP_PATH) -> list[AdaptadorSnapshot]:
    global _ultimo_backup_ok
    ok, salida = _ejecutar_comando(["ipconfig", "/all"], timeout=20)
    if not ok:
        _ultimo_backup_ok = False
        return []
    snapshots: list[AdaptadorSnapshot] = _parsear_adaptadores_ipconfig(salida)
    payload: list[dict[str, str | bool | None]] = [
        asdict(snapshot) for snapshot in snapshots
    ]
    try:
        ruta_backup.parent.mkdir(parents=True, exist_ok=True)
        ruta_backup.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except OSError:
        # Conservamos los datos obtenidos aunque el archivo no pueda escribirse;
        # el flujo principal informa si el respaldo existe al finalizar.
        _ultimo_backup_ok = False
        return snapshots
    _ultimo_backup_ok = True
    return snapshots
def _leer_snapshots_actuales() -> list[AdaptadorSnapshot]:
    ok, salida = _ejecutar_comando(["ipconfig", "/all"], timeout=20)
    if not ok:
        return []
    return _parsear_adaptadores_ipconfig(salida)
def _estado_backup(ruta_backup: Path) -> str:
    if _ultimo_backup_ok and ruta_backup.is_file():
        return f"Backup guardado en {ruta_backup.name}"
    return f"No se pudo guardar el backup en {ruta_backup.name}"
def _mensaje_error_renew(salida: str) -> bool:
    salida_low = salida.lower()
    patrones = (
        r"\berror\b",
        r"\bfailed\b",
        r"\bunable\b",
        r"\bfalla\b",
        r"\bfalle\b",
        r"\bfallo\b",
        r"\bfallo\b",
        r"\bfalló\b",
        r"\bno se pudo\b",
        r"\bno fue posible\b",
        r"\bno se encuentra\b",
        r"\bnot found\b",
    )
    return any(re.search(patron, salida_low) is not None for patron in patrones)
def _buscar_ipv4_adaptador(
    nombre: str,
    snapshots: list[AdaptadorSnapshot],
) -> str | None:
    for snap in snapshots:
        if snap.nombre.lower() == nombre.lower():
            return snap.ipv4
    nombre_corto = _normalizar_nombre_adaptador(nombre)
    for snap in snapshots:
        if snap.nombre.lower() == nombre_corto.lower():
            return snap.ipv4
    return None
def _obtener_ipv4_adaptador(
    nombre: str,
    ruta_backup: Path = BACKUP_PATH,
    snapshots: list[AdaptadorSnapshot] | None = None,
) -> str | None:
    _ = ruta_backup
    if snapshots is not None:
        return _buscar_ipv4_adaptador(nombre, snapshots)
    ok, salida = _ejecutar_comando(["ipconfig", "/all"], timeout=20)
    if not ok:
        return None
    actuales = _parsear_adaptadores_ipconfig(salida)
    return _buscar_ipv4_adaptador(nombre, actuales)
def _alternar_adaptador(nombre: str) -> tuple[bool, str]:
    if not admin_check():
        return False, "Sin permisos de Administrador para reiniciar el adaptador."
    nombre_normalizado = _normalizar_nombre_adaptador(nombre)
    ok_off, out_off = _ejecutar_comando(
        ["netsh", "interface", "set", "interface", f"name={nombre_normalizado}", "admin=disable"],
        timeout=15,
    )
    if not ok_off:
        return False, f"[DISABLE] {out_off}\n[ENABLE] omitido: el adaptador no se pudo deshabilitar."
    time.sleep(2.0)
    ok_on, out_on = _ejecutar_comando(
        ["netsh", "interface", "set", "interface", f"name={nombre_normalizado}", "admin=enable"],
        timeout=20,
    )
    time.sleep(2.0)
    log = f"[DISABLE] {out_off}\n[ENABLE] {out_on}"
    return (ok_off and ok_on), log
def renovar_ips_segura(ruta_backup: Path = BACKUP_PATH) -> tuple[bool, str, str]:
    snapshots: list[AdaptadorSnapshot] = guardar_backup_ips(ruta_backup)
    if not snapshots:
        return False, "No se pudo leer ni respaldar la configuración de red.", ""
    exitos: list[str] = []
    fallos: list[str] = []
    logs: list[str] = []
    renovados: int = 0
    omitidos: int = 0
    for snap in snapshots:
        nombre: str = snap.nombre
        ip_previa: str = snap.ipv4 or "sin IP"
        if not snap.dhcp_detectado or not snap.dhcp_habilitado:
            omitidos += 1
            logs.append(
                f"[{nombre}] Omitido: IP estática o DHCP no detectado ({ip_previa})."
            )
            continue
        # 1) Intento sin soltar la IP actual (evita dejar al cliente en 0.0.0.0)
        nombre_comando = _normalizar_nombre_adaptador(nombre)
        ok_ren, out_ren = _ejecutar_comando(
            ["ipconfig", "/renew", nombre_comando],
            timeout=25,
        )
        actuales = _leer_snapshots_actuales()
        ip_post_ren: str | None = _obtener_ipv4_adaptador(
            nombre,
            ruta_backup,
            actuales,
        )
        if ok_ren and not _mensaje_error_renew(out_ren) and ip_post_ren:
            renovados += 1
            exitos.append(f"{nombre} -> {ip_post_ren}")
            logs.append(f"[{nombre}] RENEW OK\n{out_ren}")
            continue
        # 2) Fallback controlado: release explícito + chequeo estricto de ok_rel
        ok_rel, out_rel = _ejecutar_comando(
            ["ipconfig", "/release", nombre_comando],
            timeout=20,
        )
        if not ok_rel:
            fallos.append(f"{nombre}: falló release (se conservó {ip_previa})")
            logs.append(f"[{nombre}] RELEASE FALLÓ (abortado antes de renew)\n{out_rel}")
            continue
        time.sleep(1.5)
        ok_ren2: bool = False
        out_ren2: str = ""
        ok_ren2, out_ren2 = _ejecutar_comando(
            ["ipconfig", "/renew", nombre_comando],
            timeout=35,
        )
        actuales = _leer_snapshots_actuales()
        ip_post_rel_ren: str | None = _obtener_ipv4_adaptador(
            nombre,
            ruta_backup,
            actuales,
        )
        if (
            ok_ren2
            and not _mensaje_error_renew(out_ren2)
            and ip_post_rel_ren
        ):
            renovados += 1
            exitos.append(f"{nombre} -> {ip_post_rel_ren} (recuperada)")
            logs.append(f"[{nombre}] RELEASE + RENEW OK\n{out_rel}\n{out_ren2}")
            continue
        # 3) Último recurso: ciclar interfaz para forzar nuevo ciclo DHCP
        ok_toggle: bool = False
        out_toggle: str = ""
        ok_ren3: bool = False
        out_ren3: str = ""
        ok_toggle, out_toggle = _alternar_adaptador(nombre)
        ip_final: str | None = None
        if ok_toggle:
            ok_ren3, out_ren3 = _ejecutar_comando(
                ["ipconfig", "/renew", nombre_comando],
                timeout=35,
            )
            actuales = _leer_snapshots_actuales()
            ip_final = _obtener_ipv4_adaptador(
                nombre,
                ruta_backup,
                actuales,
            )
        if (
            ok_toggle
            and ok_ren3
            and not _mensaje_error_renew(out_ren3)
            and ip_final
        ):
            renovados += 1
            exitos.append(f"{nombre} -> {ip_final} (tras reset de interfaz)")
            logs.append(f"[{nombre}] TOGGLE + RENEW OK\n{out_toggle}\n{out_ren3}")
            continue
        fallos.append(
            f"{nombre}: sin respuesta DHCP tras release (backup previo: {ip_previa})"
        )
        logs.append(
            f"[{nombre}] FALLA DE SERVICIO DHCP\n"
            f"Backup: {ip_previa}\n"
            f"RENEW: {out_ren}\n"
            f"RELEASE: {out_rel}\n"
            f"RENEW2: {out_ren2}\n"
            f"TOGGLE: {out_toggle}\n"
            f"RENEW3: {out_ren3}"
        )
    log_completo: str = "\n\n".join(logs)
    if renovados > 0 and not fallos:
        return True, f"Renovación completa: {', '.join(exitos)}.", log_completo
    if renovados > 0 and fallos:
        return (
            False,
            f"Parcial — OK: {', '.join(exitos)} | Fallos: {'; '.join(fallos)}.",
            log_completo,
        )
    if omitidos > 0 and not fallos:
        return (
            False,
            "No se renovaron adaptadores: solo se encontraron configuraciones "
            f"estáticas o sin DHCP detectado. {_estado_backup(ruta_backup)}.",
            log_completo,
        )
    return (
        False,
        f"Error DHCP: no se pudo renovar ningún adaptador ({'; '.join(fallos)}). "
        f"{_estado_backup(ruta_backup)}.",
        log_completo,
    )