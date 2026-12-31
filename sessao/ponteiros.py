"""Os ponteiros do mouse: a lista, qual está escolhido e o que os outros programas precisam saber.

A escolha fica no painel.json, só desta sessão. O Plasma continua com o ponteiro dele (kcminputrc), que aqui só é lido."""
import configparser
import os
import re
import struct
import subprocess
import sys

CHAVE = "input.cursor.theme"
PADRAO = "Gurim"
MODELOS = (("Gurim", "Gurim, o de sempre"), ("Gurim-Bico", "Bico"), ("Gurim-Marinho", "Marinho"), ("Gurim-Janela-Clara", "Janela Clara"),
           ("Gurim-Janela-Escura", "Janela Escura"), ("Gurim-Pomar", "Pomar"), ("Gurim-Brisa", "Brisa"), ("Gurim-Duende", "Duende"),
           ("Gurim-Vidro", "Vidro"), ("Gurim-Pixel", "Pixel"), ("Gurim-Folha", "Folha"))
PASTAS = (os.path.expanduser("~/.local/share/icons"), os.path.expanduser("~/.icons"), "/usr/share/icons")


def pasta(tema):
    if not isinstance(tema, str) or not re.fullmatch(r"[\w][\w .+-]{0,80}", tema):
        return ""
    return next((p for p in (os.path.join(b, tema, "cursors") for b in PASTAS) if os.path.isdir(p)), "")


def _plasma(campo, padrao):
    c = configparser.RawConfigParser(strict=False, delimiters=("=",))
    c.optionxform = str
    try:
        c.read(os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "kcminputrc"), encoding="utf-8")
        return c.get("Mouse", campo, fallback=padrao)
    except (configparser.Error, UnicodeDecodeError):
        return padrao


def do_plasma():
    t = _plasma("cursorTheme", PADRAO)
    return t if pasta(t) else PADRAO


def tamanho_do_plasma():
    t = _plasma("cursorSize", "24")
    return int(t) if t.isdigit() and 12 <= int(t) <= 128 else 24


def escolhido(compositor):
    """O da pessoa; se o tema sumiu do disco, o de sempre."""
    t = compositor.get(CHAVE) if isinstance(compositor, dict) else None
    return t if pasta(t) else do_plasma()


def avisar(tema, tamanho):
    """O compositor troca o dele sozinho. Os apps GTK leem do GSettings, e os outros, da variável ao abrir."""
    from gi.repository import Gio, GLib
    fonte = Gio.SettingsSchemaSource.get_default()
    if fonte and fonte.lookup("org.gnome.desktop.interface", True):
        g = Gio.Settings.new("org.gnome.desktop.interface")
        try:
            if g.get_string("cursor-theme") != tema:
                g.set_string("cursor-theme", tema)
            if g.get_int("cursor-size") != tamanho:
                g.set_int("cursor-size", tamanho)
            Gio.Settings.sync()
        except GLib.Error as e:
            print("ponteiro GTK:", e.message, file=sys.stderr)


def ambiente(tema, tamanho):
    subprocess.Popen(["systemctl", "--user", "set-environment", f"XCURSOR_THEME={tema}", f"XCURSOR_SIZE={tamanho}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def figuras(tema, nome, tamanho):
    """As imagens de um ponteiro, para mostrar no painel: [(GdkPixbuf, milissegundos)]. Arquivo estranho: lista vazia."""
    from gi.repository import GdkPixbuf, GLib
    try:
        with open(os.path.join(pasta(tema), nome), "rb") as f:
            d = f.read(32 << 20)
        if d[:4] != b"Xcur":
            return []
        cab, _versao, n = struct.unpack_from("<3I", d, 4)
        partes = [struct.unpack_from("<3I", d, cab + 12 * k) for k in range(min(n, 2000))]
        partes = [(t, p) for tipo, t, p in partes if tipo == 0xfffd0002]
        certo = min((t for t, _ in partes), key=lambda t: abs(t - tamanho))
        r = []
        for t, p in partes:
            if t != certo:
                continue
            l, a, _x, _y, espera = struct.unpack_from("<5I", d, p + 16)
            if not (0 < l <= 512 and 0 < a <= 512) or len(d) < p + 36 + l * a * 4:
                return []
            b, s = d[p + 36:p + 36 + l * a * 4], bytearray(l * a * 4)
            for i in range(0, len(b), 4):
                v = b[i + 3]
                if v:
                    s[i:i + 4] = bytes((min(255, b[i + 2] * 255 // v), min(255, b[i + 1] * 255 // v), min(255, b[i] * 255 // v), v))
            r.append((GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(s)), GdkPixbuf.Colorspace.RGB, True, 8, l, a, l * 4), espera or 50))
        return r
    except (OSError, ValueError, struct.error):
        return []


if __name__ == "__main__" and sys.argv[1:] == ["--voltar"]:
    # Ao sair da sessão: o Plasma encontra o ponteiro dele como estava.
    avisar(do_plasma(), tamanho_do_plasma())
