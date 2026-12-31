"""Abre as telas de verdade na caixa, com uma raiz de mentira, clica, quebra e fotografa."""
import importlib.machinery as m, importlib.util as u, os, subprocess, sys, tempfile, time
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, F)
os.environ["GDM_APLICAR"] = F + "/testes/falso"
l = m.SourceFileLoader("gdm", F + "/bin/gurim-desktop-manager"); J = u.module_from_spec(u.spec_from_loader("gdm", l)); l.exec_module(J)
from gestor.ambientes import AMBIENTES, Sistema
Gtk, GLib = J.Gtk, J.GLib; TEMA = os.environ.get("GURIM_TEMA", "escuro"); CTX = GLib.MainContext.default(); ERROS, falhas = [], 0
sys.excepthook = lambda t, e, tb: (ERROS.append(repr(e)), sys.__excepthook__(t, e, tb))
J.em_uso = lambda a: a == "gde"; J.versao = lambda p: {"gurim-desktop": "0.1.0~beta2.8", "plasma-workspace": "4:6.6.4-0ubuntu1"}.get(p)
TEM = ("gurim-files", "gurim-store", "gurim-update"); J.candidatos = lambda: {p: [p in TEM, 1500000] for p in [*J.APPS, "gurim-desktop", "gurim-login", "gurim-pin"] if p != "gurim-davinci"}
app = Gtk.Application(application_id="cloud.gurimos.DesktopManager"); app.register(None); GLib.set_prgname("cloud.gurimos.DesktopManager")


def raiz(gde=True, plasma=True):
    r = tempfile.mkdtemp(); s = Sistema(r); os.makedirs(r + "/var/lib/sddm"); os.environ["GDM_RAIZ"] = r
    for a, tem in (("gde", gde), ("plasma", plasma)):
        if tem:
            for x in AMBIENTES[a]["sessoes"]: s.gravar("[Desktop Entry]\nExec=/x\n", "usr/share", x)
            for x in AMBIENTES[a]["precisa"]: s.gravar("#!/bin/sh\n", x); os.chmod(s.p(x), 0o755)
    J.Sistema = lambda: Sistema(r); return s


def espera(s=.5, ate=None):
    f = time.monotonic() + (s if ate is None else 12)
    while time.monotonic() < f and not (ate and ate()):
        while CTX.pending(): CTX.iteration(False)
        time.sleep(.01)


def todos(w, t):
    r = [w] if isinstance(w, t) else []
    if isinstance(w, Gtk.Container): w.forall(lambda x: r.extend(todos(x, t)))
    return r


def textos(j): return " | ".join(x.get_text() for x in todos(j, Gtk.Label) if x.get_mapped()).replace("\u00a0", " ")
def bt(j, t): return next((b for b in todos(j, Gtk.Button) if b.get_mapped() and (b.get_label() or "").startswith(t)), None)
def foto(n): espera(.7); subprocess.run(["grim", f"/projeto/local/testes/fotos/gdm-{n}-{TEMA}.png"])
def ok(c, n):
    global falhas
    print("ok   " if c else "FALHA", n, flush=True); falhas += not c
def abre(modo=""): j = J.Janela(app, modo); j.present(); espera(.6); return j
def cabe(j, n):
    """O tamanho de verdade, e nada cortado: todo botão e todo texto inteiros dentro da janela."""
    espera(.5); d = j.fora.get_allocation(); a = j.get_size(); fora = []
    for w in todos(j.fora, Gtk.Button) + todos(j.fora, Gtk.Label):
        if w.get_mapped():
            x, y = w.translate_coordinates(j.fora, 0, 0); m = w.get_preferred_size()[1]; z = w.get_allocation()
            if x < 0 or y < 0 or x + z.width > d.width or y + z.height > d.height: fora.append((w.get_accessible().get_name(), x, y))
            if isinstance(w, Gtk.Label) and not w.get_ellipsize() and z.width < m.width and not w.get_line_wrap(): fora.append(("apertado", w.get_text()))
    for b in getattr(j, "botoes", {}).values():
        if not b.get_child() or not b.get_mapped(): continue
        l = b.get_child().get_children(); t, k = l[1], l[-1]
        if t.get_allocation().x + t.get_preferred_size()[1].width > k.get_allocation().x: fora.append(("encosta", b.get_accessible().get_name()))
    ok(a[0] <= 1300 and a[1] <= 720 and not fora, f"{n} inteira e cabe em 1366x768: {a[0]}x{a[1]} {fora[:4] or ''}")
def fim(j): j.ocupado = False; j.destroy(); espera(.2)


s = raiz(); s.definir_padrao("gde"); os.makedirs(J.CONFIG, exist_ok=True); open(J.CONFIG + "/painel.json", "w").write("{}")
j = abre(); cabe(j, "principal"); foto("96"); ch = todos(j, Gtk.Switch); ok(len(ch) == 2 and all(c.get_active() for c in ch), "as duas ligadas")
ok(not bt(j, "Desinstalar").get_sensitive(), "não desinstala a que está em uso")
ch[1].activate(); espera(ate=lambda: not s.visivel("plasma") and not j.ocupado); espera(.3); ok("DESLIGADO" in textos(j) and not todos(j, Gtk.Switch)[0].get_sensitive(), "desliga o Plasma e trava a chave do Gurim"); foto("97")
bt(j, "Ligar e usar").clicked(); espera(ate=lambda: s.padrao() == "plasma" and not j.ocupado); espera(.3); ok(s.visivel("plasma") and "DESLIGADO" not in textos(j), "liga de novo e vira padrão")
os.environ["GDM_QUEBRA"] = "senha"; todos(j, Gtk.Switch)[1].activate(); espera(1.2); ok("senha não foi confirmada" in textos(j) and todos(j, Gtk.Switch)[1].get_active(), "senha negada: nada muda e a chave volta"); foto("senha")
os.environ["GDM_QUEBRA"] = "caiu"; bt(j, "Usar como").clicked(); espera(1.2); ok("não terminou" in textos(j) and bt(j, "Usar como"), "o ajudante morreu no meio: avisa e segue usável")
del os.environ["GDM_QUEBRA"]; j.desinstalar("plasma"); espera(.6); d = next(w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.MessageDialog) and w.get_mapped()); ok("Saem" in textos(d), "pergunta antes de desinstalar"); foto("desinstalar"); d.response(Gtk.ResponseType.CANCEL); espera(.3); ok(s.instalado("plasma"), "cancelar não faz nada"); fim(j)
os.unlink(J.CONFIG + "/painel.json"); J.em_uso = lambda a: False; s = raiz(); j = abre(); todos(j, Gtk.Switch)[1].activate(); espera(.8); ok(s.visivel("plasma") and "Entre uma vez" in textos(j), "sem ter usado o Gurim Desktop, não desliga o Plasma"); foto("primeiro-use"); fim(j)
s = raiz(gde=False); j = abre(); ok("NÃO INSTALADO" in textos(j) and not todos(j, Gtk.Switch)[0].get_sensitive(), "Gurim ainda não instalado"); foto("sem-gde"); fim(j)
s = raiz(); os.unlink(s.p("usr/lib/gurim-desktop/bin/umbriel")); j = abre(); ok("INCOMPLETO" in textos(j) and bt(j, "Consertar"), "instalação quebrada oferece conserto"); fim(j)
s = raiz(gde=False); j = abre("primeiro"); cabe(j, "primeiro uso"); foto("98"); bt(j, "Continuar").clicked(); espera(ate=lambda: bt(j, "Instalar com")); cabe(j, "escolha dos apps"); foto("98b")
ok(bt(j, "Instalar com 21 apps") and "Indisponível" in textos(j) and "Já instalado" in textos(j), "21 recomendados, os instalados e os indisponíveis de fora")
bt(j, "Nenhum").clicked(); espera(.3); ok(bt(j, "Continuar") and not bt(j, "Só o"), "nenhum app: só segue"); bt(j, "Todos").clicked(); espera(.3); ok(bt(j, "Instalar com 26"), "todos os que faltam")
bt(j, "Voltar").clicked(); espera(.3); bt(j, "Continuar").clicked(); espera(.5); ok(bt(j, "Instalar com 26"), "voltar não perde a escolha"); bt(j, "Recomendados").clicked()
os.environ["GDM_PASSO"] = ".3"; bt(j, "Instalar com").clicked(); espera(1.6); cabe(j, "instalando"); foto("98c"); j.close(); espera(.2); ok(not j.get_mapped() and j.ocupado, "fechar no meio: continua em segundo plano"); j.present(); espera(ate=lambda: not j.ocupado); espera(.4)
ok("Tudo instalado" in textos(j) and os.path.exists(J.CONFIG + "/aplicativos-perguntado"), "termina e não pergunta de novo na primeira entrada"); cabe(j, "pronto"); foto("pronto"); fim(j)
os.environ["GDM_PASSO"] = ".02"; os.environ["GDM_QUEBRA"] = "um"; j = abre("primeiro"); bt(j, "Continuar").clicked(); espera(ate=lambda: bt(j, "Instalar com")); bt(j, "Instalar com").clicked(); espera(ate=lambda: bt(j, "Concluir")); ok("1 app não instalou" in textos(j), "um app falha, os outros seguem"); fim(j)
os.environ["GDM_QUEBRA"] = "rede"; j = abre("primeiro"); bt(j, "Continuar").clicked(); espera(ate=lambda: bt(j, "Só o")); bt(j, "Só o").clicked(); espera(ate=lambda: bt(j, "Fechar")); ok("Confira a internet" in textos(j) and bt(j, "Tentar de novo"), "sem internet: explica e deixa tentar de novo"); cabe(j, "falha"); foto("rede")
del os.environ["GDM_QUEBRA"]; bt(j, "Tentar de novo").clicked(); espera(ate=lambda: bt(j, "Concluir")); ok(bt(j, "Concluir"), "tentar de novo funciona"); fim(j)
J.candidatos = lambda: {}; j = abre("apps"); espera(ate=lambda: "Não consegui ler" in textos(j)); ok("Não consegui ler" in textos(j) and not bt(j, "Instalar").get_sensitive(), "sem lista de programas: avisa"); fim(j)
ok(not ERROS, "nenhum erro no código " + "; ".join(ERROS[:3])); print("falhas =", falhas)
