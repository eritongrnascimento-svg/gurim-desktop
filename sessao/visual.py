"""A aparência comum das peças do Gurim Desktop: janela com vidro, translúcido ou opaco, menus e listas iguais aos do Gurim Files.

As cores são as do gurim_motor e o fundo é o do gurim_aparencia: a mesma escolha de todos os apps do Gurim, trocada na hora.
"""
import sys
sys.path.insert(0, "/usr/lib/gurim")
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402
import gurim_motor as M  # noqa: E402
try:
    import gurim_aparencia as AP
except Exception:  # sem ela o painel ainda abre, com fundo de uma cor só
    AP = None

CSS = """
/* O GTK chama a caixa de "dialog" ou "messagedialog", nunca de "window": por isso as regras usam só a classe. A barra e o corpo têm de ser opacos
   e da mesma cor. A caixa avisa ao compositor que é opaca, e uma barra translúcida saía com outro tom e com defeito nos cantos. */
dialog, messagedialog, window.dialog, .dm-dialogo { background-color: @m_opaco; background-image: none; color: @m_texto; }
dialog .dialog-vbox, messagedialog .dialog-vbox, window.dialog .dialog-vbox, .dm-dialogo > box, .dm-dialogo .dialog-action-area { background: none; }
dialog.csd .titlebar, dialog.csd headerbar, messagedialog.csd .titlebar, messagedialog.csd headerbar, .dm-dialogo.csd .titlebar, .dm-dialogo.csd headerbar {
    background-color: @m_opaco; background-image: none; border: none; box-shadow: none; min-height: 48px; padding: 0 12px;
}
window.popup, window.popup decoration { background: transparent; box-shadow: none; border-radius: 8px; }
menu, .menu, .context-menu { background-color: @dm_menu; background-image: none; color: @m_texto; border: 1px solid @m_linha2; border-radius: 8px; padding: 6px; }
menu menuitem { min-height: 24px; min-width: 190px; padding: 3px 9px; margin: 0; border: none; border-radius: 4px; background: none; color: @m_texto; text-shadow: none; box-shadow: none; }
menu menuitem image { color: @m_suave; }
menu menuitem:hover { background-color: @dm_passar; background-image: none; color: @m_texto; box-shadow: inset 2px 0 @gm_destaque; }
menu menuitem:disabled, menu menuitem:disabled label, menu menuitem:disabled image { color: @m_fraco; }
menu menuitem label.dm-tecla { color: @m_fraco; }
menu separator { background-color: @m_linha; min-height: 1px; margin: 5px 4px; }
menu > arrow { background-color: @dm_menu; color: @m_suave; border: none; min-height: 20px; }
popover.dm, popover.dm.background { background-color: @dm_menu; background-image: none; color: @m_texto; border: 1px solid @m_linha2; border-radius: 8px; padding: 6px; box-shadow: 0 4px 14px rgba(0,0,0,.30); }
popover.dm button { background: none; border: none; box-shadow: none; text-shadow: none; border-radius: 4px; padding: 5px 9px; min-height: 20px; color: @m_texto; }
popover.dm button:hover, popover.dm button:focus { background-color: @dm_passar; box-shadow: inset 2px 0 @m_destaque; outline: none; }
popover.dm scrolledwindow, popover.dm viewport { background: none; border: none; }
button.dm-escolha { background-image: none; background-color: transparent; color: @m_texto; border: 1px solid @m_linha2; border-radius: 4px; padding: 5px 10px; box-shadow: none; text-shadow: none; }
button.dm-escolha:hover, button.dm-escolha:checked { background-color: @m_card2; }
"""
BASE = """@define-color gm_destaque @m_destaque;
button.text-button { background-image: none; background-color: transparent; color: @m_texto; border: 1px solid @m_linha2; border-radius: 4px; padding: 5px 13px; box-shadow: none; text-shadow: none; }
button.text-button:hover, button.text-button:focus { background-color: @m_card2; }
button.text-button:disabled { color: @m_fraco; }
button.text-button.suggested-action { background-color: @m_destaque; border-color: @m_destaque; color: @m_sobre_destaque; }
"""
# Tema GTK vazio ou estragado na pasta da pessoa: sem estas medidas o campo de busca ficava espremido e a barra de tamanho sumia.
MEDIDAS = """
entry { min-height: 32px; padding: 0 8px; border: 1px solid @m_linha2; border-radius: 4px; }
scale { min-height: 18px; min-width: 18px; padding: 6px; }
scale trough { min-height: 4px; min-width: 4px; background-color: @m_linha2; border-radius: 2px; }
scale highlight { min-height: 4px; min-width: 4px; background-color: @m_destaque; border-radius: 2px; }
scale slider { min-height: 16px; min-width: 16px; margin: -6px; background-color: @m_texto; border-radius: 8px; }
"""
_feito = {"cores": None}


def _tema_vazio():
    """O tema GTK dá altura mínima a todo campo de texto. Sem ela, não há tema de verdade."""
    e = Gtk.Entry()
    c = e.get_style_context()
    return not c.get_property("min-height", Gtk.StateFlags.NORMAL) and not c.get_padding(Gtk.StateFlags.NORMAL).top


def _cores(*_):
    escuro = M.escuro()
    _feito["cores"].load_from_data((
        "@define-color dm_menu " + ("mix(@m_opaco, white, 0.036)" if escuro else "white") + ";\n"
        "@define-color dm_passar " + ("mix(@m_opaco, white, 0.14)" if escuro else "mix(white, #1F3F8F, 0.12)") + ";\n").encode())


def ligar(css=""):
    """Uma vez por processo: cores, menus e o CSS da peça."""
    tela = Gdk.Screen.get_default()
    if _feito["cores"] is None:
        if AP is not None:  # "Usar tema do sistema" é do Plasma: aqui as cores dele ficam paradas no último uso e misturavam claro com escuro
            AP._plasma_vale = lambda: False
        vazio = _tema_vazio()
        M.aplicar(None)
        if vazio:
            m = Gtk.CssProvider()
            m.load_from_data(MEDIDAS.encode())
            Gtk.StyleContext.add_provider_for_screen(tela, m, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION - 1)
        _feito["cores"] = Gtk.CssProvider()
        base = Gtk.CssProvider()
        base.load_from_data(BASE.encode())
        Gtk.StyleContext.add_provider_for_screen(tela, base, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION - 1)
        _cores()
        M.ao_mudar(_cores)
        Gtk.StyleContext.add_provider_for_screen(tela, _feito["cores"], Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION - 1)
        try:  # a cor de destaque escolhida e as chaves e campos no tema
            AP._ligar_menus("motor")
        except Exception:
            pass
        menus = Gtk.CssProvider()
        menus.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_screen(tela, menus, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
    if css:
        p = Gtk.CssProvider()
        p.load_from_data(css.encode())
        Gtk.StyleContext.add_provider_for_screen(tela, p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def dialogo(d, titulo=None):
    """A barra e as cores do Gurim numa caixa de perguntas, com os botões do mesmo lado das outras janelas."""
    barra = Gtk.HeaderBar(show_close_button=True)
    if titulo:
        d.set_title(titulo)
    r = Gtk.Label(label=d.get_title())
    r.get_style_context().add_class("dm-titulo-janela")
    barra.set_custom_title(r)
    barra.show_all()
    d.set_titlebar(barra)
    d.get_style_context().add_class("dm-dialogo")
    d.get_style_context().add_class("dc")
    return d


def janela(j, conteudo, titulo, icone, classe):
    """Barra do Gurim, cantos redondos e o fundo escolhido (vidro, translúcido ou opaco) na janela inteira."""
    j.get_style_context().add_class(classe)
    barra = Gtk.HeaderBar(show_close_button=True)
    t = Gtk.Box(spacing=10)
    t.add(Gtk.Image(icon_name=icone, pixel_size=20))
    r = Gtk.Label(label=titulo)
    r.get_style_context().add_class("dm-titulo-janela")
    t.add(r)
    barra.pack_start(t)
    barra.set_custom_title(Gtk.Label())
    try:
        AP.preparar(j, barra, classe, menus="motor")
        AP.adicionar(j, conteudo)
    except Exception as e:
        print("aparência:", repr(e), file=sys.stderr)
        if j.get_child() is None:
            if j.get_titlebar() is None:
                j.set_titlebar(barra)
            j.add(conteudo)
    return barra


def item(menu, nome, f=None, icone="", tecla="", ligado=True, marca=None):
    """Um item como os do Files: ícone, nome e tecla. marca=True ou False mostra se está ligado."""
    if nome is None:
        i = Gtk.SeparatorMenuItem()
        menu.append(i)
        return i
    i = Gtk.MenuItem()
    c = Gtk.Box(spacing=10)
    if marca is not None:
        icone = "object-select" if marca else ""
    figura = Gtk.Image(icon_name=icone + "-symbolic" if icone else None, pixel_size=16)
    figura.set_size_request(16, 16)
    c.add(figura)
    c.pack_start(Gtk.Label(label=nome, xalign=0), True, True, 0)
    if tecla:
        r = Gtk.Label(label=tecla, margin_start=18)
        r.get_style_context().add_class("dm-tecla")
        c.pack_end(r, False, False, 0)
    i.add(c)
    i.get_accessible().set_name(nome)
    if f:
        i.connect("activate", lambda _i: f())
    i.set_sensitive(ligado)
    menu.append(i)
    return i


class Escolha(Gtk.MenuButton):
    """Lista de opções que nunca passa da janela: a parte que não cabe rola."""
    def __init__(self, opcoes, atual, f, largura=24):
        super().__init__(valign=Gtk.Align.CENTER)
        self.opcoes, self.atual, self.f, self.botoes = list(opcoes), atual, f, []
        if atual not in [o[0] for o in self.opcoes]:  # um valor desconhecido aparece como está, sem ser trocado
            self.opcoes.insert(0, (atual, str(atual) if atual not in (None, "") else "Padrão"))
        self.get_style_context().add_class("dm-escolha")
        c = Gtk.Box(spacing=8)
        self.texto = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=largura or 24)
        c.pack_start(self.texto, True, True, 0)
        c.pack_end(Gtk.Image.new_from_icon_name("pan-down-symbolic", Gtk.IconSize.MENU), False, False, 0)
        self.add(c)
        self.caixa = Gtk.Popover(position=Gtk.PositionType.BOTTOM)
        self.caixa.get_style_context().add_class("dm")
        self.rol = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, propagate_natural_width=True)
        lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for v, t in self.opcoes:
            b = Gtk.Button()
            x = Gtk.Box(spacing=10)
            x.add(Gtk.Image(icon_name="object-select-symbolic", pixel_size=14, opacity=0))
            x.pack_start(Gtk.Label(label=t, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=44), True, True, 0)
            b.add(x)
            b.connect("clicked", lambda _b, v=v: self.usar(v))
            lista.add(b)
            self.botoes.append((v, b, x.get_children()[0]))
        self.rol.add(lista)
        self.caixa.add(self.rol)
        self.rol.show_all()
        self.set_popover(self.caixa)
        self.caixa.connect("show", self.abriu)
        self.mostrar()

    def mostrar(self):
        self.texto.set_text(next(t for v, t in self.opcoes if v == self.atual))
        for v, _b, i in self.botoes:
            i.set_opacity(v == self.atual)

    def abriu(self, _p):
        """Abre para o lado com mais espaço e só até a borda da janela."""
        topo = self.get_toplevel()
        dentro = topo.get_child() if isinstance(topo, Gtk.Window) and topo.get_child() else topo  # sem a sombra da janela
        y = self.translate_coordinates(dentro, 0, 0)[1]
        acima, abaixo = y - 30, dentro.get_allocated_height() - y - self.get_allocated_height() - 40
        self.caixa.set_position(Gtk.PositionType.BOTTOM if abaixo >= min(260, acima) else Gtk.PositionType.TOP)
        self.rol.set_max_content_height(max(90, min(420, max(acima, abaixo) if abaixo < min(260, acima) else abaixo)))
        b = next(b for v, b, _i in self.botoes if v == self.atual)

        def ver():
            b.grab_focus()
            p = b.translate_coordinates(self.rol.get_child(), 0, 0)
            if p:
                a = self.rol.get_vadjustment()
                a.set_value(max(0, a.get_value() + p[1] - a.get_page_size() / 2))
            return False
        GLib.timeout_add(60, ver)

    def usar(self, v):
        self.caixa.popdown()
        if v != self.atual:
            self.atual = v
            self.mostrar()
            self.f(v)
