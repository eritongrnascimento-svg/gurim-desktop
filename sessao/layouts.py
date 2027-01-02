"""Layouts prontos à mão: uma barra no topo ao arrastar a janela e uma caixinha ao parar o mouse nos botões dela.

O compositor só avisa (canal "snap"): arrastando perto do topo, soltou, ou o mouse parado nos botões. Quem desenha e escolhe o lugar é daqui.
"""
import json, math, os, socket, sys
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
import cairo
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell as Camada
import posicoes
import visual as V

PARADO, DENTRO = 2000, 3000  # quanto a caixinha espera, em ms, com o mouse fora dela e parado dentro dela
LARG, ALT, VAO, BORDA = 84, 50, 10, 12  # cada desenho, o espaço entre eles e a margem de dentro
CSS = "window.dl { background: transparent; }"


def pedido(cmd, **campos):
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(1)
            s.connect(os.environ["UMBRIEL_SOCKET"])
            s.sendall(json.dumps(dict(cmd=cmd, **campos)).encode() + b"\n")
            r = json.loads(s.makefile("rb").readline(4 << 20))
            return None if "err" in r else True if r.get("ok") is None else r["ok"]
    except (OSError, ValueError, KeyError):
        return None


def acao(nome, **campos):
    return pedido("action", action=nome, **campos)


def moldura(x, l, t, a, h, r):
    x.new_sub_path()
    for cx, cy, i in ((l + a - r, t + r, -.5), (l + a - r, t + h - r, 0), (l + r, t + h - r, .5), (l + r, t + r, 1)):
        x.arc(cx, cy, r, i * math.pi, (i + .5) * math.pi)
    x.close_path()


class Folha(Gtk.Window):
    """Uma superfície por cima das janelas, no ponto exato da tela."""
    def __init__(self, nome, recebe_mouse):
        super().__init__(decorated=False, app_paintable=True)
        self.get_style_context().add_class("dl")
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        Camada.init_for_window(self)
        Camada.set_namespace(self, nome)
        Camada.set_layer(self, Camada.Layer.OVERLAY)
        Camada.set_keyboard_mode(self, Camada.KeyboardMode.NONE)
        Camada.set_exclusive_zone(self, -1)
        Camada.set_anchor(self, Camada.Edge.TOP, True)
        Camada.set_anchor(self, Camada.Edge.LEFT, True)
        self.desenho = Gtk.DrawingArea()
        self.add(self.desenho)
        self.desenho.show()
        if not recebe_mouse:
            self.connect("realize", lambda w: w.input_shape_combine_region(cairo.Region()))
            self.connect("size-allocate", lambda w, _a: w.get_window() and w.input_shape_combine_region(cairo.Region()))

    def por(self, monitor, x, y, l, h):
        Camada.set_monitor(self, monitor)
        Camada.set_margin(self, Camada.Edge.LEFT, int(x))
        Camada.set_margin(self, Camada.Edge.TOP, int(y))
        self.desenho.set_size_request(int(l), int(h))
        self.resize(int(l), int(h))
        self.show()
        self.desenho.queue_draw()

    def cor(self, x, nome, alfa=None):
        c = self.get_style_context().lookup_color(nome)[1]
        x.set_source_rgba(c.red, c.green, c.blue, c.alpha if alfa is None else alfa)


class Layouts:
    def __init__(self):
        V.ligar(CSS)
        self.tudo = {}         # o último aviso do compositor
        self.sobre = None      # (layout, lugar) sob o ponteiro
        self.dentro = False    # o ponteiro está na caixinha
        self.esperas = {}
        self.alvo = ""         # a janela da caixinha aberta
        self.como_estava = None  # o lugar e o tamanho dela quando a caixinha abriu
        self.opcoes, self.areas = [], {}
        self.onde = None       # (x, y, largura, altura) da folha aberta, na tela
        self.barra, self.caixinha = Folha("gurim-desktop-layouts", False), Folha("gurim-desktop-layouts", True)
        self.previa = Folha("gurim-desktop-layouts-previa", False)
        Camada.set_layer(self.previa, Camada.Layer.TOP)  # acima das janelas e atrás da barra
        for f in (self.barra, self.caixinha):
            f.desenho.connect("draw", self.pintar, f)
        self.previa.desenho.connect("draw", self.pintar_previa)
        d = self.caixinha.desenho
        d.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        d.connect("leave-notify-event", self.saiu)
        d.connect("motion-notify-event", self.passou)
        d.connect("button-release-event", self.clicou)
        self.ligar()

    # ---- avisos do compositor ----
    def ligar(self):
        s = socket.socket(socket.AF_UNIX)
        try:
            s.connect(os.environ["UMBRIEL_SOCKET"])
            s.sendall(b'{"cmd":"subscribe","events":["snap","windows"]}\n')
        except (OSError, KeyError) as e:
            return print("layouts:", e, file=sys.stderr)
        s.setblocking(False)
        self.linha, self.resto = s, b""
        GLib.io_add_watch(s.fileno(), GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP, self.chegou)

    def chegou(self, *_):
        try:
            dados = self.linha.recv(1 << 16)
        except BlockingIOError:
            return True
        except OSError:
            dados = b""
        if not dados:
            self.fechar()
            return False
        *linhas, self.resto = (self.resto + dados).split(b"\n")
        for n, linha in enumerate(linhas):
            try:
                e = json.loads(linha)
            except ValueError:
                continue
            if "err" in e:  # compositor de outra versão, sem este aviso
                print("layouts:", e["err"], file=sys.stderr)
                return False
            if e.get("event") == "windows":
                self.janelas(e.get("data"))
                continue
            d = e.get("data") or {}
            # Muitos movimentos de uma vez: só o último interessa.
            if d.get("kind") == "drag" and n + 1 < len(linhas) and b'"drag"' in linhas[n + 1]:
                continue
            try:
                self.aviso(d)
            except Exception as erro:  # a área de trabalho não pode cair por causa da barra
                print("layouts:", repr(erro), file=sys.stderr)
                self.fechar()
        return True

    def janelas(self, lista):
        """A caixinha é de uma janela: se ela fechou, encolheu ou saiu do lugar, some na hora, mesmo com o mouse parado."""
        if self.caixinha.get_visible() and isinstance(lista, list) and self.retrato(lista) != self.como_estava:
            self.fechar()

    def retrato(self, lista):
        j = next((j for j in lista if j["id"] == self.alvo), None)
        return j and [j.get(c) for c in ("x", "y", "w", "h", "minimized", "maximized", "fullscreen", "workspace")]

    def gosto(self, nome):
        try:
            with open(posicoes.arquivo().with_name("painel.json"), encoding="utf-8") as f:
                return json.load(f)["janelas"].get(nome) is not False
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return True

    def depois(self, nome, ms, f):
        self.cancelar(nome)
        def ir():
            self.esperas.pop(nome, None)
            f()
            return False
        self.esperas[nome] = GLib.timeout_add(ms, ir)

    def cancelar(self, nome):
        if nome in self.esperas:
            GLib.source_remove(self.esperas.pop(nome))

    def aviso(self, d):
        antes, self.tudo = self.tudo, d
        tipo = d.get("kind")
        if tipo == "drag":
            self.caixinha.hide()
            if antes.get("kind") != "drag":
                # Um empurrãozinho na janela não precisa da barra.
                self.depois("barra", 220, self.abrir_barra) if self.gosto("barra") else None
            elif self.barra.get_visible() and antes.get("output") != d["output"]:
                self.abrir_barra()
            if self.barra.get_visible():
                self.apontar(d["x"] - self.onde[0], d["y"] - self.onde[1])
        elif tipo == "drop":
            aberta = self.barra.get_visible()
            if aberta:
                self.apontar(d["x"] - self.onde[0], d["y"] - self.onde[1])
            self.usar() if aberta and self.sobre else self.fechar()
        elif tipo == "buttons":
            if self.gosto("botoes"):
                self.cancelar("sair")
                self.abrir_caixinha()
        elif self.caixinha.get_visible():
            self.depois("sair", 350, lambda: None if self.dentro else self.fechar())
        else:
            self.fechar()

    # ---- onde desenhar ----
    def preparar(self):
        """A tela do aviso e os layouts dela, com os da pessoa no fim."""
        t = next((t for t in pedido("outputs") or [] if t["name"] == self.tudo.get("output")), None)
        if not t:
            return None
        self.util = t["usable_area"]
        caixa = t.get("position") or {}
        visor = Gdk.Display.get_default()
        # A área útil vem nas coordenadas de todas as telas juntas; a folha, nas da própria tela.
        self.canto = (caixa.get("x", 0), caixa.get("y", 0))
        monitores = [visor.get_monitor(n) for n in range(visor.get_n_monitors())]
        self.monitor = next((m for m in monitores if (m.get_geometry().x, m.get_geometry().y) == self.canto), monitores[0] if monitores else None)
        meus = [[posicoes.area_certa(a) for a in v] for v in list(posicoes.ler()["layouts"].values())[:3] if isinstance(v, list)]
        self.opcoes = [list(a) for _k, _n, a in posicoes.LAYOUTS] + [v for v in meus if v and all(v)]
        self.sobre = None
        return t

    def abrir_barra(self):
        if self.tudo.get("kind") != "drag" or not self.preparar():
            return
        cabem = max(1, int((self.util["width"] - 2 * BORDA) // (LARG + VAO)))
        self.opcoes = self.opcoes[:cabem]
        l = len(self.opcoes) * (LARG + VAO) - VAO + 2 * BORDA
        self.onde = ((self.util["width"] - l) // 2 + self.util["x"] - self.canto[0], self.util["y"] - self.canto[1] + 10, l, ALT + 2 * BORDA)
        self.medir(len(self.opcoes))
        self.barra.por(self.monitor, *self.onde)

    def abrir_caixinha(self):
        if not self.preparar():
            return
        colunas = 4
        linhas = -(-len(self.opcoes) // colunas)
        l, h = colunas * (LARG + VAO) - VAO + 2 * BORDA, linhas * (ALT + VAO) - VAO + 2 * BORDA
        u, d = self.util, self.tudo
        direita = u["x"] - self.canto[0] + u["width"]
        # Botões à esquerda: o aviso traz a borda esquerda da janela, e a caixinha abre para o lado de dentro.
        lista = pedido("windows") or []
        janela = next((j for j in lista if j["id"] == d["window"]), None)
        if not janela or janela.get("minimized"):  # fechou entre o aviso e agora
            return self.fechar()
        esquerda = abs(janela["x"] - self.canto[0] - d["x"]) < 2
        x = d["x"] - 6 if esquerda else d["x"] - l + 6
        x = max(u["x"] - self.canto[0] + 6, min(direita - l - 6, x))
        y = min(d["y"] + 2, u["y"] - self.canto[1] + u["height"] - h - 6)
        self.onde, self.dentro, self.alvo = (x, y, l, h), False, d["window"]
        self.como_estava = self.retrato(lista)
        self.medir(colunas)
        self.caixinha.por(self.monitor, *self.onde)
        self.depois("cansar", PARADO, self.fechar)

    def medir(self, colunas):
        """Os retângulos de cada lugar, para pintar e para saber onde o ponteiro está."""
        self.areas = {}
        for n, lugares in enumerate(self.opcoes):
            x, y = BORDA + n % colunas * (LARG + VAO), BORDA + n // colunas * (ALT + VAO)
            for m, (a, b, l, h) in enumerate(lugares):
                self.areas[n, m] = (x + a * LARG, y + b * ALT, l * LARG, h * ALT)

    def folha(self):
        return self.barra if self.barra.get_visible() else self.caixinha

    def apontar(self, x, y):
        novo = next((k for k, (a, b, l, h) in self.areas.items() if a <= x < a + l and b <= y < b + h), None)
        if novo == self.sobre:
            return
        self.sobre = novo
        self.folha().desenho.queue_draw()
        if not novo:
            return self.previa.hide()
        a, u = self.opcoes[novo[0]][novo[1]], self.util
        self.previa.por(self.monitor, u["x"] - self.canto[0] + a[0] * u["width"], u["y"] - self.canto[1] + a[1] * u["height"], a[2] * u["width"], a[3] * u["height"])

    def passou(self, _w, e):
        # Só o movimento prova que o ponteiro está aqui: ao abrir, o GTK repete uma entrada antiga.
        self.dentro = True
        self.cancelar("sair")
        self.depois("cansar", DENTRO, self.fechar)
        self.apontar(e.x, e.y)

    def saiu(self, *_):
        self.dentro = False
        self.apontar(-1, -1)
        self.depois("sair", 350, self.fechar)

    def clicou(self, _w, e):
        self.apontar(e.x, e.y)
        if e.button == 1 and self.sobre:
            self.usar()
        return True

    def usar(self):
        # Na caixinha o ponteiro já saiu da janela, e o último aviso não diz mais qual era.
        janela = self.tudo.get("window") if self.tudo.get("kind") == "drop" else self.alvo
        area = self.opcoes[self.sobre[0]][self.sobre[1]]
        self.fechar()
        if janela:
            posicoes.encaixar(acao, lambda: pedido("windows") or [], lambda: pedido("outputs") or [], {janela: area})

    def fechar(self):
        for n in list(self.esperas):
            self.cancelar(n)
        self.sobre, self.dentro = None, False
        for f in (self.barra, self.caixinha, self.previa):
            f.hide()

    # ---- desenho ----
    def pintar(self, w, x, f):
        l, h = w.get_allocated_width(), w.get_allocated_height()
        x.set_operator(cairo.Operator.SOURCE)
        x.set_source_rgba(0, 0, 0, 0)
        x.paint()
        x.set_operator(cairo.Operator.OVER)
        moldura(x, .5, .5, l - 1, h - 1, 10)
        f.cor(x, "m_opaco")
        x.fill_preserve()
        f.cor(x, "m_linha2")
        x.set_line_width(1)
        x.stroke()
        for k, (a, b, c, d) in self.areas.items():
            sobre = k == self.sobre
            moldura(x, a + 1.5, b + 1.5, c - 3, d - 3, 3.5)
            f.cor(x, "m_destaque" if sobre else "m_card2")
            x.fill_preserve()
            f.cor(x, "m_destaque" if sobre else "m_fraco")
            x.stroke()

    def pintar_previa(self, w, x):
        x.set_operator(cairo.Operator.SOURCE)
        x.set_source_rgba(0, 0, 0, 0)
        x.paint()
        x.set_operator(cairo.Operator.OVER)
        moldura(x, 7, 7, w.get_allocated_width() - 14, w.get_allocated_height() - 14, 12)
        self.previa.cor(x, "m_destaque", .2)
        x.fill_preserve()
        self.previa.cor(x, "m_destaque", .9)
        x.set_line_width(2)
        x.stroke()
