#!/usr/bin/python3 -sB
"""Desenha as imagens do carregamento, do login e da entrada, e o som. Pede librsvg2-bin, python3-pil e ffmpeg. O resultado fica no repositório."""
import io, math, os, subprocess, sys
AQUI = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(AQUI, "../ponteiros"))
from desenhos import voo  # noqa: E402
from PIL import Image  # noqa: E402
CAR, TEMA, SES = (os.path.join(AQUI, p) for p in ("carregamento", "tema/animacao", "../sessao/entrada"))
N, LADO = 16, 320


def png(svg, l, a=None):
    r = subprocess.run(["rsvg-convert", "-w", str(l), "-h", str(a or l)], input=svg.encode(), capture_output=True, check=True)
    return Image.open(io.BytesIO(r.stdout)).convert("RGBA")


def grava(img, *caminhos, cores=255):
    img = img.quantize(cores, method=Image.Quantize.FASTOCTREE) if cores else img
    for c in caminhos:
        img.save(c, optimize=True)


S = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="{}">{}</svg>'
# Um bater de asas inteiro: a ave volta ao começo sem salto.
aves = [png(S.format("-4 -6 72 72", voo(k / N / 3)), LADO) for k in range(N)]
tira = Image.new("RGBA", (LADO * N, LADO))
for k, a in enumerate(aves):
    tira.paste(a, (k * LADO, 0))
    grava(a, f"{CAR}/ave-{k}.png")
grava(tira, f"{TEMA}/ave.png", f"{SES}/ave.png")
halo = png(S.format("0 0 100 100", '<radialGradient id="l"><stop offset="0" stop-color="#8b7bf4" stop-opacity=".55"/><stop offset="1" stop-color="#8b7bf4" stop-opacity="0"/></radialGradient>'
                    '<circle cx="50" cy="50" r="50" fill="url(#l)"/>'), 480)
grava(halo, f"{CAR}/halo.png", f"{TEMA}/halo.png", f"{SES}/halo.png", cores=0)
grava(png(S.format("0 0 8 8", '<circle cx="4" cy="4" r="3" fill="#fff"/>'), 8), f"{CAR}/estrela.png", cores=0)
grava(png(S.format("0 0 300 60", '<text x="150" y="42" text-anchor="middle" font-family="Inter" font-size="40" font-weight="700" letter-spacing=".5" fill="#fff">Gurim OS</text>'), 600, 120), f"{CAR}/nome.png", cores=0)
for n, c in (("trilho", "#1c2a4f"), ("barra", "#f6b800")):
    grava(png(S.format("0 0 8 8", f'<rect width="8" height="8" fill="{c}"/>'), 8), f"{CAR}/{n}.png")
grava(png(S.format("0 0 24 24", '<circle cx="12" cy="12" r="8" fill="#ededed"/>'), 24), f"{CAR}/ponto.png", cores=0)
grava(png(S.format("0 0 375 46", '<rect x=".5" y=".5" width="374" height="45" rx="4" fill="#fff" fill-opacity=".10" stroke="#8E9BEB"/>'), 750, 92), f"{CAR}/campo.png", cores=0)
c = 2 * math.pi * 59
for n, a in (("anel", .25), ("anel-cheio", 1)):
    with open(f"{TEMA}/{n}.svg", "w") as f:
        f.write(S.format("0 0 124 124", f'<circle cx="62" cy="62" r="59" fill="none" stroke="#F6B800" stroke-width="4" stroke-linecap="round" stroke-dasharray="{c*a:.1f} {c:.1f}"/>'))
# Três notas de sino, feitas só com contas. Nenhuma gravação de outra pessoa.
F, D = 48000, 2.4
som = [[0.0, 0.0] for _ in range(int(F * D))]
for k, f in enumerate((587.33, 880.0, 1174.66)):
    ini, pan = int((.05 + k * .11) * F), .42 + .08 * k
    for i in range(int(1.9 * F)):
        s, u = i / F, i / F / 1.9
        v = min(1, s / .02) * math.exp(-3.4 * u) * (1 - u) * (math.sin(2 * math.pi * f * s) + .32 * math.sin(4 * math.pi * f * s) * math.exp(-5 * u) + .12 * math.sin(6 * math.pi * f * s) * math.exp(-9 * u))
        som[ini + i][0] += v * (1 - pan) ** .5
        som[ini + i][1] += v * pan ** .5
m = max(abs(x) for p in som for x in p)
bruto = b"".join(int(max(-1, min(1, x / m * .30)) * 32767).to_bytes(2, "little", signed=True) for p in som for x in p)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(F), "-ac", "2", "-i", "-", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact", "-c:a", "flac", f"{SES}/entrada.flac"], input=bruto, check=True)
