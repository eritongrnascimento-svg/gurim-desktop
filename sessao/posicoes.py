"""Posições de janelas flutuantes e grupos de aplicativos do Gurim Desktop."""
import json
import math
import os
import tempfile
import time
from pathlib import Path

from gi.repository import Gio, GLib


M, T = 1 / 2, 1 / 3
# Cada lugar é (x, y, largura, altura), em partes da área útil da tela.
LAYOUTS = (
    ("metades", "Lado a lado", ((0, 0, M, 1), (M, 0, M, 1))),
    ("pilha", "Em cima e embaixo", ((0, 0, 1, M), (0, M, 1, M))),
    ("maior", "Um maior", ((0, 0, 2 * T, 1), (2 * T, 0, T, 1))),
    ("principal", "Principal e dois", ((0, 0, 2 * T, 1), (2 * T, 0, T, M), (2 * T, M, T, M))),
    ("colunas", "Três colunas", ((0, 0, T, 1), (T, 0, T, 1), (2 * T, 0, T, 1))),
    ("cantos", "Quatro cantos", ((0, 0, M, M), (M, 0, M, M), (0, M, M, M), (M, M, M, M))),
    ("seis", "Seis lugares", tuple((c * T, r * M, T, M) for r in (0, 1) for c in (0, 1, 2))),
)
MENOR = .15  # parte da tela: menos que isso não dá para usar


def area_certa(a):
    """Os quatro números de um lugar, ou None. O arquivo pode ter sido mexido à mão."""
    if not isinstance(a, (list, tuple)) or len(a) != 4 or any(type(n) not in (int, float) or not math.isfinite(n) for n in a):
        return None
    x, y, l, h = a
    if min(x, y) < -.001 or min(l, h) < .1 or x + l > 1.001 or y + h > 1.001:
        return None
    return [max(0, x), max(0, y), min(1, l), min(1, h)]


def iguais(a, b):
    return all(abs(x - y) < .002 for x, y in zip(a, b))


def arquivo():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "gurim-desktop/posicoes.json"


def ler():
    try:
        d = json.loads(arquivo().read_text())
        if isinstance(d, dict) and all(isinstance(d.get(k), dict) for k in ("apps", "grupos")):
            if not isinstance(d.get("layouts"), dict):
                d["layouts"] = {}
            return d
    except (OSError, ValueError):
        pass
    return {"apps": {}, "grupos": {}, "layouts": {}}


def gravar(d, destino=None):
    destino = destino or arquivo()
    destino.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=destino.parent, delete=False) as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(f.name, destino)


def normal(j):
    return j.get("app_id") and j.get("floating") and not any(j.get(k) for k in (
        "parent", "minimized", "maximized", "maximized_to_edges", "fullscreen", "scratchpad", "pinned"))


def comum(j):
    """Como a de cima, mas aceita maximizada e minimizada: a janela volta ao tamanho normal ao ir para o lugar."""
    return j.get("app_id") and j.get("floating") and not any(j.get(k) for k in ("parent", "fullscreen", "scratchpad", "pinned"))


def mover(acao, j, pos):
    if not normal(j) or not isinstance(pos, dict) or pos.get("app") != j["app_id"]:
        return False
    if any(type(pos.get(k)) is not int or abs(pos[k]) > 100000 for k in ("x", "y")):
        return False
    return acao("window-move-to", window=j["id"], anchor="top_left", x=pos["x"], y=pos["y"]) is not None


def encaixar(acao, ler_janelas, ler_telas, lugares, fim=None):
    """Põe cada janela no seu lugar: {id: [x, y, largura, altura]}. O programa demora a aceitar o tamanho, e só então a posição vale."""
    vez = {"n": 0, "certas": 0}
    pedidos = {i: 0 for i in lugares}

    def arrumar():
        telas, certas = ler_telas(), True
        for j in ler_janelas():
            u = next((t["usable_area"] for t in telas if t["name"] == j["output"]), None) if j["id"] in lugares else None
            if not u:
                continue
            area = lugares[j["id"]]
            x, y, l, h = (round(n * u[k]) for n, k in zip(area, ("width", "height", "width", "height")))
            # A barra de título do compositor fica fora do y e da altura que ele informa.
            barra = j["y"] - u["y"] - y if vez["n"] and abs(j["x"] - u["x"] - x) <= 1 else None
            no_lugar = barra is not None and -1 <= barra <= 60
            h -= max(0, barra) if no_lugar else 0
            # Quem tem tamanho mínimo, ou aumenta de letra em letra, nunca chega ao pedido: três tentativas bastam.
            no_tamanho = abs(j["w"] - l) <= 2 and abs(j["h"] - h) <= 2
            if not vez["n"] or (no_lugar and not no_tamanho and vez["n"] % 2 == 0 and pedidos[j["id"]] < 4):
                pedidos[j["id"]] += 1
                certas = False
                if acao("window-focus", window=j["id"]) is not None:  # o tamanho só se muda na janela em uso
                    acao("window-set-primary-extent", fraction=min(1, l / u["width"]))
                    acao("window-set-secondary-extent", fraction=min(1, h / u["height"]))
            if not no_lugar:
                certas = False
                acao("window-move-to", window=j["id"], anchor="top_left", x=x, y=y)
        vez["n"] += 1
        vez["certas"] = vez["certas"] + 1 if certas else 0
        if vez["certas"] < 3 and vez["n"] < 20:
            return True
        if fim:
            fim()
        return False
    arrumar()
    GLib.timeout_add(120, arrumar)


class Aberturas:
    """Só posiciona uma vez. Arrastar depois e mudar para Tile continuam livres."""
    def __init__(self, acao, ler_janelas=None, ler_telas=None, no_centro=lambda: True):
        self.acao, self.ler_janelas, self.ler_telas, self.no_centro = acao, ler_janelas, ler_telas, no_centro
        self.vistas = None
        self.ultimas = None    # app -> onde a janela estava; só com "Abrir no centro" desligado
        self.espera = 0

    def caminho(self):
        return arquivo().with_name("ultimas.json")

    def atualizar(self, janelas, areas, telas=()):
        ids = {j["id"] for j in janelas}
        antes = self.vistas
        novas = ids - antes if antes is not None else set()
        self.vistas = ids
        tradicionais = {a["id"] for a in areas if a.get("layout") == "stacking"}
        lembrar = not self.no_centro()
        if lembrar and self.ultimas is None:
            try:
                d = json.loads(self.caminho().read_text())
                self.ultimas = d if isinstance(d, dict) else {}
            except (OSError, ValueError):
                self.ultimas = {}
        elif not lembrar:
            self.ultimas = None
        salvas = ler()["apps"] if novas else {}
        for j in janelas:
            if j["id"] not in novas or not normal(j) or j["workspace"] not in tradicionais:
                continue
            pos = salvas.get(j["app_id"])
            area = area_certa(pos.get("area")) if isinstance(pos, dict) else None
            if area and self.ler_janelas:
                encaixar(self.acao, self.ler_janelas, self.ler_telas, {j["id"]: area})
            elif pos:
                mover(self.acao, j, pos)
            elif lembrar and not any(o["app_id"] == j["app_id"] and o["id"] != j["id"] for o in janelas):
                mover(self.acao, j, self.ultimas.get(j["app_id"]))  # a segunda janela do mesmo app abre em cascata
        if lembrar:
            self.guardar([j for j in janelas if j["id"] in (antes or ()) and normal(j) and j["workspace"] in tradicionais], telas)

    def guardar(self, janelas, telas):
        cantos = {t["name"]: t["usable_area"] for t in telas}
        mudou = False
        for j in janelas:
            u = cantos.get(j["output"])
            pos = u and {"app": j["app_id"], "x": j["x"] - u["x"], "y": j["y"] - u["y"]}
            if pos and self.ultimas.get(j["app_id"]) != pos:
                self.ultimas.pop(j["app_id"], None)
                self.ultimas[j["app_id"]] = pos
                mudou = True
        while len(self.ultimas) > 200:
            del self.ultimas[next(iter(self.ultimas))]
        if mudou and not self.espera:
            self.espera = GLib.timeout_add_seconds(2, self.escrever)

    def escrever(self):
        self.espera = 0
        if self.ultimas is not None:
            try:
                gravar(self.ultimas, self.caminho())
            except OSError:
                pass
        return False


def atalho(j, apps):
    nome = j["app_id"].casefold().removesuffix(".desktop")
    for app in apps:
        ident = app.get_id() or ""
        if nome in (ident.casefold().removesuffix(".desktop"), (app.get_startup_wm_class() or "").casefold(),
                    os.path.basename(app.get_executable() or "").casefold()):
            return ident
    return ""


def aplicativo(desktop):
    if not isinstance(desktop, str) or not desktop.endswith(".desktop") or "/" in desktop:
        return None
    try:
        return Gio.DesktopAppInfo.new(desktop)
    except TypeError:  # o programa foi removido
        return None


def abrir_grupo(grupo, ler_janelas, acao, resultado, ler_telas):
    """Reaproveita janelas existentes e espera as novas sem bloquear o painel."""
    pendentes, falhas = [], []
    abertas = ler_janelas()
    conhecidas = {j["id"] for j in abertas}
    usadas = set()

    def serve(j, item):
        return j["id"] not in usadas and comum(j) and (j["app_id"] == item.get("app") or bool(item["_app"] and atalho(j, [item["_app"]])))

    def colocar(j, item):
        usadas.add(j["id"])
        area = area_certa(item.get("area"))
        if area:
            encaixar(acao, ler_janelas, ler_telas, {j["id"]: area})
        elif mover(acao, j, dict(item, app=j["app_id"])):  # grupo salvo antes da versão 2.9
            acao("window-focus", window=j["id"])
        else:
            return False
        return True

    for item in grupo if isinstance(grupo, list) else []:
        if not isinstance(item, dict) or not (item.get("app") or item.get("desktop")):
            continue
        item = dict(item, _app=aplicativo(item.get("desktop")))
        nome = item["_app"].get_display_name() if item["_app"] else str(item.get("nome") or item.get("app"))
        item["_nome"] = nome
        janela = next((j for j in abertas if serve(j, item)), None)
        if janela:
            if not colocar(janela, item):
                falhas.append(nome)
            continue
        try:
            if item["_app"] and item["_app"].launch([], None):
                pendentes.append(item)
            else:
                falhas.append(nome)
        except GLib.Error:
            falhas.append(nome)
    inicio = time.monotonic()

    def conferir():
        novas = [j for j in ler_janelas() if j["id"] not in usadas]
        for item in list(pendentes):
            j = next((j for j in novas if j["id"] not in usadas and serve(j, item)), None)
            if j is None and len(pendentes) == 1 and time.monotonic() - inicio > 4:
                # Alguns programas abrem com um nome diferente do atalho. Se só falta um e só surgiu uma janela, é ela.
                outras = [j for j in novas if j["id"] not in conhecidas and j["id"] not in usadas and comum(j)]
                j = outras[0] if len(outras) == 1 else None
            if j and colocar(j, item):
                pendentes.remove(item)
        if pendentes and time.monotonic() < inicio + 20:
            return True
        resultado(falhas + [i["_nome"] for i in pendentes])
        return False

    GLib.timeout_add(250, conferir)
