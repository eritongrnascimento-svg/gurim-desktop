"""Os dez ponteiros do Gurim, desenhados por nós em vetor. Cada desenho cabe em 64x64."""
import math
AZ, OURO, MAR = "#3a63c9", "#ffc21a", "#0A1430"

def forma(d, cor, borda, larg, extra=""):
    return (f'<path d="{d}" fill="{borda}" stroke="{borda}" stroke-width="{larg*2}" stroke-linejoin="round" stroke-linecap="round" {extra}/>'
            f'<path d="{d}" fill="{cor}" stroke="{cor}" stroke-width=".6" stroke-linejoin="round" {extra}/>')

SETA = {
 "cauda": "M9 7 L9 47 L18.5 38.5 L25 53 L32 50 L25.8 36 L38.5 35.5 Z",
 "gorda": "M10 8 L10 49 L20 40 L25.5 52.5 Q29 54 32.5 49.5 L27.5 37.5 L40 36.5 Z",
 "limpa": "M11 9 L11 47 Q11 50 13.4 48 L23 39.5 Q24 38.6 25.6 38.5 L38 38 Q41.5 37.8 39 35.4 L14 9.2 Q11 6.4 11 9 Z",
 "flecha": "M10 8 L25 51 L31 31 L51 24 Z",
}
def mao(cor, borda, larg):
    dedos = [(23,7,9,34,4.5,0),(32,20,8.6,20,4.3,0),(40.6,22,8.2,18,4.1,0),(48.6,25,7.4,16,3.7,0),(23,30,33,26,11,0)]
    r = lambda c, e: "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{q}" fill="{c}" stroke="{c}" stroke-width="{e}"/>' for x,y,w,h,q,_ in dedos) \
        + f'<path d="M25 46 L15 34" stroke="{c}" stroke-width="{8+e}" stroke-linecap="round"/>'
    return r(borda, larg*2) + r(cor, .4) + "".join(f'<path d="M{x} 31 V38" stroke="{borda}" stroke-width="1.6" stroke-linecap="round" opacity=".55"/>' for x in (32.2,40.8,48.8))
def texto(cor, borda, larg):
    d = "M24 9 Q31 9 32 13 Q33 9 40 9 M32 12 V52 M24 55 Q31 55 32 51 Q33 55 40 55"
    return "".join(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{e}" stroke-linecap="round" stroke-linejoin="round"/>' for c, e in ((borda, 3.4+larg*2), (cor, 3.4)))
def anel(t, trilho, cor, larg=7, arco=.28, r=20):
    c = 2*math.pi*r
    return (f'<circle cx="32" cy="32" r="{r}" fill="none" stroke="{trilho}" stroke-width="{larg}"/>'
            f'<circle cx="32" cy="32" r="{r}" fill="none" stroke="{cor}" stroke-width="{larg}" stroke-linecap="round" stroke-dasharray="{c*arco} {c}" transform="rotate({t*360-90} 32 32)"/>')

# ---- 1 Bico ----
def bico():
    return ('<g transform="translate(8 6) rotate(45)">'
      f'<g stroke="{MAR}" stroke-width="5" stroke-linejoin="round" fill="{MAR}"><path d="M0 0 Q22 -13 40 -13 L42 12 Q18 10 0 0Z"/><circle cx="51" cy="-1" r="17"/></g>'
      f'<circle cx="51" cy="-1" r="17" fill="{AZ}"/><path d="M36 -10 Q43 -22 57 -17 Q54 -6 40 -5Z" fill="{OURO}"/>'
      f'<path d="M42 13 Q53 11 62 11 Q54 20 44 14Z" fill="{OURO}"/>'
      '<path d="M0 0 Q20 -12 39 -11 Q42 -5 41 1 Q18 2 0 0Z" fill="#f3f6fc"/><path d="M0 0 Q18 2 41 1 Q41 7 38 10 Q16 9 0 0Z" fill="#aab7cc"/>'
      '<path d="M2 .4 Q20 3 41 1" fill="none" stroke="#54627e" stroke-width="1.3"/><ellipse cx="33" cy="-5" rx="2.4" ry="1.1" fill="#54627e"/>'
      '<circle cx="50" cy="-1" r="4.3" fill="#05070f"/><circle cx="48.8" cy="-2.6" r="1.5" fill="#fff"/></g>')
def asa(b, cor1, cor2, px, py, esc=1):
    """b de -1 (embaixo) a 1 (em cima)"""
    ang = -b*58
    pena = "M0 0 C-30 -26 -92 -46 -168 -30 C-150 -14 -146 -8 -128 4 C-118 6 -112 14 -98 18 C-86 22 -78 28 -62 30 C-40 34 -12 26 0 0Z"
    larg = .62 + .38*abs(b)
    return f'<g transform="translate({px} {py}) rotate({-ang if False else 34+b*62}) scale({esc} {esc*larg})"><path d="{pena}" fill="{cor1}"/><path d="M-10 0 C-40 -14 -84 -26 -140 -24" fill="none" stroke="{cor2}" stroke-width="7" stroke-linecap="round"/></g>'
def voo(t):
    b = math.sin(t*2*math.pi*3); sobe = -b*16
    corpo = (f'<path d="M178 262 L20 300 Q6 308 20 318 L196 292Z" fill="#1d3c86"/><path d="M200 284 L60 344 Q52 352 66 354 L230 310Z" fill="#2a4fae"/>'
      f'<path d="M360 150C420 150 440 210 420 256C398 312 334 340 266 336C214 332 176 314 150 292C210 288 266 258 302 220C326 194 342 168 360 150Z" fill="{OURO}"/>'
      '<path d="M330 70C276 86 228 136 196 188C174 224 152 250 122 276C176 284 236 268 284 236C326 208 350 168 356 128Z" fill="#3f70da"/>'
      f'<path d="M326 128Q360 186 404 172Q432 160 430 128Z" fill="{AZ}"/><circle cx="372" cy="112" r="60" fill="{AZ}"/>'
      f'<path d="M396 60Q430 52 446 84Q432 94 410 86Q394 78 396 60Z" fill="{OURO}"/><circle cx="410" cy="104" r="11" fill="#05070f"/><circle cx="414" cy="100" r="4" fill="#fff"/>'
      '<path d="M440 88Q474 92 498 106Q470 112 442 112Z" fill="#f3f6fc"/><path d="M442 112Q468 112 494 108Q468 128 444 124Z" fill="#aab7cc"/>')
    tudo = asa(b*.9, "#1b377e", "#2a4fae", 318, 168, 1.05) + corpo + asa(b, "#5b8cf0", "#8fb2fb", 296, 180, 1.22)
    c = f'<g transform="translate(2 {8+sobe*.12}) scale(.118) translate(0 40)">'
    return c + f'<g stroke="{MAR}" stroke-width="30" stroke-linejoin="round" fill="{MAR}">{tudo}</g>'.replace("QQ","") + tudo + "</g>"
# ---- 10 Folha ----
FOLHA = "M8 6 C34 8 52 22 46 48 C22 50 8 34 8 6Z"
def folha():
    return (f'<path d="M44 45 L54 56" stroke="#06341f" stroke-width="8" stroke-linecap="round"/><path d="M44 45 L54 56" stroke="#7a4b22" stroke-width="4" stroke-linecap="round"/>'
      + forma(FOLHA, "#35b56e", "#06341f", 2.4) + '<path d="M8 6 C24 10 46 24 46 48Z" fill="#6fdc9b"/><path d="M11 9 L45 46 M22 21 L23 34 M22 21 L36 22 M32 32 L33 43 M32 32 L44 34" stroke="#0d5a36" stroke-width="1.7" fill="none" stroke-linecap="round"/>')
def folhas(t):
    s = ""
    for k in range(6):
        f = ((k/6 - t) % 1); s += f'<g transform="rotate({k*60} 32 32) translate(32 6)" opacity="{.25+.75*(1-f)}"><path d="M0 0 C9 5 9 15 0 21 C-9 15 -9 5 0 0Z" fill="#35b56e" stroke="#06341f" stroke-width="2.2"/><path d="M0 3 V19" stroke="#c9f7d9" stroke-width="1.4"/></g>'
    return s
# ---- 9 Pixel ----
def grade(linhas, cores, p=3.2, ox=8, oy=6):
    return "".join(f'<rect x="{ox+x*p:.2f}" y="{oy+y*p:.2f}" width="{p+.05}" height="{p+.05}" fill="{cores[c]}" stroke="{cores[c]}" stroke-width=".25"/>' for y, l in enumerate(linhas) for x, c in enumerate(l) if c in cores)
PX = ["#","##","#o#","#oo#","#ooo#","#oooo#","#ooooo#","#oooooo#","#ooooooo#","#oooooooo#","#ooooo#####","#oo#oo#","#o# #oo#","##  #oo#","#    #oo#","     ###"]
PXM = ["   ##       ","  #oo#      ","  #oo#      ","  #oo#      ","  #oo###    ","  #oo#oo### ","###oo#oo#oo#","#oooooooooo#","#oooooooooo#"," #ooooooooo#","  #oooooooo#","  #ooooooo# ","   #oooooo# ","   ######## "]
def ampulheta(t):
    a = 0 if t < .8 else (t-.8)/.2*180; n = min(t/.8, 1)
    L = ["###########"," #ooooooo# "," #ooooooo# "," #ooooooo# ","  #ooooo#  ","   #ooo#   ","    #o#    ","   #ooo#   ","  #ooooo#  "," #ooooooo# "," #ooooooo# "," #ooooooo# ","###########"]
    L = [list(l) for l in L]
    for y in (2,3,4,5):
        if (y-1)/4 > n: L[y] = [("a" if c == "o" else c) for c in L[y]]
    for y in (11,10,9,8):
        if (12-y)/4 <= n+.01: L[y] = [("a" if c == "o" else c) for c in L[y]]
    if n < 1: L[6][5] = L[7][5] = "a"
    return f'<g transform="rotate({a} 32 32)">' + grade(["".join(l) for l in L], {"#":"#111","o":"#fff","a":"#f6b800"}, 4.1, 9.5, 5.3) + "</g>"
def pinos(t):
    s, cores = "", ["#ff6b5e","#ff9f43","#ffd23f","#5cd67a","#3fc1c9","#4d8dff","#8b6cf0","#e667b4"]
    for k, c in enumerate(cores):
        s += f'<path d="M32 32 C36 22 44 14 32 9 C24 14 26 24 32 32Z" fill="{c}" transform="rotate({k*45+t*360} 32 32)"/>'
    return f'<circle cx="32" cy="32" r="25" fill="#fff"/><circle cx="32" cy="32" r="25" fill="none" stroke="#1b1d24" stroke-width="1.6"/>{s}<circle cx="32" cy="32" r="4" fill="#fff"/>'
def pontos(t, cor, borda):
    s = ""
    for k in range(8):
        f = (k/8 - t) % 1; a = k*math.pi/4; r = 2.4+3.2*(1-f)
        s += f'<circle cx="{32+20*math.sin(a):.2f}" cy="{32-20*math.cos(a):.2f}" r="{r:.2f}" fill="{cor}" stroke="{borda}" stroke-width="1.6"/>'
    return s
def gota(t):
    return anel(t, "rgba(255,255,255,.28)", "url(#vidro)", 9, .34) + '<circle cx="32" cy="32" r="24.5" fill="none" stroke="rgba(255,255,255,.75)" stroke-width="1"/><circle cx="32" cy="32" r="15.5" fill="none" stroke="rgba(255,255,255,.5)" stroke-width="1"/>'

SOMBRA = 'filter="url(#s)"'
MODELOS = [
 ("Bico", "O bico do gurim. No carregamento, ele voa.", bico, lambda: mao(OURO, MAR, 2.6), lambda: texto(OURO, MAR, 2.2), voo),
 ("Marinho", "Azul-marinho com borda clara.", lambda: forma(SETA["limpa"], "#14265c", "#fff", 2.6), lambda: mao("#14265c", "#fff", 2.6), lambda: texto("#14265c", "#fff", 2), lambda t: anel(0, "#fff", "#fff", 12.5) + anel(t, "#14265c", OURO, 8)),
 ("Janela Clara", "Branco com contorno preto, no estilo do Windows.", lambda: forma(SETA["cauda"], "#fff", "#000", 1.5), lambda: mao("#fff", "#000", 1.6), lambda: texto("#000", "#fff", .9), lambda t: anel(t, "#cfe6fb", "#1583e0", 8, .3)),
 ("Janela Escura", "O mesmo, em preto com contorno branco.", lambda: forma(SETA["cauda"], "#000", "#fff", 1.7), lambda: mao("#000", "#fff", 1.7), lambda: texto("#000", "#fff", 1.6), lambda t: pontos(t, "#111", "#fff")),
 ("Pomar", "Preto, arredondado e com sombra, no estilo do Mac.", lambda: f'<g {SOMBRA}>'+forma(SETA["gorda"], "#0b0b0d", "#fff", 2.3)+"</g>", lambda: f'<g {SOMBRA}>'+mao("#0b0b0d", "#fff", 2.2)+"</g>", lambda: texto("#0b0b0d", "#fff", 1.5), pinos),
 ("Brisa", "Flecha fina e azul, no estilo do KDE.", lambda: forma(SETA["flecha"], "#2b3440", "#e9f3fa", 2.2), lambda: mao("#2b3440", "#e9f3fa", 2.2), lambda: texto("#2b3440", "#e9f3fa", 1.8), lambda t: anel(0, "#e9f3fa", "#e9f3fa", 9.6, r=21) + anel(t, "#2b3440", "#48b6ea", 6, .5, 21)),
 ("Duende", "Preto e simples, no estilo do GNOME.", lambda: forma(SETA["limpa"], "#1c1c1f", "#f6f5f4", 1.9), lambda: mao("#f6f5f4", "#1c1c1f", 1.8), lambda: texto("#1c1c1f", "#f6f5f4", 1.6), lambda t: anel(0, "#1c1c1f", "#1c1c1f", 10, r=19) + anel(t, "#8d8c8a", "#f6f5f4", 6, .22, 19)),
 ("Vidro", "Translúcido, combina com o tema Vidro.", lambda: f'<g {SOMBRA}><path d="{SETA["limpa"]}" fill="url(#vidro)" stroke="#fff" stroke-width="2.4" stroke-linejoin="round"/></g>', lambda: f'<g opacity=".88" {SOMBRA}>'+mao("#a9c8ff", "#fff", 1.9)+"</g>", lambda: texto("#8db6ff", "#fff", 1.4), gota),
 ("Pixel", "Quadradinhos, no estilo dos computadores antigos.", lambda: grade(PX, {"#":"#111","o":"#fff"}), lambda: grade(PXM, {"#":"#111","o":"#fff"}, 3.9, 8, 5), lambda: grade(["ooo ooo","o##o##o","ooo#ooo"]+["  o#o"]*8+["ooo#ooo","o##o##o","ooo ooo"], {"#":"#111","o":"#fff"}, 3.6, 19.4, 7), ampulheta),
 ("Folha", "Uma folha da nossa mata, com o talo marrom.", folha, lambda: mao("#6fdc9b", "#06341f", 2.4), lambda: texto("#35b56e", "#06341f", 2), folhas),
]
DEFS = ('<defs><linearGradient id="vidro" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#eaf3ff" stop-opacity=".92"/><stop offset="1" stop-color="#5f93ff" stop-opacity=".62"/></linearGradient>'
        '<filter id="s" x="-30%" y="-30%" width="170%" height="170%"><feGaussianBlur in="SourceAlpha" stdDeviation="1.7"/><feOffset dx="0" dy="2.2"/><feComponentTransfer><feFuncA type="linear" slope=".42"/></feComponentTransfer><feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>')
