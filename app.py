# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false
# pyright: reportUnknownParameterType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportMissingParameterType=false
from pathlib import Path
import os
import threading
from collections.abc import Callable
import customtkinter as ctk
import network_tools as net

TipoAccion = Callable[[], tuple[bool, str, str]]

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

COLOR_VERDE = ("#1e7e34", "#2ecc71")
COLOR_AMARILLO = ("#b7791f", "#f1c40f")
COLOR_ROJO = ("#c0392b", "#e74c3c")
COLOR_NEUTRO = ("gray20", "gray80")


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
    return base_dir / "ReparadorRed" / "ip_backup.json"


class EasyPatch(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.title("EasyPatch")
        self.geometry("480x440")
        self.resizable(False, False)

        self.ruta_backup: Path = _ruta_backup_predeterminada()
        self.botones: list[ctk.CTkButton] = []
        self._cerrando: bool = False
        self.protocol("WM_DELETE_WINDOW", self._cerrar_aplicacion)

        ctk.CTkLabel(
            self,
            text="EasyPatch",
            font=ctk.CTkFont(size=28, weight="bold"),
        ).pack(pady=(18, 0))

        ctk.CTkLabel(
            self,
            text="Mejora tu Conexión",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(pady=(4, 4))

        es_admin = net.admin_check()
        admin_txt = (
            "Modo: Administrador"
            if es_admin
            else "Modo: Usuario estándar (algunas acciones requieren Admin)"
        )
        admin_color = COLOR_VERDE if es_admin else COLOR_AMARILLO
        ctk.CTkLabel(
            self,
            text=admin_txt,
            text_color=admin_color,
            font=ctk.CTkFont(size=12),
        ).pack(pady=(0, 14))

        acciones = [
            ("Limpiar caché DNS", net.flush_dns),
            ("Renovar IP de forma segura", self._renovar_ip_con_backup),
            ("Restablecer Winsock", net.resetear_winsock),
        ]

        for texto, funcion in acciones:
            btn = ctk.CTkButton(
                self,
                text=texto,
                height=38,
                width=300,
                command=lambda f=funcion, t=texto: self._ejecutar_en_hilo(t, f),
            )
            btn.pack(pady=6)
            self.botones.append(btn)

        self.lbl_estado = ctk.CTkLabel(
            self,
            text="Elegí una acción para empezar.",
            wraplength=430,
            font=ctk.CTkFont(size=13),
        )
        self.lbl_estado.pack(pady=(14, 8))

        self.txt_log = ctk.CTkTextbox(
            self,
            width=430,
            height=130,
            font=ctk.CTkFont(family="Consolas", size=11),
        )
        self.txt_log.pack(pady=(0, 16))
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