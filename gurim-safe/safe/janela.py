"""A janela do Gurim Safe. É o único processo que abre as senhas da pessoa, e só enquanto ela está aberta."""
import json
import os
import resource
import sys
import threading
import time

import gi
from . import ui as U
from .ui import Gdk, Gio, GLib, Gtk, Icone, Pango, botao, caixa, campo, card, chave, classe, escolha, ligacao, linha, rotulo

from . import VERSAO, ajustes as A, cofre as C, gerador as G, pessoal as P, quem as Q, sessao as X, trazer as Z
from .servico import falar

ID = "cloud.gurimos.Safe"
LATERAL = (("senhas", "key-round", "Senhas"), ("notas", "sticky-note", "Notas secretas"), ("codigos", "timer", "Códigos de 6 dígitos"), ("favoritos", "star", "Favoritos"))
CUIDAR = (("saude", "shield-check", "Saúde das senhas"), ("programas", "app-window", "Programas"), ("copias", "history", "Cópias"))
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()


def fazer(f, certo, errado):
    """Trabalho demorado fora da tela: ela nunca trava."""
    def roda():
        try:
            r, e = f(), None
        except Exception as x:
            r, e = None, x
        GLib.idle_add(lambda: (certo(r) if e is None else errado(e)) and False)
    threading.Thread(target=roda, daemon=True).start()


def texto_do_erro(e):
    if isinstance(e, C.ErroCofre):
        return str(e)
    print("gurim-safe:", repr(e), file=sys.stderr)
    return "Não deu certo. Tente de novo."


def ha(quando):
    d = max(0, time.time() - quando)
    for s, um, n in ((31536000, "ano", "anos"), (2592000, "mês", "meses"), (86400, "dia", "dias"), (3600, "hora", "horas"), (60, "minuto", "minutos")):
        if d >= s:
            k = int(d // s)
            return f"há {k} {um if k == 1 else n}"
    return "agora"


def data(t):
    x = time.localtime(t)
    return f"{x.tm_mday} {MESES[x.tm_mon - 1]} {x.tm_year}, {x.tm_hour:02}:{x.tm_min:02}"


def limpar(w):
    for f in w.get_children():
        w.remove(f)
        f.destroy()


def ligar_servico():
    """O serviço sobe sozinho com a sessão. Aqui é para quem acabou de criar o cofre."""
    try:
        Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "StartServiceByName", GLib.Variant("(su)", (ID, 0)), None, 0, 20000, None)
    except GLib.Error as e:
        raise C.ErroCofre("O serviço do Gurim Safe não abriu.") from e


def abrir_servico(codigo):
    try:
        falar({"op": "abrir", "codigo": codigo})
    except C.ErroCofre:
        ligar_servico()
        falar({"op": "abrir", "codigo": codigo})


class Copia:
    """A senha copiada. Vai com a marca que os históricos de cópia respeitam e some sozinha."""
    ALVOS = ("text/plain;charset=utf-8", "UTF8_STRING", "text/plain", "STRING", "x-kde-passwordManagerHint")

    def __init__(self, dono, mudou):
        self.w, self.mudou, self.texto, self.fim, self.relogio = dono, mudou, None, 0, 0
        dono.connect("selection-get", self._dar)
        dono.connect("selection-clear-event", lambda *_: self._sumiu())

    def _dar(self, _w, sel, info, _t):
        if self.texto is None:
            return
        if info == 4:
            sel.set(sel.get_target(), 8, b"secret")
        else:
            sel.set(sel.get_target(), 8, self.texto.encode())

    def por(self, texto, o_que):
        self.texto, self.o_que = texto, o_que
        s = A.ler()["apagar"]
        self.fim = time.monotonic() + s if s else 0
        Gtk.selection_owner_set(self.w, Gdk.SELECTION_CLIPBOARD, Gtk.get_current_event_time())
        Gtk.selection_clear_targets(self.w, Gdk.SELECTION_CLIPBOARD)  # no Wayland os tipos só valem depois de a cópia ter dono
        for n, a in enumerate(self.ALVOS):
            Gtk.selection_add_target(self.w, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern(a, False), n)
        if self.relogio:
            GLib.source_remove(self.relogio)
        self.relogio = GLib.timeout_add(250, self._passa)
        self.mudou()

    def falta(self):
        return max(0, round(self.fim - time.monotonic())) if self.fim else None

    def _passa(self):
        if self.texto is None:
            self.relogio = 0
            return False
        if self.fim and time.monotonic() >= self.fim:
            self.relogio = 0
            self.apagar()
            return False
        self.mudou()
        return True

    def apagar(self):
        if self.texto is not None:
            Gtk.selection_owner_set(None, Gdk.SELECTION_CLIPBOARD, Gdk.CURRENT_TIME)
            self._sumiu()

    def _sumiu(self):
        self.texto = None
        self.mudou()
        return False


# ---- telas de entrada ----

class Entrada(Gtk.Box):
    """Bloqueado: a senha abre. aberto(codigo) é chamado com a chave na mão."""

    def __init__(self, aberto, esqueci, motivo="Digite a senha do computador para abrir."):
        super().__init__(spacing=52, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, border_width=28)
        self.aberto = aberto
        self.pack_start(Gtk.Image(icon_name="gurim-safe", pixel_size=170), False, False, 0)
        nome = (GLib.get_real_name() or "").split(" ")[0]
        self.e, linha_ = U.senha(self.tentar, "Senha")
        self.b = botao("Abrir o cofre", self.tentar, "pr")
        self.b.set_valign(Gtk.Align.FILL)
        self.erro = rotulo("", "gs-perigo", quebra=True, larg=46)
        c = caixa(rotulo(f"COFRE DE {nome.upper()}" if nome and nome != "Unknown" else "SEU COFRE", "gs-rot"), rotulo("Bloqueado", "gs-h1"), rotulo(motivo, "gs-suave", quebra=True, larg=46), v=True, esp=7, valign=Gtk.Align.CENTER)
        c.set_size_request(380, -1)
        linha_.set_margin_top(12)
        for x in (linha_, self.b, self.erro, ligacao("Esqueci a senha: usar o código de recuperação", esqueci), rotulo("O PIN não abre o cofre: ele é curto demais para proteger tudo.", "gs-fraco gs-peq", quebra=True, larg=52)):
            c.pack_start(x, False, False, 0)
        self.pack_start(c, False, False, 0)

    def tentar(self):
        s = self.e.get_text()
        if not s or not self.b.get_sensitive():
            return
        self.b.set_sensitive(False)
        self.b.texto.set_text("Abrindo…")
        self.erro.set_text("")

        def certo(cod):
            self._pronto()
            self.e.set_text("")
            self.aberto(cod)

        def errado(e):
            self._pronto()
            self.erro.set_text("A senha não confere. Se você trocou a senha do computador, use a antiga." if isinstance(e, C.SenhaErrada) else texto_do_erro(e))
            self.e.grab_focus()
            self.e.select_region(0, -1)
        fazer(lambda: C.Chaveiro().abrir(s), certo, errado)

    def _pronto(self):
        self.b.set_sensitive(True)
        self.b.texto.set_text("Abrir o cofre")


class Topo(Gtk.Overlay):
    """O conteúdo e, por cima, a folha (nova senha, confirmação…) com o véu."""

    def __init__(self):
        super().__init__()
        self.fundo = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=120)
        self.add(self.fundo)
        self.folhas = []

    def abrir(self, titulo, corpo, larg=520, fecha=True, foco=None):
        t = caixa(rotulo(titulo, "gs-h2"), None, botao(ic="x", dica="Fechar", f=self.fechar) if fecha else rotulo(), esp=8) if titulo else None
        c = caixa(*([t] if t else []), (corpo,), v=True, esp=14, m=24)
        rol = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=4000)
        rol.add(c)
        cartao = Gtk.EventBox(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, margin=10)
        cartao.add(rol)
        cartao.set_size_request(larg, -1)
        classe(cartao, "gs-folha")
        veu = Gtk.EventBox()
        veu.add(cartao)
        classe(veu, "gs-veu")
        veu.fecha = fecha
        veu.antes = self.get_toplevel().get_focus() if isinstance(self.get_toplevel(), Gtk.Window) else None
        (self.folhas[-1] if self.folhas else self.fundo).set_sensitive(False)
        self.folhas.append(veu)
        self.add_overlay(veu)
        veu.show_all()
        if foco:
            foco.grab_focus()
        else:
            veu.child_focus(Gtk.DirectionType.TAB_FORWARD)
        return veu

    def fechar(self, *_):
        if self.folhas:
            v = self.folhas.pop()
            antes = v.antes
            self.remove(v)
            v.destroy()
            (self.folhas[-1] if self.folhas else self.fundo).set_sensitive(True)
            if antes and antes.get_mapped():
                antes.grab_focus()

    def fechar_todas(self):
        while self.folhas:
            self.fechar()

    def esc(self):
        if self.folhas and self.folhas[-1].fecha:
            self.fechar()
            return True
        return bool(self.folhas)

    def perguntar(self, titulo, texto, sim, f, perigo=False, nao="Cancelar"):
        def vai():
            self.fechar()
            f()
        b = botao(sim, vai, "perigo" if perigo else "pr")
        self.abrir(titulo, caixa(rotulo(texto, "gs-suave", quebra=True, larg=58), caixa(None, botao(nao, self.fechar), b, esp=10), v=True, esp=18), 470, foco=b if not perigo else None)

    def conferir(self, porque, f):
        """Pede a senha do cofre de novo. f(codigo) só com ela certa."""
        def vai():
            if not e.get_text() or not b.get_sensitive():
                return
            b.set_sensitive(False)

            def certo(cod):
                if veu in self.folhas:
                    self.fechar()
                    f(cod)

            def errado(x):
                b.set_sensitive(True)
                erro.set_text("A senha não confere." if isinstance(x, C.SenhaErrada) else texto_do_erro(x))
                e.grab_focus()
            s = e.get_text()
            fazer(lambda: C.Chaveiro().abrir(s), certo, errado)
        e, l = U.senha(vai, "Senha do cofre")
        erro = rotulo("", "gs-perigo")
        b = botao("Continuar", vai, "pr")
        veu = self.abrir("Confirme que é você", caixa(rotulo(porque, "gs-suave", quebra=True, larg=52), l, erro, caixa(None, botao("Cancelar", self.fechar), b, esp=10), v=True, esp=12), 440, foco=e)

    def recuperar(self, f):
        """Esqueci a senha: o código impresso abre e uma senha nova entra no lugar."""
        cod = classe(Gtk.Entry(placeholder_text="XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX", input_hints=Gtk.InputHints.NO_SPELLCHECK), "gs-mono")
        (a, la), (b, lb) = U.senha(dica="Senha nova"), U.senha(dica="De novo")
        erro = rotulo("", "gs-perigo", quebra=True, larg=60)

        def vai():
            if a.get_text() != b.get_text() or not a.get_text():
                return erro.set_text("As duas senhas precisam ser iguais.")
            erro.set_text("")
            ok.set_sensitive(False)
            c, s = cod.get_text(), a.get_text()

            def trabalho():
                k = C.Chaveiro()
                x = k.conferir(c)
                k.trocar_senha(x, s)
                return x

            def certo(x):
                self.fechar()
                f(x)

            def errado(x):
                ok.set_sensitive(True)
                erro.set_text(texto_do_erro(x))
            fazer(trabalho, certo, errado)
        ok = botao("Abrir e trocar a senha", vai, "pr")
        b.connect("activate", lambda *_: vai())
        self.abrir("Código de recuperação", caixa(rotulo("Digite o código do papel que você guardou. Ele abre o cofre e deixa escolher outra senha. Nada do que está guardado se perde.", "gs-suave", quebra=True, larg=66),
                                                  campo("Código", cod), caixa((campo("Senha nova", la),), (campo("De novo", lb),), esp=16, homogeneous=True), erro, caixa(None, botao("Cancelar", self.fechar), ok, esp=10), v=True, esp=14), 600, foco=cod)


# ---- o papel do código ----

def imprimir(janela, codigo, pronto):
    op = Gtk.PrintOperation(n_pages=1, job_name="Código de recuperação do Gurim Safe")

    def pagina(_op, ctx, _n):
        cr, larg = ctx.get_cairo_context(), ctx.get_width()
        y = 0
        for t, fonte, esp in (("Gurim Safe", "Sans Bold 24", 8), ("Código de recuperação", "Sans 15", 30), (codigo[:19], "JetBrains Mono, Monospace Bold 20", 4), (codigo[20:], "JetBrains Mono, Monospace Bold 20", 30),
                              (f"Impresso em {time.strftime('%d/%m/%Y')}, neste computador: {GLib.get_host_name()}.", "Sans 11", 14),
                              ("Este código abre o cofre se você esquecer a senha. Guarde o papel em lugar seguro, longe do computador. Quem tiver o papel e o computador abre tudo.", "Sans 11", 14),
                              ("Para usar: abra o Gurim Safe, escolha \"Esqueci a senha\" e digite os 8 grupos. O mesmo código abre os arquivos do cofre no KeePassXC, se um dia você precisar.", "Sans 11", 14)):
            la = ctx.create_pango_layout()
            la.set_width(int(larg * Pango.SCALE))
            la.set_font_description(Pango.FontDescription(fonte))
            la.set_text(t, -1)
            cr.move_to(0, y)
            from gi.repository import PangoCairo
            PangoCairo.show_layout(cr, la)
            y += la.get_pixel_size()[1] + esp
    op.connect("draw-page", pagina)
    try:
        if op.run(Gtk.PrintOperationAction.PRINT_DIALOG, janela) == Gtk.PrintOperationResult.APPLY:
            A.gravar(impresso=int(time.time()))
            pronto("Mandado para a impressora.")
    except GLib.Error as e:
        pronto("A impressora não respondeu: " + e.message, True)


def escolher(janela, titulo, nome=None, tipos=()):
    d = Gtk.FileChooserNative.new(titulo, janela, Gtk.FileChooserAction.SAVE if nome else Gtk.FileChooserAction.OPEN, None, None)
    if nome:
        d.set_current_name(nome)
        d.set_do_overwrite_confirmation(True)
    for n, ps in tipos:
        f = Gtk.FileFilter()
        f.set_name(n)
        for p in ps:
            f.add_pattern(p)
        d.add_filter(f)
    r = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
    d.destroy()
    return r


def salvar_fora(caminho, dados):
    try:
        C.gravar(caminho, dados)
    except OSError as e:
        raise C.ErroCofre("Não consegui gravar nesse lugar: " + (e.strerror or "erro no disco") + ".") from e


# ---- a primeira vez ----

class Inicio(Gtk.Box):
    """Três passos: criar, trazer o que existe, guardar o código."""

    def __init__(self, j):
        super().__init__(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.j = j
        self.corpo = caixa(v=True, esp=0, m=28)
        self.corpo.set_size_request(820, 440)
        self.pack_start(self.corpo, True, True, 0)
        self.passo1()

    def _tela(self, n, titulo, texto, *meio, pe=()):
        limpar(self.corpo)
        topo = caixa(Gtk.Image(icon_name="gurim-safe", pixel_size=60), caixa(rotulo(f"GURIM SAFE · PASSO {n} DE 3", "gs-rot"), rotulo(titulo, "gs-h2"), v=True, esp=4, valign=Gtk.Align.CENTER), esp=18)
        self.corpo.pack_start(topo, False, False, 0)
        r = rotulo(texto, "gs-suave", quebra=True, larg=100)
        r.set_margin_top(14)
        r.set_margin_bottom(14)
        self.corpo.pack_start(r, False, False, 0)
        for m in meio:
            self.corpo.pack_start(m, False, False, 0)
        self.corpo.pack_end(caixa(*pe, esp=10, margin_top=18), False, False, 0)
        self.corpo.show_all()

    def passo1(self):
        (a, la), (b, lb) = U.senha(dica="Senha"), U.senha(lambda: vai(), "De novo")
        forca, erro = U.Forca(), rotulo("", "gs-perigo")
        a.connect("changed", lambda *_: forca.por(*G.nivel(G.bits(a.get_text(), GLib.get_user_name(), GLib.get_real_name())) if a.get_text() else (0, "")))

        def vai():
            if not ok.get_sensitive():
                return
            if not a.get_text() or a.get_text() != b.get_text():
                return erro.set_text("As duas senhas precisam ser iguais.")
            erro.set_text("")
            ok.set_sensitive(False)
            s = a.get_text()

            def trabalho():
                k = C.Chaveiro()
                cod = k.criar(s)
                abrir_servico(cod)
                return cod

            def certo(cod):
                self.j.abrir(cod, mostrar=False)
                self.passo2(cod)

            def errado(e):
                ok.set_sensitive(True)
                erro.set_text(texto_do_erro(e))
                if C.Chaveiro().existe():  # o cofre ficou pronto e só o serviço falhou
                    self.j.trancar()
            fazer(trabalho, certo, errado)
        ok = botao("Criar o cofre", vai, "pr")
        self._tela(1, "Crie o seu cofre", "Use a mesma senha do computador. Assim o cofre abre junto quando você entra, e os programas continuam nas suas contas. Tudo fica só neste computador, sem conta e sem nuvem.",
                   card("", caixa((campo("Senha", la),), (campo("De novo", lb),), esp=18, homogeneous=True), forca, m=18, esp=12), erro, pe=(caixa(Icone("cloud-off", 15), rotulo("Nada sai deste computador.", "gs-fraco"), esp=7), None, ok))
        a.grab_focus()

    def passo2(self, cod, antes=None):
        achados = Z.procurar()
        if not achados and not antes:
            return self.passo3(cod)
        marcados = {x["id"]: x["pronto"] for x in achados}
        linhas = [linha("wallet" if x["id"] == "kde" else "key-round", x["nome"], x["motivo"] or "Senhas que os programas guardaram", chave(x["pronto"], lambda v, i=x["id"]: marcados.__setitem__(i, v), x["nome"]) if x["pronto"] else rotulo("Fechado", "gs-fraco"), k == 0) for k, x in enumerate(achados)]
        linhas.append(linha("file-input", "Arquivo de outro gerenciador", "Bitwarden, KeePass, Chrome ou Firefox", botao("Escolher", lambda: self.j.importar()), not achados))
        barra, conta, estado = Gtk.ProgressBar(valign=Gtk.Align.CENTER), rotulo("", "gs-mono"), rotulo("Nada foi copiado ainda", "gs-fraco")

        def andou(a, t):
            def poe():
                barra.set_fraction(a / t if t else 0)
                conta.set_text(f"{a} de {t}" if t else "Lendo…")
                return False
            GLib.idle_add(poe)

        def vai():
            ids = [i for i, v in marcados.items() if v]
            if not ids:
                return self.passo3(cod)
            ok.set_sensitive(False)
            depois.set_sensitive(False)
            estado.set_text("Se o cofre antigo pedir a senha, digite nele")

            def trabalho():
                r = Z.trazer(ids, cod, andou)
                r["agora"] = falar({"op": "assumir", "codigo": cod, "origens": ids})["agora"]
                return r

            def certo(r):
                estado.set_text(f"Tudo igual ao original: {r['total']} itens conferidos" if r["total"] else "Os cofres antigos estavam vazios")
                classe(estado, "gs-ok")
                ok.set_sensitive(True)
                ok.texto.set_text("Continuar")
                ok.set_sensitive(True)
                ok.grab_focus()
                self.trouxe = r
                ok.disconnect_by_func(clica)
                ok.connect("clicked", lambda *_: self.passo3(cod))

            def errado(e):
                andou(0, 0)
                conta.set_text("")
                estado.set_text(texto_do_erro(e) + " Nada mudou: o cofre antigo continua valendo.")
                classe(estado, "gs-perigo")
                ok.set_sensitive(True)
                depois.set_sensitive(True)
                ok.texto.set_text("Tentar de novo")
            fazer(trabalho, certo, errado)

        def clica(*_):
            vai()
        ok, depois = botao("Copiar e conferir", None, "pr"), botao("Agora não", lambda: self.passo3(cod))
        ok.connect("clicked", clica)
        self._tela(2, "Achamos senhas neste computador" if achados else "Você já tem senhas guardadas?", "O Gurim Safe copia, confere uma por uma e só então passa a ser o cofre do sistema. Os cofres antigos ficam guardados, sem mudança.",
                   card("", *linhas, m=12), caixa(card("Conferência", caixa((barra,), conta, esp=16), caixa(estado, None, rotulo("Os programas continuam nas contas", "gs-fraco"), margin_top=8)), v=True, margin_top=12),
                   pe=(caixa(Icone("undo-2", 15), rotulo("Dá para voltar ao cofre antigo por 30 dias.", "gs-fraco"), esp=7), None, depois, ok))
        ok.grab_focus()

    trouxe = None

    def passo3(self, cod):
        r = self.trouxe
        if r is None and not Z.procurar():  # computador novo, sem cofre antigo: já pode atender
            fazer(lambda: falar({"op": "assumir", "codigo": cod, "origens": []}), lambda _r: None, texto_do_erro)
        n = classe(caixa(v=True, esp=4), "gs-card")
        n.set_border_width(0)
        guardei = Gtk.CheckButton(label="Guardei o código fora deste computador")
        fim = botao("Abrir o cofre", lambda: self.j.mostrar("senhas"), "pr")
        fim.set_sensitive(False)
        guardei.connect("toggled", lambda c: (fim.set_sensitive(c.get_active()), A.gravar(impresso=int(time.time()) if c.get_active() else 0)))
        aviso = rotulo("", "gs-ok gs-peq", quebra=True, larg=80)

        def disse(t, ruim=False):
            aviso.set_text(t)

        def salvar():
            c = escolher(self.j, "Salvar o código", "Código de recuperação do Gurim Safe.txt")
            if c:
                try:
                    salvar_fora(c, f"Gurim Safe: código de recuperação\n\n{cod}\n\nGuarde fora deste computador. Quem tiver este código e o computador abre tudo.\n".encode())
                    disse("Salvo. Leve o arquivo para um pendrive e apague daqui.")
                except C.ErroCofre as e:
                    disse(str(e))
        cods = caixa(rotulo(cod[:19], "gs-recupera", x=.5), rotulo(cod[20:], "gs-recupera", x=.5), v=True, esp=4)
        texto = "Se você esquecer a senha, só este código abre o cofre. Nem a equipe do Gurim consegue abrir sem ele. Imprima e guarde o papel longe do computador."
        if r and not r.get("agora"):
            texto += " Na próxima vez que você entrar no computador, o Gurim Safe passa a cuidar das senhas dos programas."
        self._tela(3, "Guarde o código de recuperação", texto, card("Seu código", caixa(cods, v=True, m=8), caixa(None, botao("Imprimir", lambda: imprimir(self.j, cod, disse), ic="printer"), botao("Salvar em arquivo", salvar, ic="save"), None, esp=10), m=16, esp=6), aviso, pe=(guardei, None, fim))


# ---- a janela ----

class Janela(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Gurim Safe", icon_name="gurim-safe")
        self.p, self.cod, self.pagina, self.escolhido, self._busca = None, None, None, None, ""
        self.uso = time.monotonic()
        self.topo = Topo()
        U.janela(self, self.topo)
        self.topo.show_all()
        self.set_default_size(*U.util(self, 1120, 760))
        self.copia = Copia(self, self._barra)
        self.connect("key-press-event", self._tecla)
        for s in ("motion-notify-event", "button-press-event", "scroll-event"):
            self.connect(s, self._usou)
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("delete-event", self._fechar)
        self.connect("drag-data-received", lambda *_: None)
        GLib.timeout_add_seconds(1, self._segundo)
        self._vigiar_tela()
        if C.Chaveiro().existe():
            self.trancar()
        else:
            self.inicio = Inicio(self)
            self.topo.fundo.add_named(self.inicio, "inicio")
            self.topo.fundo.show_all()
            self.topo.fundo.set_visible_child_name("inicio")

    # vida
    def _usou(self, *_):
        self.uso = time.monotonic()
        return False

    def _tecla(self, _w, e):
        self._usou()
        ctrl = e.state & Gdk.ModifierType.CONTROL_MASK
        t = Gdk.keyval_name(e.keyval) or ""
        if t == "Escape" and self.topo.esc():
            return True
        if self.p and not self.topo.folhas and self.pagina and ctrl:
            if t in ("l", "L"):
                self.trancar()
                return True
            if t in ("f", "F") and self.pagina in dict((x[0], 1) for x in LATERAL):
                self.busca.grab_focus()
                return True
            if t in ("n", "N"):
                self.editar(None, nota=self.pagina == "notas")
                return True
        f = self.get_focus()
        if t in ("Return", "KP_Enter") and isinstance(f, Gtk.ListBoxRow) and hasattr(f, "id") and not self.topo.folhas:
            self.copiar(f.id)
            return True
        if ctrl and t in ("q", "Q", "w", "W"):
            self.close()
            return True
        return False

    def _fechar(self, *_):
        """Com uma senha copiada, a janela some mas a cópia ainda vale até o tempo acabar."""
        if self.p:
            self.trancar()
        if self.copia.texto is not None and self.copia.fim:
            self.hide()
            GLib.timeout_add(300, lambda: self.copia.texto is not None and not self.get_visible() or (self.get_visible() or self.destroy()) and False)
            return True
        return False

    def _segundo(self):
        if self.p:
            m = A.ler()["fechar"]
            if m and time.monotonic() - self.uso > m * 60 and not (self.pagina is None):
                self.trancar()
            elif self.pagina and self._codigo_vivo:
                self._codigo_vivo()
        return True

    _codigo_vivo = None

    def _vigiar_tela(self):
        """Fecha junto com a tela do computador."""
        def travou(*_):
            if self.p and self.pagina and A.ler()["tela"]:
                self.trancar()
        try:
            Gio.bus_get_sync(Gio.BusType.SYSTEM, None).signal_subscribe("org.freedesktop.login1", "org.freedesktop.login1.Session", "Lock", None, None, 0, travou)
        except GLib.Error:
            pass
        try:
            b = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            b.signal_subscribe(None, "org.freedesktop.ScreenSaver", "ActiveChanged", None, None, 0, lambda *a: travou() if a[5].unpack()[0] else None)
        except GLib.Error:
            return

        def veio(c, r):
            try:
                if c.call_finish(r).unpack()[0]:
                    travou()
            except GLib.Error:
                pass

        def olhar():
            if self.p and self.pagina:
                b.call("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver", "GetActive", None, None, Gio.DBusCallFlags.NO_AUTO_START, 1000, None, veio)
            return True
        GLib.timeout_add_seconds(4, olhar)

    def trancar(self):
        self.topo.fechar_todas()
        if self.p:
            self.p.fechar()
        self.p = self.cod = self.pagina = self.escolhido = self._codigo_vivo = None
        self._busca = ""
        for n in ("cofre", "bloqueado", "inicio"):
            w = self.topo.fundo.get_child_by_name(n)
            if w:
                self.topo.fundo.remove(w)
                w.destroy()
        self.entrada = Entrada(self._entrou, lambda: self.topo.recuperar(self._entrou))
        self.topo.fundo.add_named(self.entrada, "bloqueado")
        self.entrada.show_all()
        self.topo.fundo.set_visible_child_name("bloqueado")
        self.entrada.e.grab_focus()

    def _entrou(self, cod):
        if self.abrir(cod):
            fazer(lambda: abrir_servico(cod), lambda _r: self._contas(), lambda e: self.avisar(texto_do_erro(e), True))

    def abrir(self, cod, mostrar=True):
        if self.p:
            return True
        try:
            self.p = P.Pessoal(C.pasta(), cod)
        except C.ErroCofre as e:
            if hasattr(self, "entrada"):
                self.entrada.erro.set_text(str(e))
            return False
        self.cod = cod
        if mostrar:
            self.mostrar("senhas")
            if self.p.recuperado:
                self.avisar(f"O arquivo estava estragado. Voltou a cópia de {data(self.p.recuperado)}.", True)
            elif not A.ler()["impresso"]:
                self.avisar("Você ainda não guardou o código de recuperação. Sem ele, esquecer a senha é perder tudo.", False, "Guardar agora", lambda: self.topo.conferir("Para ver o código de recuperação.", self._mostrar_codigo))
        return True

    # a moldura do cofre aberto
    def _montar(self):
        self.lat = {}

        def item(k, ic, t):
            n = rotulo("", "gs-conta")
            b = Gtk.Button()
            b.add(caixa(Icone(ic, 16), (rotulo(t, corta=True),), n, esp=11))
            classe(b, "gs-lat")
            b.connect("clicked", lambda *_: self.mostrar(k))
            self.lat[k] = (b, n)
            return b
        r = rotulo("CUIDAR", "gs-rot")
        r.set_margin_start(16)
        r.set_margin_top(12)
        r.set_margin_bottom(4)
        tr = Gtk.Button()
        tr.add(caixa(Icone("lock", 16), (rotulo("Bloquear"),), rotulo("Ctrl L", "gs-tecla"), esp=11))
        classe(tr, "gs-lat").connect("clicked", lambda *_: self.trancar())
        l = caixa(*[item(*x) for x in LATERAL], r, *[item(*x) for x in CUIDAR], None, item("ajustes", "settings-2", "Ajustes"), tr, v=True, esp=1, classes="gs-lateral")
        l.set_size_request(206, -1)
        self.meio = Gtk.Box()
        self.aviso = caixa(v=True, no_show_all=True, margin_start=22, margin_end=22, margin_bottom=16)
        direita = caixa((self.meio,), self.aviso, v=True, esp=0)
        w = caixa(l, (direita,), esp=0)
        self.topo.fundo.add_named(w, "cofre")
        w.show_all()

    def mostrar(self, k, escolher_=None):
        if not self.p:
            return
        if not self.topo.fundo.get_child_by_name("cofre"):
            self._montar()
            ini = self.topo.fundo.get_child_by_name("inicio")
        else:
            ini = None
        if k != self.pagina:
            self._busca = ""
        self.pagina, self._codigo_vivo = k, None
        for n, (b, _c) in self.lat.items():
            (b.get_style_context().add_class if n == k else b.get_style_context().remove_class)("on")
        limpar(self.meio)
        if k in dict((x[0], 1) for x in LATERAL):
            self._lista(escolher_)
        else:
            self.meio.pack_start(getattr(self, "_p_" + k)(), True, True, 0)
        self.meio.show_all()
        self.topo.fundo.set_visible_child_name("cofre")
        self._contas()
        if ini:
            GLib.timeout_add(200, lambda: (self.topo.fundo.remove(ini), ini.destroy()) and False)

    def _contas(self):
        if not self.p or not self.pagina:
            return False
        c = self.p.contar()
        c["saude"] = len(self.p.saude()[0]) if sum(c.values()) < 400 else ""
        try:
            c["programas"] = len({i["dono"] for i in falar({"op": "listar", "codigo": self.cod}, 5)["itens"] if i["dono"]})
        except C.ErroCofre:
            c["programas"] = ""
        for k, (_b, n) in self.lat.items():
            n.set_text(str(c.get(k) or ""))
        (self.lat["saude"][1].get_style_context().add_class)("gs-aviso")
        return False

    # avisos embaixo
    def avisar(self, texto, ruim=False, bt=None, f=None):
        self._aviso_atual = (texto, ruim, bt, f)
        if getattr(self, "_aviso_fim", 0):
            GLib.source_remove(self._aviso_fim)

        def some():
            self._aviso_fim, self._aviso_atual = 0, None
            self._barra()
            return False
        self._aviso_fim = GLib.timeout_add_seconds(12 if ruim or bt else 6, some)
        self._barra()

    _aviso_atual, _barra_de = None, None

    def _barra(self):
        """A senha copiada manda. Sem ela, o último aviso."""
        if not self.pagina or not hasattr(self, "aviso"):
            return
        c = self.copia.texto is not None
        de = ("copia", self.copia.o_que) if c else self._aviso_atual
        if de != self._barra_de or not self.aviso.get_children():
            self._barra_de = de
            limpar(self.aviso)
            if de:
                self._falta = rotulo("", quebra=True, larg=80)
                ruim = not c and de[1]
                b = caixa(Icone("triangle-alert" if ruim else "clipboard-check" if c else "check", 17, "gs-perigo" if ruim else "gs-tom"), (self._falta,), esp=11, classes="gs-barra" + (" erro" if ruim else ""))
                if c:
                    b.pack_end(botao("Apagar já", self.copia.apagar), False, False, 0)
                elif de[2]:
                    b.pack_end(botao(de[2], de[3]), False, False, 0)
                self.aviso.add(b)
                b.show_all()
        self.aviso.set_visible(bool(de))
        if c:
            f = self.copia.falta()
            self._falta.set_text(f"{self.copia.o_que}. " + (f"Some em {f} s. " if f is not None else "") + "Fora do histórico.")
        elif de:
            self._falta.set_text(de[0])

    def tentar(self, f, bom=None):
        """Uma mudança no cofre: se o disco falhar, a pessoa sabe e nada fica pela metade."""
        try:
            f()
        except C.ErroCofre as e:
            self.avisar(str(e), True)
            return False
        if bom:
            self.avisar(bom)
        return True

    # senhas, notas, códigos e favoritos
    def _lista(self, escolher_):
        self.busca = Gtk.SearchEntry(placeholder_text="Buscar no cofre", text=self._busca, hexpand=True)
        novo = botao(ic="plus", dica="Guardar algo novo (Ctrl N)", tipo="pr", f=lambda: self.editar(None, nota=self.pagina == "notas"))
        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE, activate_on_single_click=False)
        self.lista.connect("row-selected", lambda _l, r: self._detalhe(r.id if r else None))
        self.lista.connect("row-activated", lambda _l, r: self.copiar(r.id))
        rol = U.rolar(self.lista)
        esq = caixa(caixa((self.busca,), novo, esp=8, m=12), (rol,), v=True, esp=0, classes="gs-lista")
        esq.set_size_request(320, -1)
        esq.set_hexpand(False)
        self.direita = Gtk.Box()
        self.meio.pack_start(esq, False, False, 0)
        self.meio.pack_start(self.direita, True, True, 0)
        self.busca.connect("search-changed", self._buscou)
        self.busca.connect("activate", lambda *_: self.lista.get_selected_row() and self.copiar(self.lista.get_selected_row().id))
        self._encher(escolher_)

    def _buscou(self, e):
        self._busca = e.get_text()
        self._encher()

    def _encher(self, escolher_=None):
        r = self.p.listar(self.pagina, self._busca)
        quer = escolher_ or self.escolhido
        limpar(self.lista)
        alvo = None
        for i in r:
            l = Gtk.ListBoxRow()
            l.id = i["id"]
            sub = i["usuario"] or P.dominio(i["site"]) or ("Nota" if i["nota"] else "")
            c = caixa(U.inicial(i["nome"], 34), (caixa(rotulo(i["nome"], "gs-forte", corta=True), rotulo(sub, "gs-suave gs-peq", corta=True), v=True, esp=1, valign=Gtk.Align.CENTER),), esp=12, margin_start=14, margin_end=12)
            if i["favorito"] and self.pagina != "favoritos":
                c.pack_end(Icone("star", 14, "gs-tom"), False, False, 0)
            c.set_size_request(-1, 56)
            l.add(c)
            self.lista.add(l)
            if i["id"] == quer:
                alvo = l
        self.lista.show_all()
        if r:
            self.lista.select_row(alvo or self.lista.get_row_at_index(0))
            if alvo:
                GLib.idle_add(lambda: alvo.get_mapped() and alvo.get_parent() and self._ver_linha(alvo) and False)
        else:
            self._detalhe(None)

    def _ver_linha(self, l):
        a = self.lista.get_adjustment()
        y, h = l.get_allocation().y, l.get_allocation().height
        if a and (y < a.get_value() or y + h > a.get_value() + a.get_page_size()):
            a.set_value(max(0, y - a.get_page_size() / 3))

    def _vazio(self):
        if self._busca:
            t, s, b = "Nada com esse nome", "Procure pelo nome, pelo site ou pelo usuário.", None
        else:
            t, s = {"senhas": ("Nenhuma senha ainda", "Guarde a primeira ou traga de outro gerenciador."), "notas": ("Nenhuma nota ainda", "Bom para o código do alarme, do cadeado ou da caixa de luz."),
                    "codigos": ("Nenhum código ainda", "Ao guardar uma senha, ligue \"Também tem código de 6 dígitos\"."), "favoritos": ("Nenhum favorito ainda", "Toque na estrela de uma senha para ela aparecer aqui.")}[self.pagina]
            b = caixa(None, botao("Guardar uma nota" if self.pagina == "notas" else "Guardar uma senha", lambda: self.editar(None, nota=self.pagina == "notas"), "pr"), *([botao("Trazer de um arquivo", self.importar)] if self.pagina == "senhas" else []), None, esp=10)
        c = caixa(Icone({k: ic for k, ic, _t in LATERAL}[self.pagina], 44, "gs-tom"), rotulo(t, "gs-h2", x=.5), rotulo(s, "gs-suave", quebra=True, x=.5, larg=44), v=True, esp=10, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        if b:
            b.set_margin_top(10)
            c.add(b)
        return c

    def _detalhe(self, id_):
        self.escolhido, self._codigo_vivo = id_, None
        limpar(self.direita)
        if id_ is None:
            self.direita.pack_start(self._vazio(), True, True, 0)
            return self.direita.show_all()
        i = self.p.item(id_)
        estrela = botao(ic="star", dica="Tirar dos favoritos" if i["favorito"] else "Pôr nos favoritos", f=lambda: self.tentar(lambda: self.p.mudar(id_, favorito=not i["favorito"])) and (self._encher(id_), self._contas()))
        if i["favorito"]:
            classe(estrela.icone, "gs-tom")
        sub = " · ".join(x for x in (P.dominio(i["site"]), "mudou " + ha(i["mudou"])) if x)
        topo = caixa(U.inicial(i["nome"], 50), (caixa(rotulo(i["nome"], "gs-h2", corta=True), rotulo(sub, "gs-suave gs-peq", corta=True), v=True, esp=2, valign=Gtk.Align.CENTER),), estrela, botao("Editar", lambda: self.com_senha(i, "Para editar este item.", lambda: self.editar(id_))),
                     botao(ic="trash-2", dica="Apagar", f=lambda: self.apagar(i)), esp=10)
        corpo = caixa(v=True, esp=0, margin_top=16)

        def campo_(r, w, *bts):
            l = caixa((caixa(rotulo(r.upper(), "gs-rot"), w, v=True, esp=4, valign=Gtk.Align.CENTER),), *bts, esp=8, classes="gs-linha")
            l.set_size_request(-1, 58)
            corpo.add(l)
        if i["usuario"]:
            campo_("Usuário", rotulo(i["usuario"], "gs-valor", corta=True), botao(ic="copy", dica="Copiar o usuário", f=lambda: self.copia.por(i["usuario"], "Usuário copiado")))
        if not i["nota"]:
            v = rotulo("•" * 16, "gs-valor gs-mono", corta=True)
            olho = botao(ic="eye", dica="Mostrar a senha")

            def ver():
                if olho.icone.nome == "eye-off":
                    v.set_text("•" * 16)
                    olho.icone.trocar("eye")
                else:
                    self.com_senha(i, "Para mostrar esta senha.", lambda: (v.set_text(self.p.senha(id_)), olho.icone.trocar("eye-off")) if self.escolhido == id_ else None)
            olho.connect("clicked", lambda *_: ver())
            if self.p.senha(id_):
                campo_("Senha", v, olho, botao(ic="copy", dica="Copiar a senha (Enter)", f=lambda: self.copiar(id_)))
        if i["tem_codigo"]:
            n, s = rotulo("", "gs-codigo"), rotulo("", "gs-suave gs-peq")

            def vivo():
                try:
                    c, f = P.codigo_agora(self.p.otp(id_))
                    n.set_text(f"{c[:len(c) // 2]}\u00a0{c[len(c) // 2:]}")
                    s.set_text(f"muda em {f} s")
                except Exception:  # um cofre de outro programa pode trazer um tipo que não conhecemos
                    n.set_text("Não reconhecido")
                    s.set_text("")
            vivo()
            self._codigo_vivo = vivo
            campo_("Código de 6 dígitos", caixa(n, s, esp=12), botao(ic="copy", dica="Copiar o código", f=lambda: self.copia.por(P.codigo_agora(self.p.otp(id_))[0], "Código copiado")))
        if i["site"]:
            e = P.endereco(i["site"])
            campo_("Site", rotulo(i["site"], "gs-valor", corta=True), *([botao(ic="external-link", dica="Abrir o site", f=lambda: self.abrir_site(e))] if e else []))
        if i["obs"]:
            t = rotulo(i["obs"], quebra=True, larg=60)
            t.set_selectable(i["nota"])
            t.set_can_focus(False)
            c = card("Texto" if i["nota"] else "Observação", t)
            c.set_margin_top(0 if i["nota"] else 12)
            corpo.add(c)
        if not i["nota"] and self.p.senha(id_):
            nivel, t, rep = self.p.sobre(id_)
            bom = nivel > 1 and not rep
            f = U.Forca().por(nivel, t)
            c = card("", linha("shield-check" if bom else "shield-alert", "Senha usada só aqui" if not rep else f"A mesma senha está em mais {rep} lugar" + ("es" if rep > 1 else ""), "Nada a fazer" if bom else "Vale trocar no site e aqui", f, True), m=12)
            c.set_margin_top(12)
            corpo.add(c)
        w = caixa(topo, (U.rolar(corpo),), v=True, esp=0, margin_start=22, margin_end=22, margin_top=20, margin_bottom=16)
        self.direita.pack_start(w, True, True, 0)
        self.direita.show_all()

    def com_senha(self, i, porque, f):
        if i["sensivel"] and A.ler()["conferir"]:
            self.topo.conferir(porque, lambda _c: f())
        else:
            f()

    def copiar(self, id_):
        i = self.p.item(id_)
        if i["nota"]:
            return self.com_senha(i, "Para copiar esta nota.", lambda: self.copia.por(i["obs"], "Nota copiada"))
        if self.p.senha(id_):
            self.com_senha(i, "Para copiar esta senha.", lambda: self.copia.por(self.p.senha(id_), "Senha copiada"))

    def abrir_site(self, e):
        try:
            Gtk.show_uri_on_window(self, e, Gtk.get_current_event_time())
        except GLib.Error as x:
            self.avisar("O navegador não abriu: " + x.message, True)

    def apagar(self, i):
        def vai():
            if self.tentar(lambda: self.p.apagar(i["id"])):
                self._encher()
                self._contas()
                self.avisar(f"{i['nome']} foi apagado.", False, "Desfazer", volta)

        def volta():
            if self.tentar(self.p.desfazer, "Voltou ao cofre."):
                self.mostrar(self.pagina if self.pagina in dict((x[0], 1) for x in LATERAL) else "senhas", i["id"])
        self.topo.perguntar("Apagar?", f"{i['nome']} sai do cofre. A conta no site continua existindo. Dá para desfazer logo em seguida.", "Apagar", vai, True)

    # guardar e editar
    def editar(self, id_, nota=False):
        i = self.p.item(id_) if id_ else {"nome": "", "site": "", "usuario": "", "obs": "", "nota": nota, "tem_codigo": False, "sensivel": False}
        nota = i["nota"]
        e = {k: Gtk.Entry(text=i[k], hexpand=True, placeholder_text=d) for k, d in (("nome", "Como você quer achar depois"), ("site", "loja.exemplo.com"), ("usuario", "E-mail ou nome"))}
        for x in e.values():
            x.connect("activate", lambda *_: guardar())
        texto = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        texto.get_buffer().set_text(i["obs"])
        rt = classe(Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER), "gs-texto")
        rt.add(texto)
        rt.set_size_request(-1, 220 if nota else 56)
        erro = rotulo("", "gs-perigo", quebra=True, larg=60)
        cod = classe(Gtk.Entry(text=P.segredo_puro(self.p.otp(id_)) if id_ else "", placeholder_text="Texto que o site mostra junto com o QR"), "gs-mono")
        cod_antes = cod.get_text()
        rev = Gtk.Revealer(reveal_child=i["tem_codigo"])
        rev.add(cod)
        estado = {"codigo": i["tem_codigo"], "sensivel": i["sensivel"]}

        def liga(v):
            estado["codigo"] = v
            rev.set_reveal_child(v)
            if v:
                cod.grab_focus()
        s = classe(Gtk.Entry(hexpand=True, input_hints=Gtk.InputHints.NO_SPELLCHECK, visibility=not id_), "gs-mono")
        s.get_accessible().set_name("Senha")

        def guardar():
            b = texto.get_buffer()
            v = {k: x.get_text() for k, x in e.items()} | {"obs": b.get_text(b.get_start_iter(), b.get_end_iter(), True), "sensivel": estado["sensivel"]}
            if nota:
                v = {k: v[k] for k in ("nome", "obs", "sensivel")}
                if not v["nome"].strip():
                    v["nome"] = next((x.strip()[:60] for x in v["obs"].splitlines() if x.strip()), "")
            else:
                v["senha"] = s.get_text()
                if not estado["codigo"]:
                    v["codigo"] = ""
                elif cod.get_text() != cod_antes or not i["tem_codigo"]:
                    v["codigo"] = cod.get_text()
            try:
                novo = id_
                if id_:
                    self.p.mudar(id_, **v)
                else:
                    novo = self.p.criar(nota=nota, **v)
            except C.ErroCofre as x:
                return erro.set_text(str(x))
            self.topo.fechar()
            self._busca = ""
            self.mostrar(self.pagina if id_ and self.pagina in dict((x[0], 1) for x in LATERAL) else "notas" if nota else "senhas", novo)
            self.avisar("Guardado no cofre.")
        pe = caixa((erro,), botao("Cancelar", self.topo.fechar), botao("Guardar no cofre", guardar, "pr"), esp=10)
        seg = caixa(chave(i["sensivel"], lambda v: estado.__setitem__("sensivel", v), "Pedir a senha para mostrar"), rotulo("Pedir a senha para mostrar"), esp=10)
        if nota:
            return self.topo.abrir("Editar nota" if id_ else "Nova nota secreta", caixa(campo("Nome", e["nome"]), campo("Texto", rt), seg, pe, v=True, esp=14), 620, foco=e["nome"] if not id_ else texto)
        esq = caixa(campo("Nome", e["nome"]), campo("Site ou programa", e["site"]), campo("Usuário", e["usuario"]), campo("Observação", rt), seg, caixa(chave(i["tem_codigo"], liga, "Também tem código de 6 dígitos"), rotulo("Também tem código de 6 dígitos"), esp=10), rev, v=True, esp=12)
        # o gerador
        g = {"modo": "palavras", "palavras": 5, "letras": 20, "numeros": True, "simbolos": True, "bits": None}
        forca, n, titulo = U.Forca(), rotulo("", "gs-mono"), rotulo("SENHA SUGERIDA" if not id_ else "SENHA", "gs-rot")
        tam = Gtk.Scale(draw_value=False, digits=0, hexpand=True)
        tam.get_accessible().set_name("Tamanho")

        def medir(*_):
            b = g["bits"] if g["bits"] is not None and s.get_text() == g["feita"] else G.bits(s.get_text(), e["nome"].get_text(), e["usuario"].get_text(), P.dominio(e["site"].get_text()))
            forca.por(*(G.nivel(b) if s.get_text() else (0, "Sem senha")))
            titulo.set_text("SENHA SUGERIDA" if g["bits"] is not None and s.get_text() == g["feita"] else "SENHA")

        def outra(*_):
            g["feita"], g["bits"] = getattr(G, g["modo"])(g[g["modo"]], g["numeros"], g["simbolos"])
            s.set_visibility(True)
            s.set_text(g["feita"])
            olho.icone.trocar("eye-off")

        def modo(m):
            g["modo"] = m
            a = (3, 8) if m == "palavras" else (8, 40)
            tam.handler_block(tam.sinal)
            tam.set_range(*a)
            tam.set_value(g[m])
            tam.handler_unblock(tam.sinal)
            n.set_text(str(g[m]))

        def mexeu(x):
            v = int(x.get_value())
            if v != g[g["modo"]]:
                g[g["modo"]] = v
                n.set_text(str(v))
                outra()
        tam.set_range(3, 8)
        tam.sinal = tam.connect("value-changed", mexeu)
        olho = botao(ic="eye-off" if not id_ else "eye", dica="Mostrar ou esconder", f=lambda: (s.set_visibility(not s.get_visibility()), olho.icone.trocar("eye-off" if s.get_visibility() else "eye")))
        a = Gtk.RadioButton.new_with_label(None, "Palavras")
        b = Gtk.RadioButton.new_with_label_from_widget(a, "Letras e números")
        for x, m in ((a, "palavras"), (b, "letras")):
            x.set_mode(False)
            classe(x, "gs-seg")
            x.connect("toggled", lambda x, m=m: x.get_active() and (modo(m), outra()))
        s.connect("changed", medir)
        for x in e.values():
            x.connect("changed", medir)
        modo("palavras")
        tam.set_size_request(120, -1)
        if id_:
            s.set_text(self.p.senha(id_))
        else:
            outra()
        medir()
        dir_ = card("", titulo, caixa((s,), olho, esp=6, margin_top=6), forca, caixa(a, b, esp=0, margin_top=6), linha("", "Tamanho", "", caixa(tam, n, esp=10), True, 44), linha("", "Números", "", chave(True, lambda v: (g.__setitem__("numeros", v), outra()), "Números"), alt=44),
                    linha("", "Símbolos", "", chave(True, lambda v: (g.__setitem__("simbolos", v), outra()), "Símbolos"), alt=44), caixa(botao("Outra", outra, ic="refresh-cw"), botao("Copiar", lambda: self.copia.por(s.get_text(), "Senha copiada"), ic="copy"), esp=10, margin_top=6), esp=8)
        dir_.set_valign(Gtk.Align.START)
        self.topo.abrir("Editar" if id_ else "Nova senha", caixa(caixa((esq,), (dir_,), esp=26, homogeneous=True), pe, v=True, esp=16), 840, foco=e["nome"])

    # trazer de um arquivo
    def importar(self):
        c = escolher(self, "Arquivo de outro gerenciador", tipos=(("Cofres e listas de senhas", ("*.kdbx", "*.json", "*.csv")), ("Todos", ("*",))))
        if c:
            self._ler_arquivo(c)

    def _ler_arquivo(self, c, senha=None):
        def certo(r):
            def trabalho():
                return self.p.importar(r)
            try:
                novos, rep = trabalho()
            except C.ErroCofre as e:
                return self._disse(str(e), True)
            if self.pagina:
                self.mostrar("senhas")
            self._disse((f"{novos} itens guardados." if novos != 1 else "1 item guardado.") + (f" {rep} já estavam aqui." if rep else "") + (" Apague o arquivo: ele não tem proteção." if not c.lower().endswith(".kdbx") and novos else ""))

        def errado(e):
            if isinstance(e, (P.PedeSenha, C.SenhaErrada)):
                return self._senha_do_arquivo(c, str(e))
            self._disse(texto_do_erro(e) if not isinstance(e, OSError) else "Não consegui ler esse arquivo.", True)
        fazer(lambda: P.ler_arquivo(c, senha), certo, errado)

    def _senha_do_arquivo(self, c, texto):
        def vai():
            s = e.get_text()
            self.topo.fechar()
            self._ler_arquivo(c, s)
        e, l = U.senha(vai, "Senha do arquivo")
        self.topo.abrir("Arquivo KeePass", caixa(rotulo(texto, "gs-suave", quebra=True), l, caixa(None, botao("Cancelar", self.topo.fechar), botao("Abrir", vai, "pr"), esp=10), v=True, esp=14), 440, foco=e)

    def _disse(self, t, ruim=False):
        if self.pagina:
            self.avisar(t, ruim)
        else:
            self.topo.abrir("Não deu certo" if ruim else "Pronto", caixa(rotulo(t, "gs-suave", quebra=True, larg=52), caixa(None, botao("Fechar", self.topo.fechar, "pr")), v=True, esp=16), 440)

    # páginas
    def _pagina(self, titulo, texto, *meio, estica=None):
        c = caixa(rotulo(titulo, "gs-h1"), *([rotulo(texto, "gs-suave", quebra=True, larg=100)] if texto else []), v=True, esp=5, margin_start=24, margin_end=22, margin_top=18, margin_bottom=16)
        for m in meio:
            m.set_margin_top(10)
            c.pack_start(m, m is estica, m is estica, 0)
        return c

    def _p_saude(self):
        r, n = self.p.saude()
        if not n:
            return self._pagina("Saúde das senhas", "Quando você guardar senhas, aqui aparecem as que pedem cuidado.")
        if not r:
            ok = caixa(Icone("shield-check", 60, "gs-ok"), rotulo("Tudo em ordem", "gs-h2", x=.5), rotulo(f"{n} senhas, nenhuma fraca ou repetida." if n > 1 else "A sua senha é forte e única.", "gs-suave", x=.5), v=True, esp=10, valign=Gtk.Align.CENTER)
            return self._pagina("Saúde das senhas", "A conta é feita aqui no computador. Nada é consultado na internet.", ok, estica=ok)
        l = caixa(v=True, esp=0, margin_start=14, margin_end=14)
        for k, (i, m, nivel) in enumerate(r):
            x = linha(U.inicial(i["nome"], 34), i["nome"], m, botao("Ver", lambda i=i: self.mostrar("senhas", i["id"])), k == 0, 58)
            x.pack_end(rotulo("TROCAR LOGO" if nivel == 1 else "VALE TROCAR", "gs-chip" + (" nao" if nivel == 1 else "")), False, False, 4)
            x.get_children()[-1].set_valign(Gtk.Align.CENTER)
            l.add(x)
        rol = classe(U.rolar(l), "gs-card")
        return self._pagina("Saúde das senhas", f"{len(r)} de {n} pedem cuidado. A conta é feita aqui no computador, sem consultar nada na internet.", rol, estica=rol)

    def _p_programas(self):
        try:
            itens = falar({"op": "listar", "codigo": self.cod})["itens"]
            atende = falar({"op": "estado"})["atendendo"]
        except C.ErroCofre as e:
            return self._pagina("Programas", str(e))
        donos = {}
        for i in itens:
            for d in {i["dono"], *i["permitidos"], *i["negados"]} - {None}:
                donos.setdefault(d, [])
            if i["dono"]:
                donos[i["dono"]].append(i)
        soltos = [i for i in itens if not i["dono"] and "cloud.gurimos.guardado" not in str(i["rotulo"])]
        l = caixa(v=True, esp=0, margin_start=14, margin_end=14)
        for k, d in enumerate(sorted(donos, key=lambda d: Q.nome(d).casefold())):
            meus, alheios = donos[d], [i for i in itens if d in i["permitidos"]]
            negado = any(d in i["negados"] for i in meus) or not meus and not alheios
            atual = "nada" if negado else "outros" if alheios else "dele"
            sub = ", ".join(dict.fromkeys(i["rotulo"] for i in meus)) or ("Vê: " + ", ".join(i["rotulo"] for i in alheios) if alheios else "Pediu uma senha e não foi permitido")
            if not Q.do_sistema(d) and not d.startswith("flatpak:"):
                sub = "Fora do sistema: " + d.split(":", 1)[-1]
            op = [("dele", "Só o que é dele"), ("nada", "Nada")] + ([("outros", "Também de outros")] if alheios else [])
            p = Q.programa(d)
            fim = caixa(rotulo("nada" if not meus else f"{len(meus)} " + ("item" if len(meus) == 1 else "itens"), "gs-mono gs-fraco gs-peq"), classe(rotulo("NEGADO" if negado else "PERMITIDO", "gs-chip" + (" nao" if negado else "")), ""),
                        escolha(op, atual, lambda v, d=d: self._permitir(d, v), "Acesso de " + Q.nome(d)), esp=12)
            for x in fim.get_children():
                x.set_valign(Gtk.Align.CENTER)
            l.add(linha(U.inicial(Q.nome(d), 34, p.get_icon() if p else None), Q.nome(d), sub, fim, k == 0, 60))
        if soltos:
            l.add(linha("layers", f"{len(soltos)} itens que vieram do cofre antigo" if len(soltos) > 1 else "1 item que veio do cofre antigo", "Cada um fica com o programa que usar primeiro: " + ", ".join(i["rotulo"] for i in soltos), None, not donos, 60))
        if not itens:
            l.add(linha("app-window", "Nenhum programa guardou nada ainda", "" if atende else "Eles ainda usam o cofre antigo", None, True, 60))
        rol = classe(U.rolar(l), "gs-card")
        av = card("", linha("bell", "Avisar quando um programa novo usar o cofre", "", chave(A.ler()["avisar"], lambda v: A.gravar(avisar=v), "Avisar"), True, 44), m=12)
        meio = [rol, av]
        if not atende:
            s = A.situacao()
            meio.insert(0, caixa(Icone("info", 17, "gs-tom"), (rotulo("O Gurim Safe passa a atender os programas na próxima vez que você entrar no Gurim Desktop." if s["ativo"] else "Os programas ainda usam o cofre antigo. Em Ajustes dá para trazer as senhas deles.", quebra=True, larg=90),), esp=11, classes="gs-barra"))
        nota = caixa(Icone("info", 14, "gs-fraco"), (rotulo("Um programa que roda na sua conta pode tentar se passar por outro. O cofre dificulta, mas instale só o que você conhece.", "gs-fraco gs-peq", quebra=True, larg=110),), esp=8)
        return self._pagina("Programas", "Cada um só enxerga o que ele mesmo guardou. Para ver o resto, precisa pedir.", *meio, nota, estica=rol)

    def _permitir(self, d, v):
        def vai():
            def mudar():
                for i in falar({"op": "listar", "codigo": self.cod})["itens"]:
                    p, n = [x for x in i["permitidos"] if x != d or v == "outros"], [x for x in i["negados"] if x != d]
                    if v == "nada" and i["dono"] == d:
                        n.append(d)
                    if (p, n) != (i["permitidos"], i["negados"]):
                        falar({"op": "permitir", "codigo": self.cod, "id": i["id"], "permitidos": p, "negados": n})
            self.tentar(mudar)
            self.mostrar("programas")
        if v == "nada":
            self.topo.perguntar("Negar tudo?", f"{Q.nome(d)} não vai achar as senhas que ele guardou e pode sair das suas contas. Elas continuam no cofre: dá para permitir de novo.", "Negar", vai, True)
            GLib.idle_add(lambda: self.topo.folhas and self.topo.folhas[-1].connect("destroy", lambda *_: GLib.idle_add(lambda: self.pagina == "programas" and self.mostrar("programas") and False)) and False)
        else:
            vai()

    def _p_copias(self):
        l = caixa(v=True, esp=0, margin_start=14, margin_end=14)
        cs = C.copias(C.pasta(), "pessoal")
        for k, c in enumerate(cs):
            t = int(c.rsplit("-", 1)[1].split(".")[0])
            l.add(linha("history", data(t), f"{ha(t).capitalize()} · {max(1, os.path.getsize(c) // 1024)} KB", botao("Voltar para esta", lambda c=c, t=t: self._voltar(c, t)), k == 0, 52))
        if not cs:
            l.add(linha("history", "Nenhuma cópia ainda", "A primeira é feita na próxima mudança", None, True))
        rol = classe(U.rolar(l), "gs-card")
        return self._pagina("Cópias", "Antes de cada mudança, no máximo uma vez por hora, o cofre guarda a versão anterior das suas senhas. Ficam as últimas 10, sempre trancadas.", rol, estica=rol)

    def _voltar(self, c, t):
        def vai(_cod):
            if self.tentar(lambda: self.p.arq.voltar(c), f"O cofre voltou para {data(t)}. A versão de antes também ficou nas cópias."):
                self.mostrar("senhas")
        self.topo.conferir(f"As suas senhas voltam a ser as de {data(t)}. As dos programas não mudam.", vai)

    def _p_ajustes(self):
        a = A.ler()

        def ch(k, nome):
            return chave(a[k], lambda v: A.gravar(**{k: v}), nome)
        s = A.situacao()
        if s["ativo"]:
            dias = 30 - (time.time() - s["desde"]) / 86400
            tr = linha("undo-2", "Cofre antigo", f"Dá para voltar por mais {max(1, int(dias))} dias" if dias > 0 else "Continua guardado, sem mudança", botao("Voltar", self._devolver) if dias > 0 else None)
        else:
            tr = linha("wallet", "Senhas dos programas", "Ainda no cofre antigo", botao("Trazer", self._trazer))
        esc = _escondida()
        esq = caixa(card("Abrir e fechar", linha("log-in", "Abrir junto com a entrada", "Quando você entra com a senha", ch("entrada", "Abrir junto com a entrada"), True), linha("lock", "Bloquear junto com a tela", "Esta janela. Os programas continuam nas contas", ch("tela", "Bloquear junto com a tela")),
                         linha("timer", "Fechar a janela do cofre", "Sem uso", escolha(((1, "1 minuto"), (5, "5 minutos"), (15, "15 minutos"), (60, "1 hora"), (0, "Nunca")), a["fechar"], lambda v: A.gravar(fechar=v), "Fechar a janela")),
                         linha("fingerprint", "Pedir a senha para mostrar", "Nos itens que você marcou", ch("conferir", "Pedir a senha para mostrar"))),
                    card("Copiar", linha("clipboard-x", "Apagar a senha copiada", "", escolha(((10, "10 segundos"), (30, "30 segundos"), (60, "1 minuto"), (0, "Não apagar")), a["apagar"], lambda v: A.gravar(apagar=v), "Apagar a senha copiada"), True),
                         linha("eye-off", "Esconder das gravações de tela", "A janela não aparece no OBS" if esc else "Espera o próximo Gurim Desktop", rotulo("LIGADO", "gs-chip") if esc else rotulo("AINDA NÃO", "gs-chip nao"))),
                    (card("Trazer", linha("file-input", "Arquivo de outro gerenciador", "Bitwarden, KeePass, Chrome ou Firefox", botao("Escolher", self.importar), True), tr),), v=True, esp=12)
        imp = time.strftime("Guardado em %d/%m/%Y", time.localtime(a["impresso"])) if a["impresso"] else "Você ainda não guardou"
        dir_ = caixa(card("Recuperação", linha("file-key", "Código de recuperação", imp, botao("Imprimir" + (" de novo" if a["impresso"] else ""), lambda: self.topo.conferir("Para ver e imprimir o código de recuperação.", self._mostrar_codigo)), True), linha("key", "Senha do cofre", "A mesma do computador", botao("Trocar", self._trocar))),
                     card("Cópias", linha("history", "Cópia automática", "Últimas 10, sempre com senha", botao("Ver", lambda: self.mostrar("copias")), True), linha("usb", "Copiar para pendrive", "Abre também no KeePassXC", botao("Copiar", self._pendrive)),
                          linha("file-output", "Exportar sem proteção", "Qualquer um consegue ler", botao("Exportar", self._exportar, "perigo"))),
                     (card("Nuvem", linha("cloud-off", "Nada sai deste computador", "Sem conta, sem servidor, sem estatística", None, True), linha("info", "Gurim Safe " + VERSAO.replace("~", " "), "Formato KDBX 4, o mesmo do KeePass")),), v=True, esp=12)
        col = caixa((esq,), (dir_,), esp=12, homogeneous=True)
        rol = U.rolar(col)
        return self._pagina("Ajustes", "", rol, estica=rol)

    def _mostrar_codigo(self, cod):
        av = rotulo("", "gs-ok gs-peq")
        def guardei():
            A.gravar(impresso=int(time.time()))
            self.topo.fechar()
            self.mostrar("ajustes")
        self.topo.abrir("Código de recuperação", caixa(rotulo("Quem tiver este código e o computador abre tudo.", "gs-suave"), card("", rotulo(cod[:19], "gs-recupera", x=.5), rotulo(cod[20:], "gs-recupera", x=.5), m=16, esp=4), av,
                                                       caixa(None, botao("Imprimir", lambda: imprimir(self, cod, lambda t, r=False: av.set_text(t)), ic="printer"), botao("Já guardei", guardei, "pr"), esp=10), v=True, esp=14), 480)

    def _duas(self, titulo, texto, sim, f, atual=False, larg=560):
        """Escolher uma senha: duas vezes, com a força à vista."""
        (x, lx) = U.senha(dica="Senha de agora") if atual else (None, None)
        (a, la), (b, lb) = U.senha(dica="Senha"), U.senha(lambda: vai(), "De novo")
        forca, erro = U.Forca().por(0, ""), rotulo("", "gs-perigo", quebra=True, larg=60)
        a.connect("changed", lambda *_: forca.por(*G.nivel(G.bits(a.get_text(), GLib.get_user_name())) if a.get_text() else (0, "")))

        def vai():
            if not ok.get_sensitive():
                return
            if not a.get_text() or a.get_text() != b.get_text():
                return erro.set_text("As duas senhas precisam ser iguais.")
            ok.set_sensitive(False)
            erro.set_text("")

            def errado(e):
                ok.set_sensitive(True)
                erro.set_text(texto_do_erro(e))
            f(x.get_text() if x else None, a.get_text(), self.topo.fechar, errado)
        ok = botao(sim, vai, "pr")
        self.topo.abrir(titulo, caixa(rotulo(texto, "gs-suave", quebra=True, larg=60), *([campo("Senha de agora", lx)] if x else []), caixa((campo("Senha", la),), (campo("De novo", lb),), esp=16, homogeneous=True), forca, erro, caixa(None, botao("Cancelar", self.topo.fechar), ok, esp=10), v=True, esp=13), larg, foco=x or a)

    def _trocar(self):
        def f(velha, nova, fechar, errado):
            def trabalho():
                k = C.Chaveiro()
                k.trocar_senha(k.abrir(velha), nova)
            fazer(trabalho, lambda _r: (fechar(), self.avisar("A senha do cofre mudou.")), errado)
        self._duas("Trocar a senha do cofre", "Para o cofre abrir junto com a entrada, ela precisa ser igual à do computador. Ao trocar a do computador, a do cofre muda junto. O código de recuperação continua o mesmo.", "Trocar", f, True)

    def _pendrive(self):
        def f(_v, s, fechar, errado):
            c = None
            if len(s) < 8:
                return errado(C.ErroCofre("Use pelo menos 8 letras: o pendrive pode ser perdido."))
            c = escolher(self, "Copiar para pendrive", time.strftime("Gurim Safe %Y-%m-%d.kdbx"))
            if not c:
                return errado(C.ErroCofre("Escolha onde salvar."))
            fazer(lambda: salvar_fora(c, self.p.arq.exportar(s)), lambda _r: (fechar(), self.avisar("Cópia feita e conferida. Ela abre com a senha que você escolheu agora.")), errado)
        self._duas("Copiar para pendrive", "As suas senhas vão para um arquivo trancado, que abre no Gurim Safe e no KeePassXC. Escolha uma senha só para ele.", "Escolher onde salvar", f)

    def _exportar(self):
        def vai(_cod):
            c = escolher(self, "Exportar sem proteção", "senhas.csv")
            if c:
                self.tentar(lambda: salvar_fora(c, self.p.sem_protecao()), "Exportado. Qualquer um lê esse arquivo: use e apague.")
        self.topo.perguntar("Exportar sem proteção?", "O arquivo sai com todas as senhas à vista. Qualquer pessoa ou programa que abrir vai ler tudo. Só use para levar as senhas a outro gerenciador e apague logo depois.", "Quero exportar", lambda: self.topo.conferir("Para exportar todas as senhas.", vai), True)

    def _trazer(self):
        ac = Z.procurar()
        prontos = [x["id"] for x in ac if x["pronto"]]
        if not prontos:
            return self.avisar("Não achei cofre antigo aberto nesta sessão." if not ac else " ".join(f"{x['nome']}: {x['motivo']}" for x in ac), True)
        barra = Gtk.ProgressBar()
        self.topo.abrir("Copiando e conferindo", caixa(rotulo("Se o cofre antigo pedir a senha, digite nele.", "gs-suave"), barra, v=True, esp=14), 440, fecha=False)
        cod = self.cod

        def trabalho():
            r = Z.trazer(prontos, cod, lambda n, t: GLib.idle_add(lambda: barra.get_parent() and barra.set_fraction(n / t if t else 0) and False))
            falar({"op": "assumir", "codigo": cod, "origens": prontos})
            return r

        def certo(r):
            self.topo.fechar()
            self.mostrar("programas")
            self.avisar(f"{r['total']} itens conferidos, iguais ao original.")
        fazer(trabalho, certo, lambda e: (self.topo.fechar(), self.avisar(texto_do_erro(e) + " Nada mudou.", True)))

    def _devolver(self):
        def vai():
            if self.tentar(lambda: falar({"op": "devolver", "codigo": self.cod}), "Na próxima entrada, o cofre antigo volta a atender os programas."):
                self.mostrar("ajustes")
        self.topo.perguntar("Voltar ao cofre antigo?", "Vale na próxima vez que você entrar. As suas senhas pessoais continuam aqui. O que os programas guardaram só no Gurim Safe não vai junto: pode ser preciso entrar de novo em alguma conta.", "Voltar", vai, True)


def _escondida():
    try:
        with open(os.path.join(os.environ["XDG_RUNTIME_DIR"], "gurim-desktop", "umbriel.toml")) as f:
            return "cloud.gurimos.Safe" in f.read()
    except (OSError, KeyError):
        return False


# ---- janelas que o serviço chama ----

def _solta(titulo, larg, alt):
    j = Gtk.Window(title=titulo, icon_name="gurim-safe", resizable=True)
    # Na frente de tudo e com o teclado só dela, como o pedido de senha do sistema. Uma janela comum ficaria atrás do programa que está
    # esperando a senha, e ele pareceria travado.
    try:
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell as L
        if X.no_gurim() and L.is_supported():
            L.init_for_window(j)
            L.set_namespace(j, "gurim-safe-pedido")
            L.set_layer(j, L.Layer.OVERLAY)
            L.set_keyboard_mode(j, L.KeyboardMode.EXCLUSIVE)
            for lado in (L.Edge.TOP, L.Edge.BOTTOM, L.Edge.LEFT, L.Edge.RIGHT):
                L.set_anchor(j, lado, True)
            L.set_exclusive_zone(j, -1)
            j.na_frente = larg, alt
    except (ImportError, ValueError):
        pass
    j.set_default_size(*U.util(j, larg, alt))
    j.set_position(Gtk.WindowPosition.CENTER)
    j.connect("destroy", Gtk.main_quit)
    return j


def pedir_abertura():
    """Um programa precisa do cofre e ele está fechado."""
    j = _solta("Gurim Safe", 800, 440)
    t = Topo()

    def aberto(cod):
        fazer(lambda: falar({"op": "abrir", "codigo": cod}), lambda _r: j.destroy(), lambda e: en.erro.set_text(texto_do_erro(e)))
    en = Entrada(aberto, lambda: t.recuperar(aberto), "Um programa precisa de uma senha guardada. Digite a senha do computador para abrir.")
    t.fundo.add(en)
    U.janela(j, t)
    j.connect("key-press-event", lambda _w, e: e.keyval == Gdk.KEY_Escape and (t.esc() or j.destroy() or True))
    j.show_all()
    en.e.grab_focus()
    Gtk.main()


def pedir_permissao():
    """Um programa quer a senha que outro guardou. Fechar a janela é negar."""
    d = json.loads(sys.stdin.read(1 << 20))
    q, nome, r = d["quem"], Q.nome(d["quem"]), {"r": ""}
    j = _solta("Gurim Safe: pedido de acesso", 600, 320)

    def resp(x):
        r["r"] = x
        j.destroy()
    p = Q.programa(q)
    conhecido = d["sistema"] or q.startswith("flatpak:")
    t = rotulo("", "gs-suave", quebra=True, larg=70)
    esc = GLib.markup_escape_text
    t.set_markup(f"Ele pediu <b>{esc(d['item'][:120])}</b>, " + (f"guardada por {esc(Q.nome(d['dono']))}." if d["dono"] else "que ainda não tem dono."))
    onde = q.split(":", 1)[-1]
    chip = rotulo("CONHECIDO" if conhecido else "DESCONHECIDO", "gs-chip" + ("" if conhecido else " nao"))
    topo = caixa(U.inicial(nome, 52, p.get_icon() if p else None), (caixa(rotulo("GURIM SAFE · PEDIDO DE ACESSO", "gs-rot"), rotulo(f"{nome} quer uma senha", "gs-h2", corta=True), v=True, esp=4, valign=Gtk.Align.CENTER),), esp=18)
    vez = botao("Só desta vez", lambda: resp("vez"), "pr")
    c = caixa(topo, t, linha("package-check" if conhecido else "package-x", "Programa do sistema" if d["sistema"] else "Programa Flatpak" if conhecido else "Programa de fora do sistema", onde, chip), linha("eye-off", "O que ele vai ver", "Só esta senha. O resto do cofre continua fechado."),
              None, caixa(botao("Negar", lambda: resp("")), botao("Nunca permitir", lambda: resp("nunca")), None, botao("Sempre permitir", lambda: resp("sempre")), vez, esp=10), v=True, esp=12, m=24)
    U.janela(j, c)
    j.connect("key-press-event", lambda _w, e: e.keyval == Gdk.KEY_Escape and (j.destroy() or True) or e.keyval == Gdk.KEY_Tab and j.get_focus() is None and (c.get_children()[-1].get_children()[0].grab_focus() or True))
    # Quem está digitando em outra janela não pode aceitar sem querer: os botões só valem depois de um instante.
    c.get_children()[-1].set_sensitive(False)
    GLib.timeout_add(700, lambda: (c.get_children()[-1].set_sensitive(True), j.set_focus(None)) and False)
    j.show_all()
    Gtk.main()
    print(r["r"])


def principal(args):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    GLib.set_prgname(ID)
    GLib.set_application_name("Gurim Safe")
    if not Gtk.init_check(None)[0]:
        print("gurim-safe: sem tela", file=sys.stderr)
        return 1
    U.ligar()
    if args[:1] == ["--abrir"]:
        return pedir_abertura()
    if args[:1] == ["--pedido"]:
        return pedir_permissao()
    app = Gtk.Application(application_id=ID + ".Janela", flags=Gio.ApplicationFlags.FLAGS_NONE)

    def ativar(a):
        j = a.get_windows()[0] if a.get_windows() else Janela(a)
        j.show()
        j.present()
    app.connect("activate", ativar)
    return app.run([])
