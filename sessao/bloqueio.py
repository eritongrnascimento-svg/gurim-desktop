#!/usr/bin/python3
"""Tela de bloqueio do Gurim Desktop. Só abre pelo "tela-bloqueio", chamado pelo "bloquear".

Sai com o código 42 somente depois de a senha ou o PIN serem aceitos. Qualquer outro fim (erro, queda, travamento) faz o "bloquear"
abrir o swaylock no lugar; enquanto isso o compositor mantém a tela fechada.
A conferência roda em um processo à parte ("--conferir"), pelo mesmo PAM do swaylock, e a senha vai só pela entrada dele.
"""
import ctypes as C, os, pwd, sys

PASTA_PAM = None  # None: /etc/pam.d
SERVICO = b"swaylock"
CERTO = 42


def conferir():
    """0 senha certa, 1 errada, 2 não deu para conferir."""
    senha = sys.stdin.buffer.read(4096)
    libc, pam = C.CDLL(None), C.CDLL("libpam.so.0")

    class Mensagem(C.Structure):
        _fields_ = [("estilo", C.c_int), ("texto", C.c_char_p)]

    class Resposta(C.Structure):
        _fields_ = [("texto", C.c_void_p), ("codigo", C.c_int)]
    TIPO = C.CFUNCTYPE(C.c_int, C.c_int, C.POINTER(C.POINTER(Mensagem)), C.POINTER(C.POINTER(Resposta)), C.c_void_p)

    class Conversa(C.Structure):
        _fields_ = [("f", TIPO), ("dados", C.c_void_p)]
    libc.calloc.restype = libc.strdup.restype = C.c_void_p
    libc.calloc.argtypes, libc.strdup.argtypes = [C.c_size_t, C.c_size_t], [C.c_char_p]
    dono = pwd.getpwuid(os.getuid()).pw_name.encode()

    @TIPO
    def conversa(n, mensagens, respostas, _dados):
        r = C.cast(libc.calloc(n, C.sizeof(Resposta)), C.POINTER(Resposta))
        for i in range(n):
            m = mensagens[i].contents
            if m.estilo in (1, 2):
                r[i].texto = libc.strdup(senha if m.estilo == 1 else dono)
            elif m.texto:  # aviso do sistema, por exemplo "conta bloqueada por 10 minutos"
                print(m.texto.decode("utf-8", "replace").strip(), flush=True)
        respostas[0] = r
        return 0
    h, conv = C.c_void_p(), Conversa(conversa, None)
    pam.pam_start_confdir.argtypes = [C.c_char_p, C.c_char_p, C.POINTER(Conversa), C.c_char_p, C.POINTER(C.c_void_p)]
    pam.pam_authenticate.argtypes = pam.pam_setcred.argtypes = pam.pam_end.argtypes = [C.c_void_p, C.c_int]
    if pam.pam_start_confdir(SERVICO, dono, C.byref(conv), PASTA_PAM, C.byref(h)):
        return 2
    r = pam.pam_authenticate(h, 0)
    if r == 0:
        pam.pam_setcred(h, 0x10)  # renova, como o swaylock
    pam.pam_end(h, r)
    return 0 if r == 0 else 1 if r in (6, 7, 8, 10, 11) else 2


if sys.argv[1:] == ["--conferir"]:
    sys.exit(conferir())

import configparser, json, re, signal, subprocess, threading  # noqa: E402
import gi  # noqa: E402
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_version("Gsk", "4.0")
gi.require_version("Gtk4SessionLock", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Graphene, Gsk, Gtk, Gtk4SessionLock as Trava, Pango  # noqa: E402

CASA = pwd.getpwuid(os.getuid()).pw_dir
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(CASA, ".config")
SINAL = os.path.join(os.environ["XDG_RUNTIME_DIR"], "gurim-desktop/bloqueio-vivo")
PREPARAR = "/usr/lib/gurim-desktop/preparar"
TECLAS = {"letras": ["1234567890", "qwertyuiop", "asdfghjklç", "zxcvbnm."], "sinais": ["1234567890", "@#$%&*-+()", "!\"':;/?_=~", "\\|<>[]{},"],
          "acentos": ["1234567890", "áàâãäéêíóô", "õöúüñºª§°`", "´¨^€£¢¬."]}
# Os mesmos desenhos (Lucide) do resto do Gurim, sem depender do tema de ícones nem de abrir arquivo.
def _c(x, y, r):
    return f"M{x - r} {y}a{r} {r} 0 1 0 {2 * r} 0a{r} {r} 0 1 0 {-2 * r} 0"


ICONES = {
    "pessoa": _c(12, 8, 5) + "M20 21a8 8 0 0 0-16 0",
    "olho": "M2.06 12.35a1 1 0 0 1 0-.7a10.75 10.75 0 0 1 19.88 0a1 1 0 0 1 0 .7a10.75 10.75 0 0 1-19.88 0" + _c(12, 12, 3),
    "seta": "M5 12h14M12 5l7 7l-7 7",
    "lingua": "M5 8l6 6M4 14l6-6l2-3M2 5h12M7 2h1M22 22l-5-10l-5 10M14 18h6",
    "teclado": "M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-16a2 2 0 0 1-2-2v-12a2 2 0 0 1 2-2M6 8h.01M10 8h.01M14 8h.01M18 8h.01M8 12h.01M12 12h.01M16 12h.01M7 16h10",
    "pessoas": "M16 21v-2a4 4 0 0 0-4-4h-6a4 4 0 0 0-4 4v2" + _c(9, 7, 4) + "M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75",
    "voltar": "M19 20l-10-8l10-8zM5 19v-14", "avancar": "M5 4l10 8l-10 8zM19 5v14", "tocar": "M6 3l14 9l-14 9z",
    "pausar": "M7 4h2a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-2a1 1 0 0 1-1-1v-14a1 1 0 0 1 1-1M15 4h2a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-2a1 1 0 0 1-1-1v-14a1 1 0 0 1 1-1",
}
ICONES["olho-fechado"] = ICONES["olho"] + "M3 3l18 18"
CSS = """
window.tb { background: #0A1430; }
.tb label { font-family: Inter; font-size: 15px; color: @t; }
.tb .hora { font-family: "Archivo SemiCondensed", Archivo, Inter; font-size: 172px; font-weight: 700; color: white; text-shadow: 0 2px 16px rgba(0,0,0,.35); }
.tb .dia { font-family: "Archivo SemiCondensed", Archivo, Inter; font-size: 32px; font-weight: 700; color: white; text-shadow: 0 2px 10px rgba(0,0,0,.4); }
.tb.baixa .hora { font-size: 108px; } .tb.baixa .dia { font-size: 23px; }
.tb .dica { color: white; text-shadow: 0 1px 6px rgba(0,0,0,.6); }
.tb .veu { background: rgba(6,11,28,.35); }
.tb .cartao { background: @f; border: 1px solid @l; border-radius: 14px; box-shadow: 0 18px 50px rgba(0,0,0,.40); }
.tb .aviso { background: @g; border: 1px solid @l; border-radius: 4px; padding: 16px 20px; }
.tb .rot { font-family: "IBM Plex Mono", "JetBrains Mono", monospace; font-size: 11px; letter-spacing: 2px; color: @s; }
.tb .forte { font-weight: 700; } .tb .suave { color: @s; font-size: 13px; }
.tb .nome { font-family: "Archivo SemiCondensed", Archivo, Inter; font-size: 30px; font-weight: 700; }
.tb .campo { background: @c; border: 1px solid @d; border-radius: 4px; padding: 0 6px 0 4px; min-height: 46px; }
.tb .campo.errado { border-color: @e; }
.tb text { font-family: Inter; font-size: 16px; color: @t; caret-color: @t; background: none; }
.tb text placeholder { color: @s; }
.tb button { background: none; border: 1px solid transparent; box-shadow: none; outline: none; color: @s; padding: 6px; border-radius: 4px; min-height: 0; min-width: 0; font-weight: 400; }
.tb button label { color: @s; font-size: 14px; }
.tb button:hover { background: @c; color: @t; } .tb button:focus-visible { border-color: @d; }
.tb .erro { color: @e; font-size: 14px; }
.tb .tecla { background: @c; border-color: @l; min-width: 40px; min-height: 40px; } .tb .tecla label { color: @t; font-size: 17px; }
"""


def ler(caminho, padrao=""):
    try:
        with open(caminho, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return padrao


def cores():
    tema = ler(os.path.join(CONF, "gurim/tema")).strip()
    claro = tema == "claro"
    if tema not in ("claro", "escuro"):
        fonte = Gio.SettingsSchemaSource.get_default()  # sem o esquema, Gio.Settings derrubaria o programa
        if fonte and fonte.lookup("org.gnome.desktop.interface", True):
            claro = Gio.Settings.new("org.gnome.desktop.interface").get_string("color-scheme") != "prefer-dark"
    d = "#1F3F8F" if claro else "#F6B800"
    a = .92
    try:
        apps = json.loads(ler(os.path.join(CONF, "gurim/apps.json"), "{}"))
        a = {"solido": 1, "vidro": .8}.get(apps.get("fundo"), a)
        if apps.get("destaque") == "sistema":
            k = configparser.RawConfigParser(strict=False, interpolation=None)
            k.read_string(re.sub(r"\A[^\[]*", "", ler(os.path.join(CONF, "kdeglobals"))))
            n = [int(x) for x in k.get("General", "AccentColor", fallback="").split(",")[:3]]
            if len(n) == 3 and all(0 <= x < 256 for x in n):
                d = "#%02x%02x%02x" % tuple(x if claro else round(x + (255 - x) * .35) for x in n)
    except Exception:
        pass
    c = {"t": "#0c1a42", "s": "alpha(#0c1a42,.74)", "f": f"rgba(243,244,248,{a})", "g": f"rgba(243,244,248,{max(a, .9)})", "c": "alpha(#0c1a42,.06)", "l": "alpha(#0c1a42,.18)", "e": "#b3261e"} if claro else \
        {"t": "#e8ecf6", "s": "alpha(#e8ecf6,.72)", "f": f"rgba(14,25,56,{a})", "g": f"rgba(14,25,56,{max(a, .88)})", "c": "alpha(white,.08)", "l": "alpha(white,.16)", "e": "#ff9b9b"}
    return "".join(f"@define-color {k} {v};\n" for k, v in {**c, "d": d}.items())


def rotulo(t="", classe="", **k):
    r = Gtk.Label(label=t, **k)
    for c in classe.split():
        r.add_css_class(c)
    return r


def botao(icone, f, texto="", dica=""):
    b = Gtk.Button(focus_on_click=False)  # o clique não tira a digitação do campo da senha
    c = Gtk.Box(spacing=7)
    if icone:
        b.icone = Icone(icone)
        c.append(b.icone)
    b.rotulo = rotulo(texto)
    if texto:
        c.append(b.rotulo)
    b.set_child(c)
    if dica:  # dica flutuante não aparece com a tela trancada; o leitor de tela ainda lê
        b.update_property([Gtk.AccessibleProperty.LABEL], [dica])
    b.connect("clicked", lambda _b: f())
    return b


class Icone(Gtk.Widget):
    def __init__(self, nome, lado=18, **k):
        super().__init__(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, **k)
        self.lado = lado
        self.add_css_class("icone")
        self.trocar(nome)

    def trocar(self, nome):
        self.caminho = Gsk.Path.parse(ICONES[nome])
        self.queue_draw()

    def do_measure(self, _o, _p):
        return self.lado, self.lado, -1, -1

    def do_snapshot(self, s):
        e = self.lado / 24
        s.scale(e, e)
        r = Gsk.Stroke.new(1.75)
        r.set_line_cap(Gsk.LineCap.ROUND)
        r.set_line_join(Gsk.LineJoin.ROUND)
        s.append_stroke(self.caminho, r, self.get_color())


class Foto(Gtk.Widget):
    """Círculo de 104 com a foto da conta cortada no meio, sem esticar."""
    imagem = None

    def do_measure(self, _o, _p):
        return 104, 104, -1, -1

    def do_snapshot(self, s):
        r, c = Graphene.Rect(), Gsk.RoundedRect()
        c.init_from_rect(r.init(0, 0, 104, 104), 52)
        s.push_rounded_clip(c)
        if self.imagem:
            l, a = self.imagem.get_width(), self.imagem.get_height()
            e = 104 / min(l, a)
            s.append_texture(self.imagem, Graphene.Rect().init((104 - l * e) / 2, (104 - a * e) / 2, l * e, a * e))
        else:
            cor = Gdk.RGBA()
            cor.parse("#2B46B4")
            s.append_color(cor, r)
            s.translate(Graphene.Point().init(32, 32))
            s.scale(40 / 24, 40 / 24)
            cor.parse("white")
            k = Gsk.Stroke.new(1.6)
            k.set_line_cap(Gsk.LineCap.ROUND)
            s.append_stroke(Gsk.Path.parse(ICONES["pessoa"]), k, cor)
        s.pop()


class Tela(Gtk.Window):
    """Uma por monitor. O estado (relógio ou cartão) é o mesmo em todas."""
    def __init__(self, app, monitor):
        super().__init__()
        self.app = app
        self.add_css_class("tb")
        if monitor.get_geometry().height < 900:
            self.add_css_class("baixa")
        camadas = Gtk.Overlay()
        self.fundo = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, can_shrink=True)
        camadas.set_child(self.fundo)
        # 1: relógio
        self.um = Gtk.Overlay()
        rel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, halign=Gtk.Align.START, valign=Gtk.Align.START, margin_start=110, margin_top=100)
        self.hora, self.dia = rotulo("", "hora", xalign=0), rotulo("", "dia", xalign=0)
        rel.append(self.hora)
        rel.append(self.dia)
        self.um.set_child(Gtk.Box())
        self.um.add_overlay(rel)
        self.musica = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, halign=Gtk.Align.END, valign=Gtk.Align.START, margin_end=110, margin_top=130, visible=False)
        self.musica.set_size_request(430, -1)
        self.musica.add_css_class("aviso")
        self.musica.append(rotulo("TOCANDO", "rot", xalign=0))
        l = Gtk.Box(spacing=8)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        self.faixa, self.artista = (rotulo("", c, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=28) for c in ("forte", "suave"))
        t.append(self.faixa)
        t.append(self.artista)
        l.append(t)
        self.pausa = botao("pausar", lambda: app.tocador("PlayPause"), dica="Pausar ou continuar")
        for b in (botao("voltar", lambda: app.tocador("Previous"), dica="Anterior"), self.pausa, botao("avancar", lambda: app.tocador("Next"), dica="Próxima")):
            l.append(b)
        self.musica.append(l)
        self.um.add_overlay(self.musica)
        self.um.add_overlay(rotulo("Aperte uma tecla, clique ou deslize para cima", "dica", halign=Gtk.Align.CENTER, valign=Gtk.Align.END, margin_bottom=44))
        camadas.add_overlay(self.um)
        # 2: cartão
        self.dois = Gtk.Box(visible=False)
        self.dois.add_css_class("veu")
        lado = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, hexpand=True)
        c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, halign=Gtk.Align.CENTER)
        c.set_size_request(470, -1)
        c.add_css_class("cartao")
        dentro = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=42, margin_bottom=26, margin_start=48, margin_end=48, hexpand=True)
        c.append(dentro)
        self.foto = Foto(halign=Gtk.Align.CENTER)
        dentro.append(self.foto)
        dentro.append(rotulo(app.nome, "nome", ellipsize=Pango.EllipsizeMode.END, max_width_chars=22))
        self.campo = Gtk.Box(spacing=2)
        self.campo.add_css_class("campo")
        self.senha = Gtk.Text(hexpand=True, visibility=False, margin_start=9, placeholder_text="Senha ou PIN", max_length=512, input_purpose=Gtk.InputPurpose.PASSWORD, enable_emoji_completion=False)
        self.senha.set_extra_menu(None)
        self.senha.connect("activate", lambda _t: app.conferir(self))
        self.senha.connect("changed", lambda _t: app.mexeu())
        self.olho = botao("olho", self.mostrar, dica="Mostrar a senha")
        self.seta = botao("seta", lambda: app.conferir(self), dica="Entrar")
        for w in (self.senha, self.olho, self.seta):
            self.campo.append(w)
        dentro.append(self.campo)
        self.erro = rotulo("", "erro", wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=40)
        self.erro.set_size_request(-1, 40)
        dentro.append(self.erro)
        b = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER)
        self.lingua = botao("lingua", app.trocar_teclado, "PT-BR", "Idioma do teclado")
        b.append(self.lingua)
        b.append(botao("teclado", self.teclado, "Teclado", "Teclado na tela"))
        b.append(botao("pessoas", app.trocar_pessoa, "Trocar usuário"))
        dentro.append(b)
        lado.append(c)
        self.teclas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, halign=Gtk.Align.CENTER, visible=False)
        self.teclas.add_css_class("aviso")
        self.pagina, self.alta = "letras", False
        lado.append(self.teclas)
        self.dois.append(lado)
        camadas.add_overlay(self.dois)
        self.set_child(camadas)
        k = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        k.connect("key-pressed", self.tecla)
        self.add_controller(k)
        for n in (2, 3):  # sem menu do botão direito e sem colar com o do meio
            x = Gtk.GestureClick(button=n, propagation_phase=Gtk.PropagationPhase.CAPTURE)
            x.connect("pressed", lambda g, *_: g.set_state(Gtk.EventSequenceState.CLAIMED))
            self.add_controller(x)
        g = Gtk.GestureClick()
        g.connect("released", lambda *_: self.app.estado(2, self))
        self.um.add_controller(g)
        d = Gtk.GestureSwipe()
        d.connect("swipe", lambda _g, _x, y: y < -200 and self.app.estado(2, self))
        self.um.add_controller(d)
        m = Gtk.EventControllerMotion()
        m.connect("motion", lambda *_: self.app.mexeu())
        self.add_controller(m)
        self.por_foto()
        self.vestir()

    def por_foto(self):
        self.foto.imagem = self.app.foto
        self.foto.queue_draw()

    def vestir(self):
        e = self.app.qual
        self.fundo.set_paintable(self.app.imagens[e - 1])
        self.um.set_visible(e == 1)
        self.dois.set_visible(e == 2)
        if e == 2:
            self.senha.grab_focus_without_selecting()
        else:
            self.senha.set_text("")
            self.erro.set_text("")
            self.campo.remove_css_class("errado")
            if self.senha.get_visibility():
                self.mostrar()

    def tecla(self, _c, val, _cod, mods):
        self.app.mexeu()
        if self.app.qual == 1:
            self.app.estado(2, self)
            u = Gdk.keyval_to_unicode(val)
            if u >= 32 and u != 127 and not mods & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK):
                self.escrever(chr(u))  # quem já sai digitando a senha não perde a primeira letra
            return True
        # Colar aqui e abrir o olho mostraria a qualquer um o que estava copiado. O menu do campo também não abre.
        if val in (Gdk.KEY_Menu, Gdk.KEY_F10, Gdk.KEY_Insert, Gdk.KEY_KP_Insert) or (mods & Gdk.ModifierType.CONTROL_MASK and Gdk.keyval_to_lower(val) in (Gdk.KEY_v, Gdk.KEY_c, Gdk.KEY_x)):
            return True
        if val == Gdk.KEY_Escape:
            if self.senha.get_text():
                self.senha.set_text("")
            else:
                self.app.estado(1)
            return True
        return False

    def escrever(self, t):
        if self.senha.get_editable():
            self.senha.set_text(self.senha.get_text() + t)
            self.senha.set_position(-1)

    def mostrar(self):
        v = not self.senha.get_visibility()
        self.senha.set_visibility(v)
        self.olho.icone.trocar("olho-fechado" if v else "olho")
        self.senha.grab_focus_without_selecting()

    def teclado(self):
        self.teclas.set_visible(not self.teclas.get_visible())
        self.montar()

    def montar(self):
        while self.teclas.get_first_child():
            self.teclas.remove(self.teclas.get_first_child())
        def bt(t, f, larg=0):
            b = Gtk.Button(label=t, focusable=False)
            b.add_css_class("tecla")
            if larg:
                b.set_size_request(larg, -1)
            b.connect("clicked", lambda _b: (self.app.mexeu(), f()))
            return b
        def ir(p):
            self.pagina = p
            self.montar()
        def alta():
            self.alta = not self.alta
            self.montar()
        for l in TECLAS[self.pagina]:
            h = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
            for x in l:
                x = x.upper() if self.alta and x not in "ºª" else x
                h.append(bt(x, lambda x=x: self.escrever(x)))
            self.teclas.append(h)
        h = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
        h.append(bt("abc" if self.alta else "ABC", alta, 64))
        h.append(bt("abc" if self.pagina == "sinais" else "#+=", lambda: ir("letras" if self.pagina == "sinais" else "sinais"), 64))
        h.append(bt("abc" if self.pagina == "acentos" else "áéí", lambda: ir("letras" if self.pagina == "acentos" else "acentos"), 64))
        h.append(bt("espaço", lambda: self.escrever(" "), 150))
        h.append(bt("apagar", lambda: self.senha.get_editable() and self.senha.set_text(self.senha.get_text()[:-1]), 80))
        self.teclas.append(h)


class Bloqueio:
    def __init__(self):
        self.qual, self.telas, self.imagens, self.batida, self.ocupado, self.falhas = 1, {}, [None, None], 0, False, 0
        self.trancada, self.fim, self.nome_mpris, self.parado = False, 1, None, 0
        p = Gtk.CssProvider()
        p.load_from_string(cores() + CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        eu = pwd.getpwuid(os.getuid())
        self.nome = eu.pw_gecos.split(",")[0].strip() or eu.pw_name
        self.foto, self.conta = None, eu.pw_name
        self.troca = os.environ.get("XDG_SEAT_PATH") or "/org/freedesktop/DisplayManager/Seat0"
        self.laco = GLib.MainLoop()
        self.trava = Trava.Instance.new()
        self.trava.connect("locked", self.trancou)
        self.trava.connect("failed", lambda _t: self.sair(1))
        self.trava.connect("monitor", self.monitor)
        try:
            self.ses = Gio.bus_get_sync(Gio.BusType.SESSION)
        except GLib.Error:
            self.ses = None

    def rodar(self):
        if not self.trava.lock():
            return 1
        GLib.timeout_add(3300, lambda: None if self.trancada else self.sair(1))
        threading.Thread(target=self.preparar_imagens, daemon=True).start()
        self.relogio()
        GLib.timeout_add(1000, self.segundo)
        self.ver_musica()
        self.ver_teclado()
        self.laco.run()
        return self.fim

    def sair(self, codigo):
        self.fim = codigo
        self.laco.quit()

    def monitor(self, _t, m):
        t = self.telas[m] = Tela(self, m)
        m.connect("invalidate", lambda m: self.telas.pop(m, None))
        self.trava.assign_window_to_monitor(t, m)
        self.relogio()
        self.mostrar_musica()

    def trancou(self, _t):
        self.trancada = True
        self.bater()

    def bater(self):
        """O "bloquear" lê este número: parado, a tela travou e o swaylock assume."""
        self.batida += 1
        try:
            with open(SINAL, "w", encoding="ascii") as f:
                f.write(f"{self.batida}\n")
        except OSError as e:
            print("bloqueio:", e, file=sys.stderr)

    def preparar_imagens(self):
        """Só depois de pedir o bloqueio: imagem lenta ou estragada nunca atrasa o fechamento."""
        for f in (f"/var/lib/AccountsService/icons/{self.conta}", os.path.join(CASA, ".face.icon"), os.path.join(CASA, ".face")):
            try:
                if os.path.isfile(f):
                    GLib.idle_add(self.receber_foto, GdkPixbuf.Pixbuf.new_from_file_at_scale(f, 416, 416, True))
                    break
            except Exception as x:
                print("bloqueio: foto:", x, file=sys.stderr)
        try:
            c = subprocess.run([PREPARAR, "--imagem"], capture_output=True, text=True, timeout=5, check=False).stdout.strip()
            if not c:
                return
            _f, l, a = GdkPixbuf.Pixbuf.get_file_info(c)
            e = min(1, 2560 / max(1, l))
            p = GdkPixbuf.Pixbuf.new_from_file_at_scale(c, max(1, round(l * e)), max(1, round(a * e)), False)
            B = GdkPixbuf.InterpType.BILINEAR
            m, alto = p, max(2, round(96 * a / max(1, l)))
            for _ in range(3):
                m = m.scale_simple(96, alto, B).scale_simple(48, max(1, alto // 2), B).scale_simple(96, alto, B)
            m = m.scale_simple(384, alto * 4, B).scale_simple(960, alto * 10, B)
            GLib.idle_add(self.por_imagens, p, m)
        except Exception as x:  # sem imagem fica o azul do Gurim
            print("bloqueio: papel:", x, file=sys.stderr)

    @staticmethod
    def textura(p):
        f = Gdk.MemoryFormat.R8G8B8A8 if p.get_has_alpha() else Gdk.MemoryFormat.R8G8B8
        return Gdk.MemoryTexture.new(p.get_width(), p.get_height(), f, p.read_pixel_bytes(), p.get_rowstride())

    def receber_foto(self, p):
        self.foto = self.textura(p)
        for t in self.telas.values():
            t.por_foto()
        return False

    def por_imagens(self, p, m):
        self.imagens = [self.textura(p), self.textura(m)]
        for t in self.telas.values():
            t.fundo.set_paintable(self.imagens[self.qual - 1])
        return False

    def relogio(self):
        a = GLib.DateTime.new_now_local()
        for t in self.telas.values():
            for r, v in ((t.hora, a.format("%H:%M")), (t.dia, a.format("%A, %-d de %B").lower())):
                if r.get_text() != v:
                    r.set_text(v)

    def segundo(self):
        if self.trancada:
            self.bater()
        self.relogio()
        self.parado += 1
        if self.qual == 2 and self.parado > 40 and not self.ocupado:
            self.estado(1)
        if self.qual == 1 and self.batida % 3 == 0:
            self.ver_musica()
        return True

    def mexeu(self):
        self.parado = 0

    def estado(self, n, tela=None):
        if n == self.qual or self.ocupado:
            return
        self.qual = n
        self.mexeu()
        for t in self.telas.values():
            t.vestir()
        if tela:
            tela.senha.grab_focus_without_selecting()

    # ---- senha ----
    def conferir(self, tela):
        if self.ocupado:
            return
        senha = tela.senha.get_text().encode()
        self.ocupado = True
        for t in self.telas.values():
            t.senha.set_editable(False)
            t.erro.set_text("Conferindo…" if t is tela else "")
            t.campo.remove_css_class("errado")

        def ir():
            try:
                r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.abspath(__file__), "--conferir"], input=senha, capture_output=True, timeout=45, check=False)
                res = r.returncode, r.stdout.decode("utf-8", "replace").strip()
            except (OSError, subprocess.TimeoutExpired):
                res = 2, ""
            GLib.idle_add(self.resposta, tela, *res)
        threading.Thread(target=ir, daemon=True).start()

    def resposta(self, tela, codigo, aviso):
        self.ocupado = False
        if codigo == 0:
            self.trava.unlock()
            Gdk.Display.get_default().sync()
            self.sair(CERTO)
            return False
        self.falhas = self.falhas + 1 if codigo != 1 else 0
        if self.falhas >= 3:  # a conferência daqui está quebrada: o swaylock tenta do jeito dele
            self.sair(3)
            return False
        for t in self.telas.values():
            t.senha.set_editable(True)
        tela.senha.set_text("")
        tela.campo.add_css_class("errado")
        tela.erro.set_text((aviso.splitlines() or [""])[-1][:90] or ("Senha ou PIN incorreto" if codigo == 1 else "Não consegui conferir. Tente de novo"))
        tela.senha.grab_focus_without_selecting()
        self.mexeu()
        return False

    # ---- sistema ----
    def pedir(self, con, nome, caminho, iface, metodo, args=None, feito=None):
        if con is None:
            return
        def veio(c, r):
            try:
                v = c.call_finish(r).unpack()
            except GLib.Error:
                v = None
            if feito:
                feito(v)
        con.call(nome, caminho, iface, metodo, args, None, Gio.DBusCallFlags.NO_AUTO_START, 1500, None, veio)

    def ver_teclado(self):
        def veio(v):
            self.idiomas = v[0] if v else []
            self.pedir(self.ses, "org.kde.keyboard", "/Layouts", "org.kde.KeyboardLayouts", "getLayout", None, mostra)
        def mostra(v):
            nome = "PT-BR"
            if v and v[0] < len(self.idiomas) and len(self.idiomas) > 1:
                nome = str(self.idiomas[v[0]][0]).upper()[:6]
                nome = "PT-BR" if nome == "BR" else nome
            for t in self.telas.values():
                t.lingua.rotulo.set_text(nome)
        self.pedir(self.ses, "org.kde.keyboard", "/Layouts", "org.kde.KeyboardLayouts", "getLayoutsList", None, veio)

    def trocar_teclado(self):
        self.pedir(self.ses, "org.kde.keyboard", "/Layouts", "org.kde.KeyboardLayouts", "switchToNextLayout", None, lambda _v: self.ver_teclado())

    def trocar_pessoa(self):
        try:
            sis = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        except GLib.Error:
            sis = None
        def veio(v):
            if v is None:
                for t in self.telas.values():
                    t.erro.set_text("Não consegui abrir a tela de login")
        if sis is None:
            veio(None)
        self.pedir(sis, "org.freedesktop.DisplayManager", self.troca, "org.freedesktop.DisplayManager.Seat", "SwitchToGreeter", None, veio)

    # ---- música ----
    def tocador(self, metodo):
        if self.nome_mpris:
            self.pedir(self.ses, self.nome_mpris, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", metodo, None, lambda _v: GLib.timeout_add(250, lambda: self.ver_musica() and False))

    def ver_musica(self):
        def nomes(v):
            todos = [n for n in (v[0] if v else []) if n.startswith("org.mpris.MediaPlayer2.")][:8]
            falta, achados = [len(todos)], []
            if not todos:
                self.nome_mpris, self.faixa = None, None
                self.mostrar_musica()
            for n in todos:
                def veio(v, n=n):
                    falta[0] -= 1
                    if v:
                        achados.append((n, v[0]))
                    if not falta[0]:
                        escolhe(achados)
                self.pedir(self.ses, n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", ("org.mpris.MediaPlayer2.Player",)), veio)
        def escolhe(achados):
            self.nome_mpris, self.faixa = None, None
            for n, p in sorted(achados, key=lambda a: a[1].get("PlaybackStatus") != "Playing"):
                m = p.get("Metadata") or {}
                t = str(m.get("xesam:title") or "")
                if t and p.get("PlaybackStatus") in ("Playing", "Paused"):
                    a = m.get("xesam:artist") or ""
                    self.nome_mpris, self.faixa = n, (t, ", ".join(map(str, a)) if isinstance(a, (list, tuple)) else str(a), p["PlaybackStatus"] == "Playing")
                    break
            self.mostrar_musica()
        self.pedir(self.ses, "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames", None, nomes)

    faixa = None

    def mostrar_musica(self):
        for t in self.telas.values():
            t.musica.set_visible(bool(self.faixa))
            if self.faixa:
                t.faixa.set_text(self.faixa[0])
                t.artista.set_text(self.faixa[1])
                t.artista.set_visible(bool(self.faixa[1]))
                t.pausa.icone.trocar("pausar" if self.faixa[2] else "tocar")


def erro_fatal(*a):
    """Um erro não tratado encerra: melhor o swaylock do que uma tela que não responde."""
    sys.__excepthook__(*a)
    sys.stderr.flush()
    os._exit(1)


if __name__ == "__main__":
    sys.excepthook = erro_fatal
    signal.signal(signal.SIGTERM, signal.SIG_IGN)  # um "pkill" comum não tira a tela
    if not Gtk.init_check() or not Trava.is_supported():
        sys.exit(1)
    codigo = Bloqueio().rodar()
    sys.stderr.flush()
    os._exit(codigo)
