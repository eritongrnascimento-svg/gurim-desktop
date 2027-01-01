"""A cor de destaque na sessão Gurim: a do papel de parede ou a escolhida. No Plasma quem faz isso é uma peça dele, que aqui não roda.

Grava no kdeglobals os mesmos campos que o Plasma grava, porque é lá que os ícones, os apps do KDE e os do Gurim leem a cor."""
import colorsys
import subprocess
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402

GRUPOS = ("Button", "Complementary", "Header", "Selection", "Tooltip", "View", "Window")


def ler(grupo, chave):
    try:
        return subprocess.run(["kreadconfig6", "--file", "kdeglobals", "--group", grupo, "--key", chave],
                              capture_output=True, text=True, timeout=5, check=False).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def gravar(grupo, chave, valor, avisar=False):
    subprocess.run(["kwriteconfig6", *(["--notify"] if avisar else []), "--file", "kdeglobals", "--group", grupo, "--key", chave, valor],
                   check=False, timeout=8)


def trio(texto):
    try:
        n = tuple(int(x) for x in texto.split(",")[:3])
        return n if len(n) == 3 and all(0 <= x <= 255 for x in n) else None
    except ValueError:
        return None


def do_papel():
    """A pessoa quer a cor tirada do papel de parede?"""
    return ler("General", "accentColorFromWallpaper").lower() == "true"


def da_imagem(caminho):
    """A cor mais marcante da imagem: as cores vivas pesam mais que o fundo cinza. Nada de cor numa foto em preto e branco."""
    p = GdkPixbuf.Pixbuf.new_from_file_at_scale(caminho, 96, 96, True)
    dados, passo, canais = p.get_pixels(), p.get_rowstride(), p.get_n_channels()
    faixas = {}
    for y in range(p.get_height()):
        for x in range(p.get_width()):
            r, g, b = dados[y * passo + x * canais:y * passo + x * canais + 3]
            maior, menor = max(r, g, b), min(r, g, b)
            if maior - menor < 24:  # cinza, preto ou branco
                continue
            h, luz, _s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            peso = ((maior - menor) / 255) * (1 - abs(luz - 0.5))
            f = faixas.setdefault(int(h * 24) % 24, [0.0, 0.0, 0.0, 0.0])
            for i, v in enumerate((peso, r * peso, g * peso, b * peso)):
                f[i] += v
    if not faixas:
        return None
    def soma(k):  # uma cor que cai entre duas faixas conta inteira
        return [sum(v) for v in zip(*(faixas.get((k + d) % 24, (0, 0, 0, 0)) for d in (-1, 0, 1)))]
    peso, r, g, b = soma(max(faixas, key=lambda k: soma(k)[0]))
    h, luz, sat = colorsys.rgb_to_hls(r / peso / 255, g / peso / 255, b / peso / 255)
    return tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, min(max(luz, 0.36), 0.62), max(sat, 0.35)))


def aplicar(cor):
    """Grava a cor e avisa uma vez só, no fim. Devolve False se já era ela."""
    viva = ",".join(map(str, cor))
    fundo = trio(ler("Colors:Window", "BackgroundNormal"))
    escuro = not fundo or sum(k * c for k, c in zip((299, 587, 114), fundo)) / 1000 <= 128
    base = fundo or (36, 36, 36)
    escolhido = ",".join(str(int(c * 0.7 + f * 0.3)) for c, f in zip(cor, base)) if escuro else viva
    if (ler("General", "AccentColor"), ler("Colors:View", "DecorationFocus"), ler("Colors:Selection", "BackgroundNormal")) == (viva, viva, escolhido):
        return False
    for g in GRUPOS:
        for chave in ("DecorationFocus", "DecorationHover", "ForegroundActive"):
            gravar("Colors:" + g, chave, viva)
    for g, chave in (("Button", "BackgroundAlternate"), ("Selection", "BackgroundAlternate"), ("Selection", "BackgroundNormal")):
        gravar("Colors:" + g, chave, escolhido)
    gravar("General", "AccentColor", viva, avisar=True)
    return True
