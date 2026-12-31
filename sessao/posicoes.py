"""Posições de janelas flutuantes e grupos de aplicativos do Gurim Desktop."""
import json
import os
import tempfile
import time
from pathlib import Path

from gi.repository import Gio, GLib


def arquivo():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "gurim-desktop/posicoes.json"


def ler():
    try:
        d = json.loads(arquivo().read_text())
        if isinstance(d, dict) and all(isinstance(d.get(k), dict) for k in ("apps", "grupos")):
            return d
    except (OSError, ValueError):
        pass
    return {"apps": {}, "grupos": {}}


def gravar(d):
    destino = arquivo()
    destino.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=destino.parent, delete=False) as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(f.name, destino)


def normal(j):
    return j.get("app_id") and j.get("floating") and not any(j.get(k) for k in (
        "parent", "minimized", "maximized", "maximized_to_edges", "fullscreen", "scratchpad", "pinned"))


def registrar(j, telas, desktop=""):
    area = next(t["usable_area"] for t in telas if t["name"] == j["output"])
    return {"app": j["app_id"], "desktop": desktop, "x": j["x"] - area["x"], "y": j["y"] - area["y"]}


def mover(acao, j, pos):
    if not normal(j) or not isinstance(pos, dict) or pos.get("app") != j["app_id"]:
        return False
    if any(type(pos.get(k)) is not int or abs(pos[k]) > 100000 for k in ("x", "y")):
        return False
    return acao("window-move-to", window=j["id"], anchor="top_left", x=pos["x"], y=pos["y"]) is not None


class Aberturas:
    """Só posiciona uma vez. Arrastar depois e mudar para Tile continuam livres."""
    def __init__(self, acao):
        self.acao = acao
        self.vistas = None

    def atualizar(self, janelas, areas):
        ids = {j["id"] for j in janelas}
        novas = ids - self.vistas if self.vistas is not None else set()
        self.vistas = ids
        if not novas:
            return
        tradicionais = {a["id"] for a in areas if a.get("layout") == "stacking"}
        salvas = ler()["apps"]
        for j in janelas:
            if j["id"] in novas and normal(j) and j["workspace"] in tradicionais:
                mover(self.acao, j, salvas.get(j["app_id"]))


def atalho(j, apps):
    nome = j["app_id"].casefold().removesuffix(".desktop")
    for app in apps:
        ident = app.get_id() or ""
        if nome in (ident.casefold().removesuffix(".desktop"), (app.get_startup_wm_class() or "").casefold(),
                    os.path.basename(app.get_executable() or "").casefold()):
            return ident
    return ""


def abrir_grupo(grupo, ler_janelas, acao, resultado):
    """Reaproveita janelas existentes e espera as novas sem bloquear o painel."""
    pendentes, falhas = {}, []
    abertas = ler_janelas()
    for pos in grupo:
        if not isinstance(pos, dict) or not isinstance(pos.get("app"), str) or not pos["app"]:
            continue
        nome = pos["app"]
        janela = next((j for j in abertas if normal(j) and j["app_id"] == nome), None)
        if janela:
            if mover(acao, janela, pos):
                acao("window-focus", window=janela["id"])
            else:
                falhas.append(nome)
            continue
        desktop = pos.get("desktop", "")
        app = Gio.DesktopAppInfo.new(desktop) if isinstance(desktop, str) and desktop.endswith(".desktop") and "/" not in desktop else None
        try:
            if not app or not app.launch([], None):
                falhas.append(nome)
            else:
                pendentes[nome] = pos
        except GLib.Error:
            falhas.append(nome)
    limite = time.monotonic() + 15

    def conferir():
        for j in ler_janelas():
            nome = j.get("app_id")
            if nome in pendentes and normal(j) and mover(acao, j, pendentes[nome]):
                del pendentes[nome]
        if pendentes and time.monotonic() < limite:
            return True
        resultado(falhas + list(pendentes))
        return False

    GLib.timeout_add(250, conferir)
