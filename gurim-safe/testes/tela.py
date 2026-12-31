"""Abre a janela de verdade, com dados inventados, passa por todas as telas e fotografa. Roda na caixa, com o compositor sem monitor."""
import os, subprocess, sys, time
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, F)
from safe import janela as J, ui as U, cofre as C, servico as V
from safe.ui import GLib, Gtk, Gdk
TEMA = os.environ.get("GURIM_TEMA", "escuro"); FOTOS = "/projeto/local/testes/fotos"; ERROS = []
sys.excepthook = lambda t, e, tb: (ERROS.append(repr(e)), sys.__excepthook__(t, e, tb))
GLib.set_prgname(J.ID); os.makedirs(C.pasta(), 0o700, True); J.A.situar(True, []); J.A.gravar(fechar=0)
GLib.setenv("PYTHONUNBUFFERED", "1", True); Gtk.init_check(None); U.ligar(); CTX = GLib.MainContext.default()


def espera(s=.5, ate=None):
    f = time.monotonic() + (s if ate is None else 20)
    while time.monotonic() < f and not (ate and ate()):
        while CTX.pending(): CTX.iteration(False)
        time.sleep(.01)
    if ate and not ate(): raise SystemExit("ESPERA ESTOUROU: " + " | ".join(x.get_text() for x in todos(j, Gtk.Label) if x.get_mapped() and x.get_text()))


def foto(n): espera(.45); subprocess.run(["grim", f"{FOTOS}/safe-{n}-{TEMA}.png"]); print("foto", n)


def todos(w, t):
    r = [w] if isinstance(w, t) else []
    if isinstance(w, Gtk.Container): w.forall(lambda x: r.extend(todos(x, t)))
    return r


def roda(*a):
    """Um programa de fora que precisa da janela viva para responder."""
    p = subprocess.Popen(a, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); espera(ate=lambda: p.poll() is not None); return p.stdout.read()


def focar():
    import json
    U_ = "/projeto/local/pronto/bin/umbriel"; w = json.loads(roda(U_, "windows", "--json")); [roda(U_, "msg", "window-focus", str(x["id"])) for x in w if x["app_id"] == J.ID]


def tecla(*a): roda("wtype", "-s", "400", *a, "-s", "300")
def cola(*a): return roda("wl-paste", *a)
def bt(w, nome): return next(b for b in todos(w, Gtk.Button) if b.get_mapped() and (b.get_accessible().get_name() == nome or getattr(b, "texto", None) and b.texto.get_text() == nome or b.get_label() == nome))
def campos(w): return [e for e in todos(w, Gtk.Entry) if e.get_mapped()]


app = Gtk.Application(application_id=J.ID + ".Janela"); app.register(None); j = J.Janela(app); j.show(); j.present(); espera(1.2)
if "tamanho" in sys.argv: j.resize(int(sys.argv[2]), int(sys.argv[3]))
foto("1-criar"); e = campos(j); [x.set_text("senha de teste") for x in e]; bt(j, "Criar o cofre").clicked(); espera(ate=lambda: j.p); espera(.6); foto("2-trazer")
if not [b for b in todos(j, Gtk.Button) if b.get_mapped() and getattr(b, "texto", None) and b.texto.get_text() == "Abrir o cofre"]: bt(j, "Agora não").clicked(); espera(.4)
foto("3-codigo"); c = [x for x in todos(j, Gtk.CheckButton) if x.get_mapped()][0]; c.set_active(True); bt(j, "Abrir o cofre").clicked(); espera(.6); foto("4-vazio")
j.p.criar_varios([{"nome": n, "usuario": u, "site": s, "senha": x, **k} for n, u, s, x, k in (
    ("Loja do Bairro", "ana@exemplo.com", "loja.exemplo.com", "Vento7-Caju-Remo4-Pipa-Moleque", {"codigo": "JBSWY3DPEHPK3PXP", "obs": "Entrega à tarde. Falar com o porteiro."}), ("Banco Horizonte", "agência e conta", "banco.exemplo.com", "Tr3m-Azul-Cabrito-Lampada9", {"favorito": True, "sensivel": True}),
    ("Correio da escola", "ana.souza", "escola.exemplo.com", "ana2010", {}), ("Energia da cidade", "cliente 0042", "", "Repetida-Comprida-77-Foz", {}), ("Rede de casa", "roteador", "", "Repetida-Comprida-77-Foz", {}), ("Tevê e filmes", "ana@exemplo.com", "filmes.exemplo.com", "Ganso8*Prateleira*Nuvem", {}),
    ("Viagens Mar Azul", "ana@exemplo.com", "viagens.exemplo.com", "Xale4*Tartaruga*Milho", {}), ("Jogos em família", "ana_joga", "", "Pedra9*Colher*Vinagre", {}), ("Farmácia Central", "ana@exemplo.com", "", "Muro2*Panqueca*Violeta", {}), ("Prefeitura", "cadastro de imóvel", "", "Fogo3*Zebra*Quintal", {}))])
j.p.criar(nome="Alarme da casa", obs="Painel da sala: 0000\nTrocar a pilha em março.", nota=True)
j.mostrar("senhas", next(i["id"] for i in j.p.listar() if i["nome"] == "Loja do Bairro")); espera(.3); j.lista.get_selected_row().grab_focus(); focar(); espera(.4); print("ativa:", j.is_active()); tecla("-k", "Return"); espera(.5); foto("5-cofre"); print("colado:", cola("-n"), "tipos:", cola("-l").decode().split(), "marca:", cola("-n", "-t", "x-kde-passwordManagerHint"))
bt(j, "Apagar já").clicked(); espera(.4); print("depois de apagar:", cola("-n"))
bt(j, "Mostrar a senha").clicked(); foto("6-mostrar")
j.editar(None); foto("7-nova"); j.topo.fechar(); j.editar(j.escolhido); foto("8-editar"); j.topo.fechar(); j.editar(None, nota=True); foto("9-nota"); j.topo.fechar()
j.mostrar("notas"); foto("10-notas"); j.mostrar("codigos"); espera(.2); j.mostrar("saude"); foto("11-saude")
for r, a in (("Chrome Safe Storage", "chrome"), ("Conta do VS Code", "code")): subprocess.run(["secret-tool", "store", "--label=" + r, "application", a], input=b"x", timeout=20)
j.mostrar("programas"); foto("12-programas"); j.mostrar("copias"); foto("13-copias"); j.mostrar("ajustes"); foto("14-ajustes")
bt(j, "Trocar").clicked(); foto("15-trocar"); j.topo.fechar(); j.mostrar("senhas", next(i["id"] for i in j.p.listar() if i["sensivel"])); espera(.2); bt(j, "Mostrar a senha").clicked(); foto("16-conferir"); campos(j.topo.folhas[-1])[0].set_text("errada"); bt(j.topo.folhas[-1], "Continuar").clicked(); espera(1.5); print("folha continua:", bool(j.topo.folhas)); campos(j.topo.folhas[-1])[0].set_text("senha de teste"); bt(j.topo.folhas[-1], "Continuar").clicked(); espera(ate=lambda: not j.topo.folhas); foto("17-conferida")
i = j.p.item(j.escolhido); j.apagar(i); foto("18-apagar"); bt(j.topo.folhas[-1], "Apagar").clicked(); espera(.3); foto("19-desfazer"); bt(j, "Desfazer").clicked(); espera(.3); print("voltou:", any(x["nome"] == i["nome"] for x in j.p.listar()))
j.trancar(); foto("20-bloqueado"); print("fechado:", j.p, j.cod); j.entrada.e.set_text("nada"); j.entrada.tentar(); espera(1.5); foto("21-errada"); j.topo.recuperar(j._entrou); foto("22-recuperar"); j.topo.fechar(); j.entrada.e.set_text("senha de teste"); j.entrada.tentar(); espera(ate=lambda: j.p); espera(.4); print("reaberto:", len(j.p.listar("tudo")))
for n, a, e in (("23-pedido", "--pedido", '{"quem": "/usr/bin/gurim-player", "sistema": true, "item": "Rádio da cidade", "dono": "/usr/bin/secret-tool"}'), ("24-pedido-fora", "--pedido", '{"quem": "python3.14:/home/ana/teste/programa-antigo.py", "sistema": false, "item": "Chrome Safe Storage", "dono": null}'), ("25-abrir", "--abrir", "")):
    p = subprocess.Popen([sys.executable, "-I", F + "/bin/gurim-safe", a], stdin=subprocess.PIPE, stdout=subprocess.PIPE); p.stdin.write(e.encode()); p.stdin.close(); espera(2.2); foto(n)
    if n == "23-pedido": tecla(*["-k", "Tab"] * 4, "-k", "Return", "-s", "600")
    else: tecla("-k", "Escape")
    espera(.6); print(n, "respondeu:", p.stdout.read() if p.poll() is not None else "NÃO SAIU", p.poll()); p.kill()
j.close(); espera(.3); print("erros:", ERROS)
