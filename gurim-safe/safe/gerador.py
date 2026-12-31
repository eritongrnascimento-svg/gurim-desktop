"""Senhas novas e a força delas."""
import math
import secrets
import string

_C = "b c d f g j l m n p r s t v z br cr dr fr gr pr tr bl cl fl pl ch lh nh".split()
_V = "a e i o u ão ei ai ou".split()
_V = [v for v in _V if v.isascii()]  # senha sem acento entra em qualquer teclado e em qualquer site
SIMBOLOS = "!@#$%&*+=?"
SILABA = math.log2(len(_C) * len(_V))
LETRAS = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ"  # sem l, I e O, que se confundem


def palavras(n=5, numeros=True, simbolos=True):
    """Palavras inventadas, fáceis de falar e digitar. Devolve (senha, bits). Os bits contam só o que foi sorteado."""
    sep, bits, r = "-", 0.0, []
    for _ in range(n):
        r.append("".join(secrets.choice(_C) + secrets.choice(_V) for _ in range(2)).capitalize())
        bits += 2 * SILABA
    if numeros:
        for k in range(0, n, 2):
            r[k] += secrets.choice("23456789")
            bits += 3
    if simbolos:
        sep = secrets.choice(SIMBOLOS)
        bits += math.log2(len(SIMBOLOS))
    return sep.join(r), bits


def letras(n=20, numeros=True, simbolos=True):
    grupos = [LETRAS[:25], LETRAS[25:]] + ([string.digits[2:]] if numeros else []) + ([SIMBOLOS] if simbolos else [])
    tudo = "".join(grupos)
    while True:
        s = "".join(secrets.choice(tudo) for _ in range(n))
        if all(set(g) & set(s) for g in grupos):
            return s, n * math.log2(len(tudo))


NIVEIS = ((40, 1, "Fraca"), (60, 2, "Média"), (80, 3, "Forte"), (float("inf"), 4, "Muito forte"))


def nivel(bits):
    return next((n, t) for ate, n, t in NIVEIS if bits < ate)


def bits(senha, *pistas):
    """Quantas tentativas um programa de quebra precisaria, em bits. Senha de gente: conta padrões, nomes e datas, não só o tamanho."""
    if not senha:
        return 0.0
    try:
        from zxcvbn import zxcvbn
        r = zxcvbn(senha[:72], user_inputs=[p for p in pistas if p])
        return float(r["guesses_log10"]) * math.log2(10) + max(0, len(set(senha[72:]))) * 1.0
    except Exception:  # sem a biblioteca, uma conta mais severa
        return len(set(senha)) * 3.0
