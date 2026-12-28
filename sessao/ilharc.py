"""Lê e muda uma opção da Ilha no arquivo dela (ilharc), uma linha por vez: o resto fica byte a byte como estava. A Ilha relê na hora."""
import os, re, stat

ARQUIVO = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "ilharc")
VOLTA = {"n": "\n", "t": "\t", "r": "\r", "s": " ", "\\": "\\", ";": "\\;", ",": "\\,"}


def linhas():
    try:
        with open(ARQUIVO, encoding="utf-8", errors="surrogateescape", newline="") as f:
            return f.read().split("\n")
    except OSError:
        return []


def limpo(t):
    b = re.sub(rb"\\(?:x([0-9a-fA-F]{2})|(.))", lambda m: bytes([int(m[1], 16)]) if m[1] else VOLTA.get(m[2].decode("latin-1"), "\\" + m[2].decode("latin-1")).encode("latin-1"),
               t.encode("utf-8", "surrogateescape"))
    return b.decode("utf-8", "replace")


def ler(chave, padrao=""):
    for linha in linhas():
        if linha.startswith("["):  # as opções ficam antes do primeiro grupo
            break
        k, tem, v = linha.partition("=")
        if tem and k.strip() == chave:
            return limpo(v.strip())
    return padrao


def por(chave, valor):
    """valor None apaga a opção, e a Ilha volta ao padrão dela."""
    t = None if valor is None else re.sub(r"^ | $", r"\\s", str(valor).replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r"))
    todas = linhas()
    fim = next((n for n, x in enumerate(todas) if x.startswith("[")), len(todas))
    cabeca = [x for x in todas[:fim] if x.partition("=")[0].strip() != chave]
    if t is not None:
        n = len(cabeca)
        while n and not cabeca[n - 1].strip():
            n -= 1
        cabeca.insert(n, f"{chave}={t}")
    novo = cabeca + todas[fim:]
    if novo == todas:
        return
    if novo and novo[-1]:
        novo.append("")
    alvo = os.path.realpath(ARQUIVO)
    os.makedirs(os.path.dirname(alvo), exist_ok=True)
    modo = stat.S_IMODE(os.stat(alvo).st_mode) if os.path.exists(alvo) else 0o600
    with open(alvo + ".gurim-novo", "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        os.fchmod(f.fileno(), modo)
        f.write("\n".join(novo))
    os.replace(alvo + ".gurim-novo", alvo)


def na_lista(chave, item, dentro):
    """Põe (no fim) ou tira um item de uma lista de uma linha por item."""
    antes = [x for x in ler(chave).split("\n") if x]
    if (item in antes) != dentro:
        por(chave, "\n".join([*antes, item] if dentro else [x for x in antes if x != item]) + ("\n" if dentro or len(antes) > 1 else ""))
