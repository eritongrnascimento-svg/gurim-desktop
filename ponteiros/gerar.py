#!/usr/bin/env python3
"""Gera os temas de ponteiro no formato do X (o que todos os programas leem). Uso: gerar.py PASTA_DE_ICONES
Precisa do rsvg-convert (librsvg2-bin) e do Pillow (python3-pil). O resultado é sempre o mesmo para a mesma versão deles."""
import io, os, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from desenhos import DEFS, MODELOS

TAMANHOS, QUADROS, PASSO, ESCALA = (24, 32, 40, 48, 64, 96), 24, 50, 1.2
CORES = {"Bico": ("#ffc21a", "#0A1430", 2.4), "Marinho": ("#14265c", "#fff", 2.4), "Janela Clara": ("#fff", "#000", 1.6), "Janela Escura": ("#000", "#fff", 1.7),
         "Pomar": ("#0b0b0d", "#fff", 2.1), "Brisa": ("#2b3440", "#e9f3fa", 2.1), "Duende": ("#1c1c1f", "#f6f5f4", 1.9), "Vidro": ("#8db6ff", "#fff", 1.9),
         "Pixel": ("#fff", "#111", 3.2), "Folha": ("#35b56e", "#06341f", 2.3)}


def linha(d, c, b, e, larg=4.6):
    """Um traço com contorno."""
    return "".join(f'<path d="{d}" fill="none" stroke="{q}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>' for q, w in ((b, larg + 2 * e), (c, larg)))


def cheia(d, c, b, e):
    return f'<path d="{d}" fill="{b}" stroke="{b}" stroke-width="{2*e}" stroke-linejoin="round"/><path d="{d}" fill="{c}"/>'


def gira(s, g):
    return f'<g transform="rotate({g} 32 32)">{s}</g>'


def selo(s):
    """Um desenho pequeno no pé direito da seta."""
    return f'<g transform="translate(30 32) scale(.52)">{s}</g>'


def formas(nome, seta, mao, texto):
    c, b, e = CORES[nome]
    dupla = cheia("M32 6 L43 19 H35.500 V45 H43 L32 58 L21 45 H28.500 V19 H21Z", c, b, e)
    meia = cheia("M32 8 L44 22 H35.500 V54 H28.500 V22 H20Z", c, b, e)
    ponta = "M32 4 L41 14 H35 V29 H50 V23 L60 32 L50 41 V35 H35 V50 H41 L32 60 L23 50 H29 V35 H14 V41 L4 32 L14 23 V29 H29 V14 H23Z"
    canto = linha("M12 50 V12 H50", c, b, e, 5) + linha("M18 18 L40 40", c, b, e, 5)
    lado = linha("M14 10 H50", c, b, e, 5) + cheia("M32 16 L42 29 H35.200 V52 H28.800 V29 H22Z", c, b, e)
    lupa = f'<circle cx="26" cy="26" r="17" fill="#fff" fill-opacity=".35"/>' + linha("M39 39 L54 54", c, b, e, 7) + linha("M43 26 A17 17 0 1 1 42.990 25.900Z", c, b, e, 5)
    nao = f'<circle cx="32" cy="32" r="21" fill="#fff" fill-opacity=".25"/>' + linha("M53 32 A21 21 0 1 1 52.990 31.900Z M17.500 17.500 L46.500 46.500", "#e0433b", "#fff" if b != "#fff" else "#fff", 1.8, 7)
    mais, liga = linha("M32 14 V50 M14 32 H50", "#1d9a55", "#fff", 5, 9), linha("M16 48 L46 18 M24 16 H48 V40", "#2f6fe0", "#fff", 5, 9)
    duvida = linha("M20 22 C20 8 45 8 45 23 C45 33 32 32 32 42 M32 54 V54.500", "#2f6fe0", "#fff", 5, 9)
    lista = linha("M14 18 H50 M14 32 H50 M14 46 H50", c, b, e + 2, 7)
    aberta = "".join(f'<rect x="{x}" y="{y}" width="8.400" height="{h}" rx="4.200" fill="{q}" stroke="{q}" stroke-width="{w}"/>' for q, w in ((b, 2 * e), (c, .4)) for x, y, h in ((17, 15, 30), (26.200, 9, 34), (35.400, 11, 32), (44.400, 18, 26)))
    palma = lambda y: cheia(f"M17 {y} H52.800 V44 Q52.800 58 39 58 H32 Q24 58 19 51 L8.500 38 Q9 32.500 14.500 35 L17 38Z", c, b, e)
    risco = lambda y: "".join(f'<path d="M{x} {y} V{y+8}" stroke="{b}" stroke-width="1.700" stroke-linecap="round" opacity=".5"/>' for x in (25.800, 35, 44))
    solta = palma(34) + aberta + f'<path d="M17.300 33 H52.500 V46 H17.300Z" fill="{c}"/>' + risco(31)
    punho = cheia("M17 27 Q17 21 21.300 21 Q25.500 21 26 23 Q27 18.500 30.800 18.500 Q34.500 18.500 35.200 21 Q36.500 19 40 19.500 Q43.500 20 44 23 Q46 21.500 49 22.500 Q52.800 24 52.800 29 V44 Q52.800 58 39 58 H32 Q24 58 19 51 L13 43 Q11 37 17 36Z", c, b, e) + risco(24)
    lapis = cheia("M8 56 L12 42 L44 10 L54 20 L22 52Z", c, b, e) + f'<path d="M12 42 L22 52" stroke="{b}" stroke-width="2"/>'
    pt, m, cen = (8, 6), (27.5, 7), (32, 32)
    r = {"left_ptr": (seta, pt), "right_ptr": (f'<g transform="translate(64 0) scale(-1 1)">{seta}</g>', (56, 6)), "hand2": (mao, m), "xterm": (texto, cen),
         "vertical-text": (gira(texto, 90), cen), "crosshair": (linha("M32 8 V56 M8 32 H56", c, b, e, 3), cen), "move": (cheia(ponta, c, b, e), cen),
         "hand1": (solta, (34, 30)), "grabbing": (punho, (34, 30)), "circle": (nao, cen), "zoom-in": (lupa + linha("M26 18.500 V33.500 M18.500 26 H33.500", c, b, 0, 3.600), (26, 26)),
         "zoom-out": (lupa + linha("M18.500 26 H33.500", c, b, 0, 3.600), (26, 26)), "pencil": (lapis, (8, 56)), "X_cursor": (linha("M14 14 L50 50 M50 14 L14 50", c, b, e, 7), cen),
         "plus": (linha("M32 12 V52 M12 32 H52", c, b, e, 8), cen), "dotbox": (linha("M12 12 H52 V52 H12Z", c, b, e, 4) + cheia("M28 28 H36 V36 H28Z", c, b, e), cen),
         "question_arrow": (seta + selo(duvida), pt), "copy": (seta + selo(mais), pt), "link": (seta + selo(liga), pt), "context-menu": (seta + selo(lista), pt),
         "dnd_no_drop": (solta + selo(nao), (34, 30)),
         "sb_v_double_arrow": (dupla, cen), "sb_h_double_arrow": (gira(dupla, 90), cen), "fd_double_arrow": (gira(dupla, 45), cen), "bd_double_arrow": (gira(dupla, -45), cen)}
    for g, d, l in ((0, "sb_up_arrow", "top_side"), (90, "sb_right_arrow", "right_side"), (180, "sb_down_arrow", "bottom_side"), (270, "sb_left_arrow", "left_side")):
        r[d], r[l] = (gira(meia, g), cen), (gira(lado, g), cen)
    for g, n in ((0, "top_left_corner"), (90, "top_right_corner"), (180, "bottom_right_corner"), (270, "bottom_left_corner")):
        r[n] = (gira(canto, g), cen)
    return r


# Os outros nomes que os programas pedem, inclusive os números que o Qt e o GTK antigos usam.
IGUAIS = dict(p.split(">") for p in """default>left_ptr arrow>left_ptr top_left_arrow>left_ptr pointer>hand2 pointing_hand>hand2 text>xterm ibeam>xterm help>question_arrow
whats_this>question_arrow left_ptr_help>question_arrow progress>left_ptr_watch watch>wait alias>link dnd-link>link dnd-copy>copy dnd-ask>copy cell>plus cross>crosshair tcross>crosshair
cross_reverse>crosshair diamond_cross>crosshair color-picker>crosshair all-scroll>move fleur>move size_all>move pointer-move>move grab>hand1 openhand>hand1 closedhand>grabbing
dnd-move>grabbing dnd-none>grabbing no-drop>dnd_no_drop not-allowed>circle crossed_circle>circle forbidden>circle draft>pencil draft_large>right_ptr draft_small>right_ptr
icon>dotbox target>dotbox dot_box_mask>dotbox draped_box>dotbox pirate>X_cursor x-cursor>X_cursor ns-resize>sb_v_double_arrow row-resize>sb_v_double_arrow size_ver>sb_v_double_arrow
size-ver>sb_v_double_arrow split_v>sb_v_double_arrow v_double_arrow>sb_v_double_arrow double_arrow>sb_v_double_arrow ew-resize>sb_h_double_arrow col-resize>sb_h_double_arrow
size_hor>sb_h_double_arrow size-hor>sb_h_double_arrow split_h>sb_h_double_arrow h_double_arrow>sb_h_double_arrow nesw-resize>fd_double_arrow size_bdiag>fd_double_arrow
nwse-resize>bd_double_arrow size_fdiag>bd_double_arrow n-resize>top_side s-resize>bottom_side e-resize>right_side w-resize>left_side ne-resize>top_right_corner nw-resize>top_left_corner
se-resize>bottom_right_corner sw-resize>bottom_left_corner up-arrow>sb_up_arrow down-arrow>sb_down_arrow left-arrow>sb_left_arrow right-arrow>sb_right_arrow
top_tee>top_side bottom_tee>bottom_side left_tee>left_side right_tee>right_side ul_angle>top_left_corner ur_angle>top_right_corner ll_angle>bottom_left_corner lr_angle>bottom_right_corner
00000000000000020006000e7e9ffc3f>left_ptr_watch 08e8e1c95fe2fc01f976f1e063a24ccd>left_ptr_watch 3ecb610c1bf2410f44200f48c40d3599>left_ptr_watch
00008160000006810000408080010102>sb_v_double_arrow 2870a09082c103050810ffdffffe0204>sb_v_double_arrow 028006030e0e7ebffc7f7070c0600140>sb_h_double_arrow 14fef782d02440884392942c1120523>sb_h_double_arrow
14fef782d02440884392942c11205230>sb_h_double_arrow c7088f0f3e6c8088236ef8e1e3e70000>bd_double_arrow fcf1c3c7cd4491d801f1e1c78f100000>fd_double_arrow
03b6e0fcb3499374a867c041f52298f0>circle 1081e37283d90000800003c07f3ef6bf>copy 6407b0e94181790501fd1e167b474872>copy b66166c04f8c3109214a4fbd64a50fc8>copy
3085a0e285430894940527032f8b26df>link 640fb0e74195791501fd1ed57b41487f>link a2a266d0498c3104214a47bd64ab0fc8>link 4498f0e0c1937ffe01fd06f973665830>move 9081237383d90e509aa00f00170e968f>move
5c6cd98b3f3ebcb1f9c7f1c204630408>question_arrow d9ce0ab605698f320427677b458ad60b>question_arrow 9d800788f1b08800ae810202380a0822>hand2 e29285e634086352946a0e7090d73106>hand2
fcf21c00b30f7e3f83fe0dfd12e71cff>grabbing""".split())


def folhinha(pecas, lado):
    """Todas as peças de um tamanho numa imagem só: uma chamada em vez de centenas."""
    col = 12
    lin = (len(pecas) + col - 1) // col
    k = lado / 80
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{lado*col}" height="{lado*lin}" viewBox="0 0 {lado*col} {lado*lin}">{DEFS}']
    # Margem de 8 em volta das 64: sobra lugar para o contorno e a sombra.
    svg += [f'<svg x="{n%col*lado}" y="{n//col*lado}" width="{lado}" height="{lado}"><g transform="scale({k}) translate(8 8)">{s}</g></svg>' for n, s in enumerate(pecas)]
    png = subprocess.run(["rsvg-convert"], input="".join(svg + ["</svg>"]).encode(), stdout=subprocess.PIPE, check=True).stdout
    folha = Image.open(io.BytesIO(png)).convert("RGBA")
    return [folha.crop((n % col * lado, n // col * lado, (n % col + 1) * lado, (n // col + 1) * lado)) for n in range(len(pecas))]


def quadradinhos(im, lado):
    """O modelo Pixel: tudo em pontos grandes, só com cores cheias."""
    p = im.resize((26, 26), Image.BOX)
    d, s = p.tobytes(), bytearray()
    for i in range(0, len(d), 4):
        r, g, b, v = d[i:i + 4]
        cinza = max(r, g, b) - min(r, g, b) < 70
        s += bytes((0, 0, 0, 0) if v <= 110 else (17, 17, 17, 255) if cinza and max(r, g, b) < 128 else (255, 255, 255, 255) if cinza else (r // 24 * 24, g // 24 * 24, b // 24 * 24, 255))
    p = Image.frombytes("RGBA", p.size, bytes(s))
    return p.resize((lado, lado), Image.NEAREST)


def xcursor(imagens):
    """imagens: (tamanho, figura, x, y, espera)."""
    cab, corpo, pos = [], [], 16 + 12 * len(imagens)
    for tam, im, x, y, espera in imagens:
        caixa = im.getchannel("A").getbbox() or (0, 0, 1, 1)
        caixa = (min(caixa[0], x), min(caixa[1], y), max(caixa[2], x + 1), max(caixa[3], y + 1))
        im = im.crop(caixa)
        l, a = im.size
        pontos = im.convert("RGBa").tobytes("raw", "BGRa")
        parte = struct.pack("<9I", 36, 0xfffd0002, tam, 1, l, a, x - caixa[0], y - caixa[1], espera) + pontos
        cab.append(struct.pack("<3I", 0xfffd0002, tam, pos))
        corpo.append(parte)
        pos += len(parte)
    return struct.pack("<4s3I", b"Xcur", 16, 0x10000, len(imagens)) + b"".join(cab + corpo)


def tema(modelo, destino):
    nome, _desc, seta, mao, texto, espera = modelo
    fixas = formas(nome, seta(), mao(), texto())
    nomes = list(fixas)
    gira_ = [espera(k / QUADROS) for k in range(QUADROS)]
    # A seta menor com o carregamento ao lado, para "abrindo em segundo plano".
    juntas = [f'<g transform="translate(2 1.500) scale(.75)">{seta()}</g><g transform="translate(28 28) scale(.6)">{g}</g>' for g in gira_]
    pecas = [fixas[n][0] for n in nomes] + gira_ + juntas
    saida = {n: [] for n in [*nomes, "wait", "left_ptr_watch"]}
    for tam in TAMANHOS:
        lado = round(tam * ESCALA * 80 / 64)
        fig = folhinha(pecas, lado)
        # Seta, mão, texto e carregamento do Pixel já são desenhados em pontos.
        if nome == "Pixel":
            prontas = {nomes.index(n) for n in ("left_ptr", "right_ptr", "hand2", "xterm", "vertical-text")}
            fig = [quadradinhos(f, lado) if k < len(nomes) and k not in prontas else f for k, f in enumerate(fig)]
        p = lambda v: min(lado - 1, max(0, round((v + 8) * lado / 80)))
        for k, n in enumerate(nomes):
            saida[n].append((tam, fig[k], p(fixas[n][1][0]), p(fixas[n][1][1]), 0))
        for k in range(QUADROS):
            saida["wait"].append((tam, fig[len(nomes) + k], p(32), p(32), PASSO))
            saida["left_ptr_watch"].append((tam, fig[len(nomes) + QUADROS + k], p(8), p(6), PASSO))
    pasta = os.path.join(destino, "Gurim-" + nome.replace(" ", "-"))
    os.makedirs(os.path.join(pasta, "cursors"))
    for n, ims in saida.items():
        with open(os.path.join(pasta, "cursors", n), "wb") as f:
            f.write(xcursor(ims))
    for n, alvo in sorted(IGUAIS.items()):
        assert alvo in saida and n not in saida, (n, alvo)
        os.symlink(alvo, os.path.join(pasta, "cursors", n))
    # Hidden: a lista de ponteiros do Plasma não mostra. O que faltar vem do ponteiro de sempre.
    with open(os.path.join(pasta, "index.theme"), "w", encoding="utf-8") as f:
        f.write(f"[Icon Theme]\nName={nome}\nComment={modelo[1]}\nInherits=Gurim\nHidden=true\n")


if __name__ == "__main__":
    with ThreadPoolExecutor(os.cpu_count()) as t:
        list(t.map(lambda m: tema(m, sys.argv[1]), MODELOS))
