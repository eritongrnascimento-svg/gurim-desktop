"""Modo Tile: o que a ponte, o preparar e o painel precisam saber sobre ele.

As escolhas ficam na parte "tile" do painel.json. Valor estranho vira o padrão: o arquivo pode ter sido mexido à mão.
"""
import json, os

ARRANJOS = {"dividir": "dwindle", "principal": "master", "colunas": "scrolling"}
BOTOES = {"nenhum": [], "fechar": ["close"], "todos": ["minimize", "maximize", "close"]}
# Só valem com o Tile na tela em uso. No Tradicional, as mesmas teclas continuam como estavam.
ATALHOS = {f"Mod+{t}": f"window-focus-{d}" for t, d in (("Left", "left"), ("Right", "right"), ("Up", "up"), ("Down", "down"))}
ATALHOS.update({f"Mod+Shift+{t}": f"window-move-{d}" for t, d in (("Left", "left"), ("Right", "right"), ("Up", "up"), ("Down", "down"))})
ATALHOS["Mod+T"] = "window-toggle-floating"
# Perguntas e avisos do próprio Gurim nunca entram no arranjo.
SEMPRE = ["^gurim-(avisos|emojis)$", "^gurim-desktop-", "^(polkit|lxqt-policykit|gcr-prompter|pinentry)"]
SOLTAS = [r"^(org\.kde\.)?kcalc$", r"^(org\.gnome\.Calculator|gnome-calculator|galculator|mate-calc)$", "[Qq]alculate", "[Cc]alculadora"]
FLUTUANTE = ["^[Pp]icture.[Ii]n.[Pp]icture$", "^[Ii]magem em imagem$", "^V[ií]deo flutuante$"]  # o compositor não aceita (?i)


def layout(gosto):
    return ARRANJOS.get(gosto.get("arranjo") if isinstance(gosto.get("arranjo"), str) else "", "dwindle")


def regras(gosto, centro=True):
    """As regras de janela, em TOML. Uma escolha nova regrava o arquivo e o compositor relê sozinho."""
    qual = gosto.get("botoes")
    botoes = BOTOES.get(qual if isinstance(qual, str) else "", BOTOES["fechar"])
    r = ["# Feito pelo Gurim Desktop a cada entrada. Mude em Configurações, nas páginas Janelas e Modo Tile.",
         "[[window_rule]]", 'match.layout = ["dwindle", "master", "scrolling"]', "title_bar_buttons = " + json.dumps(botoes),
         "[[window_rule]]", "match.app_id = " + json.dumps(SEMPRE), "default_floating = true"]
    if centro:  # no modo Tradicional, janelas comuns começam no centro da área útil
        r += ["[[window_rule]]", "match.is_dialog = false", "match.is_fullscreen = false", "match.is_maximized = false",
              'default_position = { x = 0, y = 0, anchor = "center" }']
    if gosto.get("soltas") is not False:
        for campo, quais in (("app_id", SOLTAS), ("title", FLUTUANTE)):
            r += ["[[window_rule]]", f"match.{campo} = " + json.dumps(quais, ensure_ascii=False), "default_floating = true"]
        r += ["[[window_rule]]", "match.is_dialog = true", "default_floating = true"]
    return "\n".join(r) + "\n"


def gravar_regras(gosto, centro=True):
    """No diretório da sessão, que some ao sair. Devolve o caminho."""
    pasta = os.path.join(os.environ["XDG_RUNTIME_DIR"], "gurim-desktop")
    os.makedirs(pasta, mode=0o700, exist_ok=True)
    alvo, texto = os.path.join(pasta, "tile.toml"), regras(gosto, centro)
    try:
        with open(alvo, encoding="utf-8") as f:
            if f.read() == texto:
                return alvo
    except OSError:
        pass
    with open(alvo + ".novo", "w", encoding="utf-8") as f:
        f.write(texto)
    os.replace(alvo + ".novo", alvo)
    return alvo
