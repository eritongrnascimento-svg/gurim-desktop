"""Pecinhas da janela do Gurim Safe: cores e fundo do gurim_motor e do gurim_aparencia, iguais aos dos outros apps do Gurim."""
import os
import re
import sys

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango  # noqa: E402

sys.path.insert(1, "/usr/lib/gurim")
import gurim_aparencia as AP  # noqa: E402
import gurim_motor as M  # noqa: E402

ICONES = next((p for p in ("/usr/share/gurim-safe/icones", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "icones")) if os.path.isdir(p)), "")
CORES = ("#3a63c9", "#1d7a4f", "#a6532a", "#6b46b8", "#b03a5b", "#23788a", "#7a6412", "#44506e", "#2b6d9e", "#8d3b91")

CSS = """
@define-color gurim_fundo @m_opaco;
@define-color placeholder_text_color @m_fraco;
.gsafe { background-color: @gurim_fundo; color: @m_texto; }
.gsafe headerbar { background-image: none; background-color: @gurim_fundo; border: none; box-shadow: none; min-height: 44px; padding: 0 12px; }
.gsafe label { color: @m_texto; }
.gsafe .gs-titulo-janela { font-weight: 600; }
.gsafe label.gs-rot { font-family: "JetBrains Mono", monospace; font-size: 7.5pt; letter-spacing: 2px; color: @m_fraco; }
.gsafe label.gs-suave { color: @m_suave; } .gsafe label.gs-fraco { color: @m_fraco; } .gsafe label.gs-peq { font-size: 9pt; }
.gsafe label.gs-forte { font-weight: 600; } .gsafe label.gs-mono { font-family: "JetBrains Mono", monospace; }
.gsafe label.gs-h1 { font-size: 19pt; font-weight: 800; } .gsafe label.gs-h2 { font-size: 15pt; font-weight: 800; }
.gsafe label.gs-valor { font-size: 11.5pt; } .gsafe label.gs-codigo { font-family: "JetBrains Mono", monospace; font-size: 16pt; letter-spacing: 3px; color: @gm_destaque; }
.gsafe label.gs-recupera { font-family: "JetBrains Mono", monospace; font-size: 15pt; font-weight: 700; letter-spacing: 1px; }
.gsafe label.gs-ok, .gsafe image.gs-ok { color: @m_ok; } .gsafe label.gs-aviso, .gsafe image.gs-aviso { color: @m_aviso; } .gsafe label.gs-perigo, .gsafe image.gs-perigo { color: @m_perigo; }
.gsafe image { color: @m_texto; } .gsafe image.gs-tom { color: @gm_destaque; }
.gs-ini { border-radius: 6px; } .gsafe .gs-ini label { color: white; font-weight: 700; }

.gs-lateral { border-right: 1px solid @m_linha; padding: 10px 0; }
.gsafe button.gs-lat { background: none; border: none; border-radius: 0; box-shadow: none; text-shadow: none; padding: 5px 12px 5px 16px; min-height: 22px; }
.gsafe button.gs-lat:hover, .gsafe button.gs-lat:focus { background-color: @m_card2; }
.gsafe button.gs-lat.on { background-color: alpha(@gm_destaque, 0.13); box-shadow: inset 2px 0 @gm_destaque; }
.gsafe button.gs-lat label { color: @m_suave; } .gsafe button.gs-lat.on label { color: @m_texto; font-weight: 600; } .gsafe button.gs-lat image { color: @m_suave; } .gsafe button.gs-lat.on image { color: @gm_destaque; }
.gsafe button.gs-lat label.gs-conta { font-family: "JetBrains Mono", monospace; font-size: 8pt; color: @m_fraco; font-weight: 400; } .gsafe button.gs-lat label.gs-conta.gs-aviso { color: @m_aviso; }
.gsafe label.gs-tecla { font-family: "JetBrains Mono", monospace; font-size: 7.5pt; border: 1px solid @m_linha2; border-radius: 3px; padding: 1px 5px; color: @m_fraco; }

.gs-lista { border-right: 1px solid @m_linha; }
.gsafe list, .gsafe scrolledwindow, .gsafe viewport { background: transparent; border: none; }
.gsafe list row { background: transparent; border-top: 1px solid @m_linha; padding: 0; outline: none; }
.gsafe list row:hover { background-color: @m_card2; } .gsafe list row:selected { background-color: alpha(@gm_destaque, 0.13); box-shadow: inset 2px 0 @gm_destaque; }
.gsafe list row:focus { box-shadow: inset 2px 0 @gm_destaque; }

.gs-card, .gsafe scrolledwindow.gs-card { background-color: @m_card; border: 1px solid @m_linha; border-radius: 4px; }
.gs-linha { border-top: 1px solid @m_linha; } .gs-linha.p { border-top: none; }
.gs-barra { background-color: alpha(@gm_destaque, 0.10); border: 1px solid alpha(@gm_destaque, 0.45); border-radius: 4px; padding: 8px 12px; } .gs-barra.erro { background-color: alpha(@m_perigo, 0.10); border-color: alpha(@m_perigo, 0.5); }

.gsafe button.gs-bt { background-image: none; background-color: transparent; color: @m_texto; border: 1px solid @m_linha2; border-radius: 4px; padding: 5px 13px; min-height: 22px; box-shadow: none; text-shadow: none; }
.gsafe button.gs-bt:hover, .gsafe button.gs-bt:focus { background-color: @m_card2; border-color: alpha(@gm_destaque, 0.6); } .gsafe button.gs-bt:disabled { opacity: 0.45; }
.gsafe button.gs-bt.so { padding: 5px 8px; }
.gsafe button.gs-bt.pr { background-color: @gm_destaque; border-color: @gm_destaque; } .gsafe button.gs-bt.pr label, .gsafe button.gs-bt.pr image { color: @gs_sobre; font-weight: 600; } .gsafe button.gs-bt.pr:hover, .gsafe button.gs-bt.pr:focus { background-color: shade(@gm_destaque, 1.10); box-shadow: 0 0 0 2px alpha(@gm_destaque, 0.35); }
.gsafe button.gs-bt.perigo label { color: @m_perigo; } .gsafe button.gs-bt.perigo:hover { border-color: @m_perigo; }
.gsafe button.gs-seg { background: none; border: 1px solid @m_linha2; border-radius: 0; box-shadow: none; text-shadow: none; padding: 4px 12px; } .gsafe button.gs-seg:checked { background-color: alpha(@gm_destaque, 0.16); box-shadow: inset 0 -2px @gm_destaque; }
.gsafe button.gs-link { background: none; border: none; box-shadow: none; padding: 2px 0; } .gsafe button.gs-link label { color: @gm_destaque; } .gsafe button.gs-link:hover label, .gsafe button.gs-link:focus label { text-decoration-line: underline; }
.gsafe entry, .gsafe textview, .gsafe textview text { background-image: none; background-color: @m_campo; color: @m_texto; caret-color: @m_texto; }
.gsafe entry { border: 1px solid @m_linha2; border-radius: 4px; box-shadow: none; padding: 4px 10px; min-height: 28px; } .gsafe entry:focus { border-color: @gm_destaque; } .gsafe entry.gs-mono { font-family: "JetBrains Mono", monospace; font-size: 9.5pt; }
.gsafe .gs-texto { border: 1px solid @m_linha2; border-radius: 4px; padding: 6px 8px; background-color: @m_campo; } .gsafe .gs-texto textview, .gsafe .gs-texto textview text { background: none; }
.gsafe label.gs-chip { font-family: "JetBrains Mono", monospace; font-size: 7pt; letter-spacing: 1px; border: 1px solid alpha(@m_ok, 0.6); border-radius: 3px; padding: 1px 5px; color: @m_ok; } .gsafe label.gs-chip.nao { border-color: alpha(@m_perigo, 0.7); color: @m_perigo; }
.gsafe levelbar block, .gsafe progressbar trough, .gsafe progressbar progress { min-height: 4px; border-radius: 3px; border: none; background-image: none; }
.gsafe progressbar trough { background-color: @m_linha2; } .gsafe progressbar progress { background-color: @gm_destaque; }
.gs-forca { border-radius: 3px; background-color: @m_linha2; } .gs-forca.n1 { background-color: @m_perigo; } .gs-forca.n2 { background-color: @m_aviso; } .gs-forca.n3, .gs-forca.n4 { background-color: @m_ok; }
window.gsafe.gs-frente { background-color: alpha(#050a18, 0.55); }
.gs-veu { background-color: alpha(#050a18, 0.62); }
.gs-folha { background-color: @m_opaco; border: 1px solid @m_linha2; border-radius: 10px; box-shadow: 0 12px 34px rgba(0,0,0,.40); }
"""


def ligar():
    """Uma vez por processo."""
    M.aplicar(None)
    tela = Gdk.Screen.get_default()
    AP._ligar_menus("motor")
    cores = Gtk.CssProvider()

    def por(*_):
        d = AP.cor_escolhida() if hasattr(AP, "cor_escolhida") else None
        cores.load_from_data((f"@define-color gm_destaque {d or '@m_destaque'};\n@define-color gs_sobre {AP.texto_sobre(d) if d else '@m_sobre_destaque'};\n").encode())
    por()
    M.ao_mudar(por)
    AP.ao_mudar_fundo(por)
    Gtk.StyleContext.add_provider_for_screen(tela, cores, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
    p = Gtk.CssProvider()
    p.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(tela, p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def classe(w, nomes):
    for n in nomes.split():
        w.get_style_context().add_class(n)
    return w


_svg = {}


class Icone(Gtk.Image):
    """Um desenho do Lucide na cor do texto em volta, nítido em qualquer escala."""

    def __init__(self, nome, tam=17, classes=""):
        super().__init__(valign=Gtk.Align.CENTER)
        self.nome, self.tam, self._feito = nome, tam, None
        classe(self, classes)
        self.set_size_request(tam, tam)
        self.connect("style-updated", self._pintar)
        self.connect("notify::scale-factor", self._pintar)
        self._pintar()

    def trocar(self, nome):
        self.nome = nome
        self._pintar()

    def _pintar(self, *_):
        c = self.get_style_context().get_color(self.get_state_flags())
        cor = "#%02x%02x%02x" % tuple(round(x * 255) for x in (c.red, c.green, c.blue))
        k = (self.nome, cor, round(c.alpha, 2), self.get_scale_factor())
        if k == self._feito:
            return
        self._feito = k
        if self.nome not in _svg:
            try:
                with open(os.path.join(ICONES, self.nome + ".svg")) as f:
                    _svg[self.nome] = f.read()
            except OSError:
                _svg[self.nome] = ""
        n = self.tam * k[3]
        t = re.sub(r'(?<=\s)(width|height)="24"', lambda m: f'{m[1]}="{n}"', _svg[self.nome]).replace("currentColor", cor).replace('stroke-width="2"', f'stroke-width="1.6" stroke-opacity="{k[2]}"')
        try:
            pb = GdkPixbuf.Pixbuf.new_from_stream(Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(t.encode())), None)
            self.set_from_surface(Gdk.cairo_surface_create_from_pixbuf(pb, k[3], None))
        except GLib.Error:
            self.clear()


def rotulo(t="", classes="", quebra=False, corta=False, x=0.0, larg=None):
    if not quebra and ("gs-rot" in classes or "gs-chip" in classes):  # com letras espaçadas o GTK reserva uma linha a mais por causa dos espaços
        t = t.replace(" ", "\u00a0")
    r = Gtk.Label(label=t, xalign=x)
    if quebra:
        r.set_line_wrap(True)
        r.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        r.set_max_width_chars(larg or 40)
    if corta:
        r.set_ellipsize(Pango.EllipsizeMode.END)
        if larg:
            r.set_max_width_chars(larg)
    if "gs-chip" in classes:
        r.set_valign(Gtk.Align.CENTER)
    return classe(r, classes)


def caixa(*filhos, v=False, esp=8, m=0, classes="", **k):
    c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if v else Gtk.Orientation.HORIZONTAL, spacing=esp, **k)
    if m:
        c.set_border_width(m)
    for f in filhos:
        if f is None:
            c.pack_start(Gtk.Label(), True, True, 0)  # espaço que estica
        elif isinstance(f, tuple):
            c.pack_start(f[0], True, True, 0)
        else:
            c.pack_start(f, False, False, 0)
    return classe(c, classes)


def botao(t="", f=None, tipo="", ic=None, dica=None):
    b = Gtk.Button(valign=Gtk.Align.CENTER)
    c = caixa(esp=7, halign=Gtk.Align.CENTER)
    if ic:
        b.icone = Icone(ic, 16)
        c.add(b.icone)
    if t:
        b.texto = Gtk.Label(label=t)
        c.add(b.texto)
    b.add(c)
    classe(b, "gs-bt " + tipo + (" so" if not t else ""))
    if dica:
        b.set_tooltip_text(dica)
    if t or dica:
        b.get_accessible().set_name(t or dica)
    if f:
        b.connect("clicked", lambda *_: f())
    return b


def ligacao(t, f):
    b = Gtk.Button(label=t, halign=Gtk.Align.START)
    classe(b, "gs-link")
    b.connect("clicked", lambda *_: f())
    return b


def chave(ligada, f, nome=""):
    s = Gtk.Switch(active=ligada, valign=Gtk.Align.CENTER)
    s.get_accessible().set_name(nome)
    s.connect("notify::active", lambda s, _p: f(s.get_active()))
    return s


def escolha(opcoes, atual, f, nome=""):
    c = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
    for v, t in opcoes:
        c.append(str(v), t)
    c.set_active_id(str(atual))
    c.get_accessible().set_name(nome)
    c.connect("changed", lambda c: f(next(v for v, _t in opcoes if str(v) == c.get_active_id())))
    return c


def linha(ic, titulo, sub="", fim=None, primeira=False, alt=50):
    t = caixa(rotulo(titulo, "gs-forte", corta=True), v=True, esp=1, valign=Gtk.Align.CENTER)
    if sub:
        t.add(rotulo(sub, "gs-suave gs-peq", corta=True))
        t.set_tooltip_text(sub if len(sub) > 60 else None)
    c = caixa(*([Icone(ic, 17, "gs-tom")] if isinstance(ic, str) and ic else [ic] if ic else []), (t,), esp=12, classes="gs-linha" + (" p" if primeira else ""))
    if fim:
        fim.set_valign(Gtk.Align.CENTER)
        c.pack_end(fim, False, False, 0)
    c.set_size_request(-1, alt)
    return c


def card(titulo, *filhos, m=14, esp=0):
    c = caixa(v=True, esp=esp, m=m)
    if titulo:
        r = rotulo(titulo.upper(), "gs-rot")
        r.set_margin_bottom(6)
        c.add(r)
    for f in filhos:
        c.pack_start(f[0] if isinstance(f, tuple) else f, isinstance(f, tuple), isinstance(f, tuple), 0)
    e = Gtk.EventBox()
    e.add(c)
    return classe(e, "gs-card")


def inicial(nome, tam=34, icone=None):
    """O ícone do programa, ou a primeira letra numa cor que é sempre a mesma para o mesmo nome."""
    if icone:
        i = Gtk.Image(valign=Gtk.Align.CENTER)
        i.set_from_gicon(icone, Gtk.IconSize.DND)
        i.set_pixel_size(tam)
        return i
    e = Gtk.EventBox(valign=Gtk.Align.CENTER)
    e.set_size_request(tam, tam)
    letra = next((c for c in nome if c.isalnum()), "?").upper()
    r = Gtk.Label()
    r.set_markup(f'<span size="{int(tam * 0.36) * 1024}">{GLib.markup_escape_text(letra)}</span>')
    e.add(r)
    p = Gtk.CssProvider()
    p.load_from_data(b".gs-ini { background-color: %s; }" % CORES[sum(nome.encode()) % len(CORES)].encode())
    e.get_style_context().add_provider(p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 3)
    return classe(e, "gs-ini")


class Forca(Gtk.Box):
    def __init__(self):
        super().__init__(spacing=5, valign=Gtk.Align.CENTER)
        self.b = []
        for _ in range(4):
            i = Gtk.EventBox(valign=Gtk.Align.CENTER)
            i.set_size_request(34, 5)
            self.b.append(classe(i, "gs-forca"))
            self.add(i)
        self.t = rotulo("", "gs-peq gs-suave")
        self.t.set_margin_start(6)
        self.add(self.t)

    def por(self, n, texto):
        for k, i in enumerate(self.b, 1):
            for x in range(1, 5):
                i.get_style_context().remove_class(f"n{x}")
            if k <= n:
                classe(i, f"n{n}")
        self.t.set_text(texto)
        return self


def rolar(w):
    s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
    s.add(w)
    return s


def senha(f=None, dica="", ver=True):
    """Campo de senha com o olho para mostrar."""
    e = Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD, input_hints=Gtk.InputHints.NO_SPELLCHECK | Gtk.InputHints.PRIVATE if hasattr(Gtk.InputHints, "PRIVATE") else Gtk.InputHints.NO_SPELLCHECK, placeholder_text=dica, hexpand=True)
    e.get_accessible().set_name(dica or "Senha")
    if f:
        e.connect("activate", lambda *_: f())
    if not ver:
        return e, e
    b = botao(ic="eye", dica="Mostrar")
    b.set_valign(Gtk.Align.FILL)

    def olho(*_):
        v = not e.get_visibility()
        e.set_visibility(v)
        b.icone.trocar("eye-off" if v else "eye")
        b.set_tooltip_text("Esconder" if v else "Mostrar")
    b.connect("clicked", olho)
    return e, caixa((e,), b, esp=6)


def campo(nome, w):
    r = rotulo(nome.upper(), "gs-rot")
    return caixa(r, w, v=True, esp=5, valign=Gtk.Align.START)


def janela(j, conteudo, titulo="Gurim Safe"):
    classe(j, "gsafe")
    if getattr(j, "na_frente", None):  # um cartão no meio, com o resto escurecido, igual ao pedido de senha do sistema
        v = j.get_screen().get_rgba_visual()
        if v:
            j.set_visual(v)
        classe(j, "gs-frente")
        c = classe(Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, hexpand=True, vexpand=True), "gs-folha")
        c.set_size_request(*j.na_frente)
        c.pack_start(conteudo, True, True, 0)
        j.add(c)
        return
    barra = Gtk.HeaderBar(show_close_button=True)
    t = caixa(Gtk.Image(icon_name="gurim-safe", pixel_size=20), rotulo(titulo, "gs-titulo-janela"), esp=10)
    barra.pack_start(t)
    barra.set_custom_title(Gtk.Label())
    barra.show_all()
    AP.preparar(j, barra, "gsafe", menus="motor")
    AP.adicionar(j, conteudo)


def util(j, larg, alt):
    """O tamanho pedido, sem passar da área livre da tela."""
    d = Gdk.Display.get_default()
    a = (d.get_primary_monitor() or d.get_monitor(0)).get_workarea()
    return min(larg, a.width - 24), min(alt, a.height - 64)  # 40 são da barra de título
