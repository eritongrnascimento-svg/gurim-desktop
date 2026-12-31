"""Quem está pedindo: o programa por trás de uma conexão. Não é prova contra um programa mal-intencionado da mesma conta, que pode se passar por outro."""
import configparser
import os
import re
import shutil

_INTERPRETES = re.compile(r"^(python[\d.]*|perl[\d.]*|ruby[\d.]*|node|bash|dash|sh|gjs(-console)?|java|electron[\d.]*)$")


def _ler(caminho, n=65536):
    try:
        with open(caminho, "rb") as f:
            return f.read(n)
    except OSError:
        return b""


def identificar(pid):
    """Um nome estável entre atualizações: "flatpak:org.x", o caminho do executável, ou "interpretador:roteiro"."""
    if not pid:
        return "desconhecido"
    info = _ler(f"/proc/{pid}/root/.flatpak-info").decode("utf-8", "replace")
    if info:
        c = configparser.RawConfigParser(strict=False)
        try:
            c.read_string(info)
            return "flatpak:" + c.get("Application", "name")
        except configparser.Error:
            return "flatpak:?"
    try:
        exe = os.readlink(f"/proc/{pid}/exe").removesuffix(" (deleted)")
    except OSError:
        return "desconhecido"
    if re.match(r"^/tmp/\.mount_", exe):  # AppImage: a pasta muda a cada abertura
        for v in _ler(f"/proc/{pid}/environ").split(b"\0"):
            if v.startswith(b"APPIMAGE="):
                return "appimage:" + os.fsdecode(v[9:])
        return "appimage:" + exe.split("/", 3)[-1]
    if _INTERPRETES.match(os.path.basename(exe)):
        args = _ler(f"/proc/{pid}/cmdline").split(b"\0")[1:]
        for a in args:
            if a in (b"-c", b"-m", b"-e", b"") or not a:
                break
            if not a.startswith(b"-"):
                c = os.fsdecode(a)
                if not c.startswith("/"):
                    try:
                        c = os.path.join(os.readlink(f"/proc/{pid}/cwd"), c)
                    except OSError:
                        pass
                return f"{os.path.basename(exe)}:{os.path.normpath(c)}"
    return exe


def nome(id_):
    """O nome que a pessoa conhece, tirado do menu de aplicativos."""
    i = programa(id_)
    if i:
        return i.get_display_name() + (" (Flatpak)" if id_.startswith("flatpak:") else "")
    if id_.startswith("flatpak:"):
        return id_.split(":", 1)[1] + " (Flatpak)"
    return os.path.basename(id_.split(":", 1)[-1]) or id_


def programa(id_):
    """O atalho do menu que abre este programa, ou None."""
    from gi.repository import Gio
    if id_.startswith("flatpak:"):
        try:
            return Gio.DesktopAppInfo.new(id_.split(":", 1)[1] + ".desktop")
        except TypeError:
            return None
    c = os.path.realpath(id_.split(":", 1)[-1])
    perto = None
    for i in Gio.AppInfo.get_all():
        x = shutil.which(i.get_executable() or "")
        if not x or os.path.basename(x) in ("flatpak", "sh", "bash", "env", "python3", "xdg-open"):
            continue
        x = os.path.realpath(x)
        if x == c:
            return i
        d = os.path.dirname(x)
        if perto is None and d == os.path.dirname(c) and d not in ("/usr/bin", "/usr/local/bin", "/usr/libexec", "/bin", "/usr/games", os.path.expanduser("~/.local/bin")):
            perto = i  # o Chrome abre por um roteiro na mesma pasta do programa de verdade
    return perto


def do_sistema(id_):
    """O programa veio do sistema: só o administrador troca o arquivo dele e todas as pastas acima."""
    c = id_.split(":", 1)[1] if ":" in id_ else id_
    if not c.startswith("/"):
        return False
    c = os.path.realpath(c)
    try:
        while True:
            s = os.stat(c)
            if s.st_uid != 0 or (s.st_mode & 0o022 and not s.st_mode & 0o1000):
                return False
            if c == "/":
                return True
            c = os.path.dirname(c)
    except OSError:
        return False
