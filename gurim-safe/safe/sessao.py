"""Quem atende os programas nesta sessão.

O Gurim Safe só assume no Gurim Desktop. No Plasma e em qualquer outra sessão os cofres antigos continuam como sempre. Para assumir ele encerra os
processos antigos desta conta e põe, em $XDG_RUNTIME_DIR, arquivos que fazem o D-Bus chamar o Safe pelos nomes antigos. Sem isso, se o Safe caísse, o
barramento acordaria o cofre antigo, que não conhece as senhas novas. Nenhum arquivo do sistema nem dos cofres antigos é tocado.
"""
import os
import signal
import time

from gi.repository import Gio, GLib

ANTIGOS = ("/usr/bin/gnome-keyring-daemon", "/usr/bin/ksecretd", "/usr/bin/kwalletd6", "/usr/bin/kwalletd5")
NOMES = ("org.freedesktop.secrets", "org.freedesktop.impl.portal.desktop.kwallet", "org.kde.kwalletd6", "org.kde.kwalletd5")
MARCA = "# gurim-safe\n"


def no_gurim():
    # O serviço sobe antes do compositor, que limpa e refaz o XDG_CURRENT_DESKTOP. O DESKTOP_SESSION vem da tela de entrada e vale desde o começo.
    s = os.path.basename(os.environ.get("DESKTOP_SESSION", "")).removesuffix(".desktop")
    return s.startswith("gurim") if s else "Gurim" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")


def _pasta():
    return os.path.join(os.environ["XDG_RUNTIME_DIR"], "dbus-1", "services")


def _recarregar(con):
    try:
        con.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "ReloadConfig", None, None, Gio.DBusCallFlags.NONE, 5000, None)
    except GLib.Error:
        pass


def desviar(con):
    d = _pasta()
    os.makedirs(d, mode=0o700, exist_ok=True)
    for n in NOMES:
        with open(os.path.join(d, n + ".service"), "w") as f:
            f.write(f"{MARCA}[D-BUS Service]\nName={n}\nExec=/bin/false\nSystemdService=gurim-safe.service\n")
    _recarregar(con)


def soltar(con=None):
    """Devolve os nomes a quem o sistema manda. Só apaga o que é nosso."""
    mudou = False
    for n in NOMES:
        c = os.path.join(_pasta(), n + ".service")
        try:
            with open(c) as f:
                nosso = f.read(len(MARCA)) == MARCA
            if nosso:
                os.unlink(c)
                mudou = True
        except OSError:
            pass
    if mudou:
        try:
            _recarregar(con or Gio.bus_get_sync(Gio.BusType.SESSION, None))
        except GLib.Error:
            pass
    return mudou


def vivos():
    r = []
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                if os.stat(f"/proc/{p}").st_uid == os.getuid() and os.readlink(f"/proc/{p}/exe").removesuffix(" (deleted)") in ANTIGOS:
                    r.append(int(p))
            except OSError:
                # Um cofre protegido contra leitura não mostra o executável, mas o nome do processo continua visível.
                try:
                    with open(f"/proc/{p}/comm") as f, open(f"/proc/{p}/status") as g:
                        d = dict(x.split(":", 1) for x in g)
                        if d["Uid"].split()[0] == str(os.getuid()) and d["State"].strip()[0] not in "ZX" and f.read().strip() in [os.path.basename(a)[:15] for a in ANTIGOS]:
                            r.append(int(p))
                except (OSError, KeyError, ValueError):
                    pass
    return r


def encerrar_antigos(espera=5.0):
    """Pede para sair e espera. Eles gravam a cada mudança, então não há nada por salvar. Só força quem não responder."""
    fim, forca = time.monotonic() + espera, False
    pedidos = set()
    while (v := vivos()):
        if time.monotonic() > fim:
            if forca:
                return False
            forca, fim, pedidos = True, time.monotonic() + 2, set()
        for p in v:
            if p not in pedidos:
                pedidos.add(p)
                try:
                    os.kill(p, signal.SIGKILL if forca else signal.SIGTERM)
                except OSError:
                    pass
        time.sleep(.03)
    return True
