#!/usr/bin/python3 -I
"""Quebra a regra das sessões de propósito, numa raiz de mentira. Nada do sistema é tocado."""
import os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
from gestor.ambientes import AMBIENTES, MARCA, Recusa, Sistema
falhas = 0


def ok(c, n):
    global falhas
    print("ok   " if c else "FALHA", n)
    falhas += not c


def nova(gde=True, plasma=True):
    r = tempfile.mkdtemp(prefix="gdm-")
    s = Sistema(r)
    os.makedirs(r + "/var/lib/sddm"); os.makedirs(r + "/etc")
    for a, tem in (("gde", gde), ("plasma", plasma)):
        if tem:
            for x in AMBIENTES[a]["sessoes"]:
                s.gravar(f"[Desktop Entry]\nName={a}\nExec=/x\nHidden=false\n\n[Desktop Action a]\nName=y\n", "usr/share", x)
            for x in AMBIENTES[a]["precisa"]:
                s.gravar("#!/bin/sh\n", x); os.chmod(s.p(x), 0o755)
    s.gravar("[Last]\n# nota\nSession=/usr/share/wayland-sessions/plasma.desktop\nUser=ana\n", "var/lib/sddm/state.conf")
    return s


def recusa(f, *a):
    try:
        f(*a)
    except Recusa:
        return True
    return False


L = "usr/local/share/"
s = nova(); ok(s.padrao() == "plasma", "sem escolha gravada, vale a última usada")
s.definir_padrao("gde"); t = s.ler("var/lib/sddm/state.conf")
ok(s.padrao() == "gde" and "gurim-desktop.desktop" in t and "User=ana" in t and "# nota" in t, "troca o padrão sem perder a conta marcada")
ok(not os.path.exists(s.p("etc/sddm.conf.d")), "sem entrada automática, nada é escrito no SDDM")
s.desligar("plasma")
ok(not s.visivel("plasma") and all(s._escondida(x) for x in AMBIENTES["plasma"]["sessoes"]), "desliga o Plasma, no Wayland e no X11")
c = s.ler(L + "wayland-sessions/plasma.desktop"); ok(c.count("Hidden=") == 1 and c.index("Hidden=true") < c.index("[Desktop Action"), "Hidden no grupo certo, uma vez só")
ok("Hidden=false" in s.ler("usr/share/wayland-sessions/plasma.desktop"), "o arquivo do pacote não muda")
ok(recusa(s.desligar, "gde") and s.visivel("gde"), "nunca desliga as duas")
os.unlink(s.p("usr/lib/gurim-desktop/bin/umbriel")); ok(not s.entrada("gde"), "Gurim Desktop quebrado não conta como entrada")
ok(s.conferir() and s.visivel("plasma") and s.padrao() == "plasma", "a rede de proteção traz o Plasma de volta")
s = nova(); os.unlink(s.p("usr/bin/plasmashell")); ok(recusa(s.desligar, "gde") and s.visivel("gde"), "não desliga o Gurim se o Plasma está pela metade")
ok(recusa(s.definir_padrao, "plasma"), "não vira padrão o que está pela metade")
s = nova(plasma=False); ok(recusa(s.desligar, "gde"), "não desliga a única instalada")
s = nova(); s.desligar("plasma"); shutil.rmtree(s.p("usr/share/wayland-sessions")); s.gravar("[Desktop Entry]\nExec=/x\n", "usr/share/wayland-sessions/plasma.desktop")
ok(s.conferir() and s.visivel("plasma"), "remover o Gurim pelo apt com o Plasma desligado: o Plasma volta")
s = nova(); s.gravar("[Desktop Entry]\nName=minha\nExec=/meu\n", L + "wayland-sessions/plasma.desktop"); antes = s.ler(L + "wayland-sessions/plasma.desktop")
ok(recusa(s.desligar, "plasma") and s.ler(L + "wayland-sessions/plasma.desktop") == antes and s.padrao() == "plasma", "sessão feita à mão não é tocada")
s.soltar(); ok(s.ler(L + "wayland-sessions/plasma.desktop") == antes, "nem ao remover o programa")
s = nova(); s.gravar("[Desktop Entry]\nExec=/x\nHidden=true\n", L + "wayland-sessions/gurim-desktop.desktop"); ok(not s.visivel("gde"), "entende o que o instalador escondeu")
s.ligar("gde"); ok(s.visivel("gde"), "e liga de novo")
s.desligar("plasma"); s.soltar(); ok(s.visivel("plasma") and s.visivel("gde"), "remover o Desktop Manager mostra tudo")
s = nova(); s.gravar("[Autologin]\nUser=ana\nSession=plasma\n", "etc/sddm.conf.d/kde.conf"); s.definir_padrao("gde"); ok(s._automatica()[:2] == ("ana", "gurim-desktop.desktop"), "a entrada automática acompanha o padrão")
s = nova(); o = "[General]\nSession=fica\n[Autologin]\nSession=plasma.desktop\nUser=ana\n[Theme]\nCurrent=x\n"; s.gravar(o, "etc/sddm.conf"); s.desligar("plasma"); t = s.ler("etc/sddm.conf")
ok(s._automatica()[1] == "gurim-desktop.desktop" and "Session=fica" in t and "Current=x" in t and s.ler("etc/sddm.conf.antes-do-desktop-manager") == o, "também no sddm.conf, com cópia do original")
s = nova(); s.gravar("lixo\x00\n", "usr/share/wayland-sessions/plasma.desktop"); ok(recusa(s.desligar, "plasma"), "arquivo de sessão estragado: recusa")
s = nova(); s.gravar("# minha\noutra=1\nescolha=plasma\nescolha=plasma", "etc/gurim/desktop.conf"); s.definir_padrao("gde"); ok(s.ler("etc/gurim/desktop.conf") == "# minha\noutra=1\nescolha=gde\n", "guarda o resto do desktop.conf")
s = nova(); s.definir_padrao("gde"); a = os.stat(s.p("etc/gurim/desktop.conf")).st_mtime_ns; s.definir_padrao("gde"); ok(a == os.stat(s.p("etc/gurim/desktop.conf")).st_mtime_ns, "repetir não regrava")
s = nova(); s.gravar("segredo\n", "protegido"); os.unlink(s.p("var/lib/sddm/state.conf")); os.symlink(s.p("protegido"), s.p("var/lib/sddm/state.conf")); s.definir_padrao("gde")
ok(not os.path.islink(s.p("var/lib/sddm/state.conf")) and "segredo" not in s.ler("var/lib/sddm/state.conf") and s.ler("protegido") == "segredo\n", "atalho no lugar do arquivo não leva a leitura nem a gravação para fora")
X = AMBIENTES["plasma"]["sessoes"][1]
s = nova(); s.conferir(); ok(not s._escondida(X), "sem escolha feita, o Plasma X11 fica como está")
s.definir_padrao("gde"); ok(s._escondida(X) and s.visivel("plasma"), "Gurim escolhido: some o Plasma X11, fica o Plasma")
s.desligar("plasma"); s.ligar("plasma"); ok(s._escondida(X) and s.visivel("plasma"), "ligar o Plasma como alternativa não traz o X11")
s.definir_padrao("plasma"); ok(not s._escondida(X), "Plasma escolhido: o X11 aparece")
s = nova(); s.gravar("escolha=gde\n", "etc/gurim/desktop.conf"); s.conferir(); ok(s._escondida(X), "vale também para a escolha feita no instalador")
os.unlink(s.p("usr/lib/gurim-desktop/bin/umbriel")); s.conferir(); ok(s.visivel("plasma"), "Gurim quebrado: o Plasma continua lá")
s = nova(); s.gravar("[Desktop Entry]\nExec=/meu\n", L + X); s.definir_padrao("gde"); ok("/meu" in s.ler(L + X), "sessão X11 feita à mão não é tocada")
from gestor.ambientes import simular, talvez
def apt_falso(direto, orfaos_antes, orfaos_depois, inst=""):
    def correr(args):
        l = lambda ps: "".join(f"Remv {p} [1]\n" for p in ps)
        if args == ["autoremove"]: return l(orfaos_antes)
        return l(direto) + (l(orfaos_antes + orfaos_depois) if "--auto-remove" in args else "") + inst
    return correr
d, o = simular(["plasma-desktop"], apt_falso(["plasma-desktop", "kwin-x11:amd64"], ["meu-antigo"], ["plasma-desktop-data", "upower", "network-manager", "gurim-notes", "libkwin-x11-6"]))
ok(d == ["plasma-desktop", "kwin-x11"] and o == ["plasma-desktop-data", "libkwin-x11-6"], "sobras: só as novas, e nunca rede, energia ou apps do Gurim")
def smart(args):
    sai = [p for p in args if p in ("plasma-desktop", "kscreen", "kactivitymanagerd")] + (["gurim-smart"] if "kscreen" in args else [])
    return "".join(f"Remv {p} [1]\n" for p in sai)
ok("kdenetwork-filesharing" not in talvez("plasma", lambda p: p != "gurim-compartilhar") and "kdenetwork-filesharing" in talvez("plasma", lambda p: True), "a rede do KDE só sai com o Gurim Compartilhar instalado")
ok(simular(["plasma-desktop"], smart, ["kscreen", "kactivitymanagerd"])[0] == ["plasma-desktop", "kactivitymanagerd"], "peça que o Smart usa fica; a que ninguém usa sai")
ok(simular(["x"], lambda a: None) == ([], []), "apt que recusa não vira lista vazia aceita")
ok(simular(["x"], apt_falso(["x"], [], [], "Inst outro (1)\n")) == ([], []), "não aceita troca por outro pacote")
print("falhas =", falhas); sys.exit(bool(falhas))
