# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false
# pyright: reportUnknownParameterType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportMissingParameterType=false
from pathlib import Path
import os
import sys
import threading
import ctypes
import tkinter as tk
from collections.abc import Callable
import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont
import network_tools as net

TipoAccion = Callable[[], tuple[bool, str, str]]

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

COLOR_VERDE = ("#1e7e34", "#2ecc71")
COLOR_AMARILLO = ("#b7791f", "#f1c40f")
COLOR_ROJO = ("#c0392b", "#e74c3c")
COLOR_NEUTRO = ("gray20", "gray80")
FONDO_ACENTO = ("#09152f", "#09152f")
FONDO_TARJETA = ("#101e3b", "#101e3b")
BORDE_TARJETA = ("#26375c", "#26375c")


def _recurso_app(nombre: str) -> Path:
    base_dir = Path(
        getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    )
    return base_dir / "assets" / nombre


def _ruta_backup_predeterminada() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base_dir = Path(local_app_data)
    else:
        user_profile = os.environ.get("USERPROFILE")
        base_dir = (
            Path(user_profile) / "AppData" / "Local"
            if user_profile
            else Path.home() / "AppData" / "Local"
        )
    return base_dir / "EasyPatch" / "ip_backup.json"

class EasyPatch(ctk.CTk):
    def __init__(self) -> None:
        if sys.platform == "win32":
            try:
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                    "cybertrofia.easypatch"
                )
            except (AttributeError, OSError):
                pass

        super().__init__()

        self.title("EasyPatch")
        self.geometry("520x620")
        self.minsize(520, 620)
        self.resizable(False, False)
        self.configure(fg_color=FONDO_ACENTO)
        icono = _recurso_app("EasyPatch.ico")
        if icono.is_file():
            try:
                self.iconbitmap(default=str(icono))
            except tk.TclError:
                pass

        icono_png = _recurso_app("icono.png")
        if icono_png.is_file():
            try:
                self._icono_tk = tk.PhotoImage(file=str(icono_png))
                self.iconphoto(False, self._icono_tk)
            except tk.TclError:
                pass

        fondo_app = _recurso_app("fondo.png")
        fondo: Image.Image | None = None

        if fondo_app.is_file():
            try:
                fondo = Image.open(fondo_app).convert("RGBA")
                fondo = fondo.resize((520, 620), Image.Resampling.LANCZOS)
            except (OSError, ValueError):
                fondo = None

        if fondo is not None:
            self.fondo_imagen = ctk.CTkImage(
                light_image=fondo,
                dark_image=fondo,
                size=(520, 620),
            )
            ctk.CTkLabel(
                self,
                image=self.fondo_imagen,
                text="",
            ).place(x=0, y=0, relwidth=1, relheight=1)

        self.ruta_backup: Path = _ruta_backup_predeterminada()
        self.botones: list[ctk.CTkButton] = []
        self._cerrando: bool = False
        self.protocol("WM_DELETE_WINDOW", self._cerrar_aplicacion)

        if fondo is not None:
            encabezado = fondo.crop((32, 28, 488, 128)).copy()
            logo_app = _recurso_app("icono.png")
            if logo_app.is_file():
                try:
                    logo = Image.open(logo_app).convert("RGBA")
                    logo.thumbnail((82, 82), Image.Resampling.LANCZOS)
                    encabezado.paste(logo, (0, 0), logo)
                except (OSError, ValueError):
                    pass

            try:
                fuente_titulo = ImageFont.truetype("segoeuib.ttf", 30)
                fuente_subtitulo = ImageFont.truetype("seguisb.ttf", 16)
            except OSError:
                fuente_titulo = ImageFont.load_default()
                fuente_subtitulo = ImageFont.load_default()

            dibujo = ImageDraw.Draw(encabezado)
            dibujo.text((96, 0), "EasyPatch", font=fuente_titulo, fill="#ffffff")
            dibujo.text((96, 40), "Mejora tu conexión", font=fuente_subtitulo, fill="#aebbd4")

            self.encabezado_imagen = ctk.CTkImage(
                light_image=encabezado,
                dark_image=encabezado,
                size=(456, 100),
            )
            ctk.CTkLabel(
                self,
                image=self.encabezado_imagen,
                text="",
                fg_color="transparent",
                corner_radius=0,
            ).place(x=32, y=28)

        contenido = ctk.CTkFrame(
            self,
            fg_color=FONDO_TARJETA,
            corner_radius=18,
            border_width=1,
            border_color=BORDE_TARJETA,
        )
        contenido.pack(fill="both", expand=True, padx=32, pady=(128, 28))

        es_admin = net.admin_check()
        admin_txt = (
            "Modo: Administrador"
            if es_admin
            else "Modo: Usuario estándar (algunas acciones requieren Admin)"
        )
        admin_color = COLOR_VERDE if es_admin else COLOR_AMARILLO
        ctk.CTkLabel(
            contenido,
            text=admin_txt,
            text_color=admin_color,
            font=ctk.CTkFont(size=12),
            fg_color=("transparent"),
            corner_radius=12,
            padx=12,
            pady=6,
        ).pack(pady=(18, 16))

        acciones = [
            ("Limpiar caché DNS", net.flush_dns),
            ("Renovar IP de forma segura", self._renovar_ip_con_backup),
            ("Restablecer Winsock", net.resetear_winsock),
        ]

        for texto, funcion in acciones:
            btn = ctk.CTkButton(
                contenido,
                text=texto,
                height=44,
                width=388,
                corner_radius=12,
                border_width=0,
                font=ctk.CTkFont(size=13, weight="bold"),
                fg_color=("gray92", "gray28"),
                hover_color=("gray84", "gray38"),
                text_color=("gray15", "gray95"),
                command=lambda f=funcion, t=texto: self._ejecutar_en_hilo(t, f),
            )
            btn.pack(pady=6)
            self.botones.append(btn)

        self.lbl_estado = ctk.CTkLabel(
            contenido,
            text="Elegí una acción para empezar.",
            wraplength=390,
            justify="left",
            anchor="w",
            font=ctk.CTkFont(size=12),
            text_color=("gray35", "gray75"),
        )
        self.lbl_estado.pack(padx=22, pady=(16, 8), fill="x")

        self.txt_log = ctk.CTkTextbox(
            contenido,
            width=400,
            height=172,
            corner_radius=12,
            border_width=1,
            border_color=BORDE_TARJETA,
            fg_color=("gray96", "gray18"),
            font=ctk.CTkFont(family="Consolas", size=11),
        )
        self.txt_log.pack(padx=22, pady=(0, 20))
        self.txt_log.configure(state="disabled")

    def _renovar_ip_con_backup(self) -> tuple[bool, str, str]:
        return net.renovar_ips_segura(self.ruta_backup)

    def _cerrar_aplicacion(self) -> None:
        self._cerrando = True
        self.destroy()

    def _set_botones_estado(self, estado: str) -> None:
        for btn in self.botones:
            btn.configure(state=estado)

    def _ejecutar_en_hilo(
        self,
        nombre_accion: str,
        funcion: TipoAccion,
    ) -> None:
        self._set_botones_estado("disabled")
        self.lbl_estado.configure(
            text=f"Ejecutando: {nombre_accion}...",
            text_color=COLOR_NEUTRO,
        )

        def tarea() -> None:
            try:
                ok, msg_amigable, salida_tecnica = funcion()
            except Exception as error:
                ok = False
                msg_amigable = f"Ocurrió un error inesperado al ejecutar {nombre_accion}."
                salida_tecnica = f"{type(error).__name__}: {error}"
            if self._cerrando:
                return
            self.after(
                0,
                lambda: self._mostrar_resultado(
                    ok,
                    msg_amigable,
                    salida_tecnica,
                ),
            )

        threading.Thread(target=tarea, daemon=True).start()

    @staticmethod
    def _clasificar_color(ok: bool, msg_amigable: str):
        if ok:
            return COLOR_VERDE
        msg_low = msg_amigable.lower()
        if "parcial" in msg_low or "solo se encontraron configuraciones estáticas" in msg_low:
            return COLOR_AMARILLO
        return COLOR_ROJO

    def _mostrar_resultado(
        self,
        ok: bool,
        msg_amigable: str,
        salida_tecnica: str,
    ) -> None:
        color = self._clasificar_color(ok, msg_amigable)
        self.lbl_estado.configure(text=msg_amigable, text_color=color)

        self.txt_log.configure(state="normal")
        self.txt_log.delete("1.0", "end")
        self.txt_log.insert("1.0", salida_tecnica or "Sin salida técnica adicional.")
        self.txt_log.configure(state="disabled")

        self._set_botones_estado("normal")


if __name__ == "__main__":
    app = EasyPatch()
    app.mainloop()