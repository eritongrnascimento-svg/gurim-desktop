"""As áreas de trabalho do Gurim OS: o que está instalado, o que aparece na tela de entrada e qual é o padrão.

Esconder uma sessão é criar uma cópia dela com Hidden=true em /usr/local/share, que o SDDM lê antes de /usr/share (a mesma regra do instalador).
O arquivo do pacote nunca muda. A escolha fica em /etc/gurim/desktop.conf. Uma das duas que funcione fica sempre à vista.
"""
import glob
import os
import re
import tempfile

# O Plasma inteiro, na mesma lista que a imagem do Gurim OS usa. Uma peça nova do Plasma entra aqui: o que não está na lista ficaria de sobra.
PLASMA = ("plasma-desktop", "plasma-workspace", "plasma-session-wayland", "plasma-session-x11", "kwin-wayland", "kwin-x11", "kwin-addons", "kwin-style-aurorae",
          "systemsettings", "powerdevil", "plasma-nm", "bluedevil", "plasma-widgets-addons", "ksystemstats", "milou", "polkit-kde-agent-1", "kde-config-sddm",
          "sddm-theme-breeze", "kde-config-screenlocker", "kde-config-gtk-style", "kde-config-flatpak", "xdg-desktop-portal-kde", "plasma-browser-integration",
          "plasma-disks", "plasma-firewall", "kwin-better-blur-dx-gurim")
# Peças do Plasma que outro programa pode usar (o Gurim Smart antigo usa as duas primeiras): só saem se ninguém mais precisar delas.
TALVEZ = ("kscreen", "plasma-pa", "kactivitymanagerd")
# Peças sem janela que os apps do Gurim também usam: entram com o Plasma, mas não saem com ele.
DOS_DOIS = ("plasma-integration", "breeze", "breeze-gtk-theme", "qml6-module-org-kde-ksysguard")
# Nunca saem junto com uma área de trabalho, nem como sobra: sem eles o PC fica sem entrada, rede, som ou apps.
FICAM = r"(gurim-(?!desktop$)|ilha$|sddm$|network-manager|bluez|upower|power-profiles-daemon|pipewire|wireplumber|polkitd|pkexec|xwayland|xdg-desktop-portal(-gtk|-wlr)?$|kio6$|kwallet|libpam-|linux-|nvidia-|systemd|dbus|apt$|python3$)"

AMBIENTES = {
    "gde": {"nome": "Gurim Desktop", "sessoes": ("wayland-sessions/gurim-desktop.desktop",),
            "precisa": ("usr/lib/gurim-desktop/sessao", "usr/lib/gurim-desktop/bin/umbriel", "usr/bin/ilha"),
            "pacotes": ("gurim-desktop", "gurim-login", "gurim-pin"), "opcionais": (), "remover": ("gurim-desktop",), "talvez": (), "podem_sair": r"gurim-desktop$", "rodando": "umbriel"},
    "plasma": {"nome": "KDE Plasma", "sessoes": ("wayland-sessions/plasma.desktop", "xsessions/plasmax11.desktop"),
               "precisa": ("usr/bin/startplasma-wayland", "usr/bin/kwin_wayland", "usr/bin/plasmashell"),
               "pacotes": ("plasma-desktop", "plasma-workspace", "plasma-session-wayland"), "opcionais": PLASMA[3:] + TALVEZ + DOS_DOIS, "remover": PLASMA, "talvez": TALVEZ + ("kdenetwork-filesharing",),
               "podem_sair": r"(plasma-|kwin-|kde-config-|kinfocenter$|krdp$|kscreen$|kactivitymanagerd$|kdenetwork-filesharing$|kdeplasma-addons)", "rodando": "plasmashell"},
}
MARCA = "X-Gurim-DesktopManager=true"


PENDENTE = "var/lib/gurim-desktop-manager/remover"  # a área que sai quando o PC ligar


def simular(alvo, correr, talvez=()):
    """O que sai ao remover estes pacotes: (diretos, sobras). Os de "talvez" só entram se não levarem nenhum outro programa. Sobra é só o que fica sem uso por causa disto; o que já estava sem uso não é tocado.

    correr(argumentos) devolve a saída do apt-get simulado, ou None se ele recusou.
    """
    def saem(t):
        return [p.split(":")[0] for p in re.findall(r"^(?:Remv|Purg) (\S+)", t or "", re.M)]
    base = set(saem(correr(["remove", "--", *alvo])))
    for p in talvez:
        com = set(saem(correr(["remove", "--", *alvo, p])))
        if com and com <= base | {p}:
            alvo, base = [*alvo, p], com
    direto = correr(["remove", "--", *alvo])
    if direto is None or re.search(r"^Inst ", direto, re.M):
        return [], []
    diretos = saem(direto)
    ja_sobravam = set(saem(correr(["autoremove"])))
    sobras = [p for p in saem(correr(["--auto-remove", "remove", "--", *alvo])) if p not in diretos and p not in ja_sobravam and not re.match(FICAM, p)]
    return diretos, sobras


class Recusa(Exception):
    """Um pedido que deixaria a pessoa sem entrada, ou que mexeria no que não é nosso."""


def outro(a):
    return "plasma" if a == "gde" else "gde"


def _chaves(texto):
    """Só as chaves do grupo [Desktop Entry]."""
    d, dentro = {}, False
    for l in texto.splitlines():
        l = l.strip()
        if l.startswith("["):
            dentro = l == "[Desktop Entry]"
        elif dentro and "=" in l and not l.startswith("#"):
            k, v = l.split("=", 1)
            d.setdefault(k.strip(), v.strip())
    return d


class Sistema:
    def __init__(self, raiz="/"):
        self.raiz = raiz

    def p(self, *c):
        return os.path.join(self.raiz, *c)

    def ler(self, *c):
        try:
            with open(self.p(*c), encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return None

    def _estado_do_login(self):
        """A pasta é da conta sddm: um atalho ali não pode levar a leitura para um arquivo protegido."""
        try:
            with os.fdopen(os.open(self.p("var/lib/sddm/state.conf"), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), encoding="utf-8", errors="replace") as f:
                return f.read(65536)
        except OSError:
            return ""

    def gravar(self, texto, *c, dono=None):
        """De uma vez só: se faltar luz no meio, fica o arquivo antigo inteiro."""
        alvo = self.p(*c)
        os.makedirs(os.path.dirname(alvo), mode=0o755, exist_ok=True)
        fd, novo = tempfile.mkstemp(prefix=".gurim-", dir=os.path.dirname(alvo))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(texto)
                f.flush()
                os.fchmod(f.fileno(), 0o644)
                if dono:
                    os.fchown(f.fileno(), *dono)
                os.fsync(f.fileno())
            os.replace(novo, alvo)
        except BaseException:
            if os.path.lexists(novo):
                os.unlink(novo)
            raise

    # ---- leitura ----
    def instalado(self, a):
        return os.path.isfile(self.p("usr/share", AMBIENTES[a]["sessoes"][0]))

    def funciona(self, a):
        """Instalado e com as peças principais no lugar. Só este conta como entrada de verdade."""
        return self.instalado(a) and all(os.access(self.p(x), os.X_OK) for x in AMBIENTES[a]["precisa"])

    def _escondida(self, s):
        t = self.ler("usr/local/share", s)
        if t is None:
            t = self.ler("usr/share", s) or ""
        c = _chaves(t)
        return "true" in (c.get("Hidden", "").lower(), c.get("NoDisplay", "").lower())

    def visivel(self, a):
        return self.instalado(a) and not self._escondida(AMBIENTES[a]["sessoes"][0])

    def entrada(self, a):
        return self.funciona(a) and self.visivel(a)

    def padrao(self):
        m = re.search(r"^\s*escolha=(gde|plasma)\s*$", self.ler("etc/gurim/desktop.conf") or "", re.M)
        if m and self.visivel(m[1]):
            return m[1]
        ultima = os.path.basename(self.ultima() or "")
        for a, d in AMBIENTES.items():
            if self.visivel(a) and ultima in [os.path.basename(s) for s in d["sessoes"]]:
                return a
        return next((a for a in AMBIENTES if self.visivel(a)), None)

    def ultima(self):
        m = re.search(r"^Session=(.*)$", self._estado_do_login(), re.M)
        return m[1].strip() if m else None

    def estado(self):
        return {a: {"instalado": self.instalado(a), "funciona": self.funciona(a), "visivel": self.visivel(a)} for a in AMBIENTES} | {"padrao": self.padrao()}

    # ---- mudanças ----
    def _nossa(self, s):
        """A cópia em /usr/local é deste programa ou do instalador? Uma sessão que o administrador escreveu não se toca."""
        t = self.ler("usr/local/share", s)
        if t is None:
            return True
        if os.path.islink(self.p("usr/local/share", s)):
            return False
        c = _chaves(t)
        return MARCA in t or (c.get("Hidden") == "true" and "Exec" in c)

    def _esconder(self, s):
        t = self.ler("usr/share", s)
        if t is None:
            return
        if not self._nossa(s):
            raise Recusa(f"Existe uma sessão feita à mão em /usr/local/share/{s}. Para não apagar nada, parei aqui.")
        linhas, saida, dentro = t.splitlines(), [], False
        for l in linhas:
            if l.strip().startswith("["):
                dentro = l.strip() == "[Desktop Entry]"
                saida.append(l)
                if dentro:
                    saida += ["Hidden=true", MARCA]
            elif not (dentro and re.match(r"\s*(Hidden|NoDisplay)\s*=", l)):
                saida.append(l)
        if "Hidden=true" not in saida:
            raise Recusa("O arquivo desta sessão está estragado. Nada mudou.")
        self.gravar("\n".join(saida) + "\n", "usr/local/share", s)

    def _mostrar(self, a):
        for s in AMBIENTES[a]["sessoes"]:
            if os.path.lexists(self.p("usr/local/share", s)) and self._nossa(s):
                os.unlink(self.p("usr/local/share", s))

    def ligar(self, a):
        if not self.funciona(a):
            raise Recusa(f"O {AMBIENTES[a]['nome']} não está instalado por inteiro. Instale de novo antes de ligar.")
        self._mostrar(a)
        if not self.visivel(a):
            raise Recusa(f"Uma sessão feita à mão em /usr/local/share esconde o {AMBIENTES[a]['nome']}. Nada mudou.")
        self._so_com_plasma()

    def _so_com_plasma(self):
        """O Plasma X11 só aparece para quem escolheu o Plasma. Com o Gurim Desktop escolhido, fica só o Plasma Wayland, como alternativa."""
        x = AMBIENTES["plasma"]["sessoes"][1]
        escolheu_gde = re.search(r"^\s*escolha=gde\s*$", self.ler("etc/gurim/desktop.conf") or "", re.M)
        if escolheu_gde and self.entrada("gde") and os.path.exists(self.p("usr/share", x)) and not self._escondida(x) and self._nossa(x):
            self._esconder(x)

    def desligar(self, a):
        b = outro(a)
        if not self.instalado(a):
            raise Recusa(f"O {AMBIENTES[a]['nome']} não está instalado.")
        if not self.entrada(b):
            raise Recusa(f"O {AMBIENTES[b]['nome']} não está pronto para entrar. Desligar o {AMBIENTES[a]['nome']} agora deixaria o PC sem entrada.")
        for s in AMBIENTES[a]["sessoes"]:  # antes de mudar a primeira: ou todas, ou nenhuma
            if not self._nossa(s):
                raise Recusa(f"Existe uma sessão feita à mão em /usr/local/share/{s}. Para não apagar nada, parei aqui.")
        self.definir_padrao(b)
        for s in AMBIENTES[a]["sessoes"]:
            self._esconder(s)

    def definir_padrao(self, a):
        if not self.funciona(a):
            raise Recusa(f"O {AMBIENTES[a]['nome']} não está instalado por inteiro.")
        self.ligar(a)
        t = self.ler("etc/gurim/desktop.conf")
        if t is None:
            t = "# Área de trabalho escolhida (gde ou plasma)\n"
        novo = re.sub(r"^\s*escolha=.*\n?", "", t, flags=re.M)
        novo += ("" if novo.endswith("\n") or not novo else "\n") + f"escolha={a}\n"
        if novo != t:
            self.gravar(novo, "etc/gurim/desktop.conf")
        self._mostrar(a)  # com a escolha já gravada, o Plasma volta com as duas sessões dele
        self._so_com_plasma()
        self._ultima(a)
        self._entrada_automatica(a)

    def _ultima(self, a):
        """A sessão que já vem marcada na tela de entrada."""
        pasta = self.p("var/lib/sddm")
        if not os.path.isdir(pasta):
            return
        s = f"Session=/usr/share/{AMBIENTES[a]['sessoes'][0]}"
        t = self._estado_do_login()
        if re.search(r"^Session=.*$", t, re.M):
            novo = re.sub(r"^Session=.*$", s, t, flags=re.M)
        elif "[Last]" in t:
            novo = t.replace("[Last]", "[Last]\n" + s, 1)
        else:
            novo = t + ("\n" if t and not t.endswith("\n") else "") + f"[Last]\n{s}\n"
        if novo != t:
            i = os.stat(pasta)
            self.gravar(novo, "var/lib/sddm/state.conf", dono=(i.st_uid, i.st_gid) if os.geteuid() == 0 else None)

    def _automatica(self):
        """(usuário, sessão, arquivo) da entrada sem senha, na ordem em que o SDDM lê."""
        u = s = f = None
        arqs = sorted(glob.glob(self.p("usr/lib/sddm/sddm.conf.d/*.conf"))) + sorted(glob.glob(self.p("etc/sddm.conf.d/*.conf"))) + [self.p("etc/sddm.conf")]
        for a in arqs:
            grupo = None
            for l in (self.ler(a) or "").splitlines():
                l = l.strip()
                if l.startswith("["):
                    grupo = l
                elif grupo == "[Autologin]" and "=" in l and not l.startswith("#"):
                    k, v = (x.strip() for x in l.split("=", 1))
                    if k == "User":
                        u = v
                    elif k == "Session":
                        s, f = v, a
        return u, s, f

    def _entrada_automatica(self, a):
        """Quem entra sem senha entra no padrão. Sem entrada automática, nada é escrito."""
        quer = os.path.basename(AMBIENTES[a]["sessoes"][0])
        u, s, f = self._automatica()
        if not u or s in (quer, quer.removesuffix(".desktop")):
            return
        if f == self.p("etc/sddm.conf"):  # este é lido por último: só mudando nele
            t = self.ler("etc/sddm.conf")
            if self.ler("etc/sddm.conf.antes-do-desktop-manager") is None:
                self.gravar(t, "etc/sddm.conf.antes-do-desktop-manager")
            partes = re.split(r"(?m)^(?=\s*\[)", t)
            t = "".join(re.sub(r"(?m)^(\s*Session\s*=).*$", rf"\g<1>{quer}", x) if x.strip().startswith("[Autologin]") else x for x in partes)
            self.gravar(t, "etc/sddm.conf")
        else:
            self.gravar(f"# Criado pelo Desktop Manager: a entrada automática usa a área de trabalho padrão.\n[Autologin]\nSession={quer}\n", "etc/sddm.conf.d/zzz-gurim-desktop-manager.conf")

    def conferir(self):
        """Rede de proteção, ao ligar o PC e quando um pacote muda: se ninguém pode entrar, mostra o que funciona. Devolve o que fez."""
        feito = []
        if not any(self.entrada(a) for a in AMBIENTES):
            for a in AMBIENTES:
                if self.funciona(a) and not self.visivel(a):
                    self._mostrar(a)
                    if self.visivel(a):
                        feito.append(f"{AMBIENTES[a]['nome']} voltou à tela de entrada")
        for a, d in AMBIENTES.items():  # sobras de uma sessão que já foi desinstalada
            for s in d["sessoes"]:
                if os.path.lexists(self.p("usr/local/share", s)) and not os.path.exists(self.p("usr/share", s)) and self._nossa(s):
                    os.unlink(self.p("usr/local/share", s))
        vivos = [a for a in AMBIENTES if self.entrada(a)]
        marcado = os.path.basename(self.ultima() or "")
        dos = {os.path.basename(s): a for a, d in AMBIENTES.items() for s in d["sessoes"]}
        if vivos and marcado in dos and dos[marcado] not in vivos:
            self.definir_padrao(vivos[0])
            feito.append(f"{AMBIENTES[vivos[0]]['nome']} virou o padrão")
        self._so_com_plasma()
        return feito

    def soltar(self):
        """Ao remover o Desktop Manager: tudo volta a aparecer, porque não haveria mais como ligar."""
        for a in AMBIENTES:
            self._mostrar(a)
        f = self.p("etc/sddm.conf.d/zzz-gurim-desktop-manager.conf")
        if os.path.lexists(f):
            os.unlink(f)


def versao(pacote):
    """Lida do dpkg, sem rodar nada como administrador."""
    import subprocess
    r = subprocess.run(["dpkg-query", "-W", "-f", "${db:Status-Status} ${Version}", pacote], capture_output=True, text=True, check=False).stdout
    return r.split(" ", 1)[1] if r.startswith("installed ") else None


def talvez(a, ver=versao):
    """As peças de TALVEZ que estão no PC. O compartilhamento de rede do KDE só sai se o Gurim Compartilhar estiver no lugar dele."""
    return [p for p in AMBIENTES[a]["talvez"] if ver(p) and (p != "kdenetwork-filesharing" or ver("gurim-compartilhar"))]


def em_uso(a, proc="/proc"):
    """Alguém está com esta área de trabalho aberta agora?"""
    nome = AMBIENTES[a]["rodando"]
    for p in os.listdir(proc):
        if p.isdigit():
            try:
                with open(f"{proc}/{p}/comm") as f:
                    if f.read().strip() == nome:
                        return True
            except OSError:
                pass
    return False
