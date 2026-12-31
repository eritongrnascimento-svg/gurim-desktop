"""As escolhas da pessoa e a situação do cofre nesta conta."""
import json
import os
import time

from . import cofre as C

PADRAO = {"entrada": True, "tela": True, "fechar": 5, "apagar": 30, "conferir": True, "avisar": True, "impresso": 0}


def _arq():
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "gurim-safe", "ajustes.json")


def _json(c):
    try:
        with open(c, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def ler():
    """Um valor de outro tipo no arquivo é ignorado e vale o padrão."""
    d = _json(_arq())
    return {k: d[k] if type(d.get(k)) is type(v) else v for k, v in PADRAO.items()}


def gravar(**v):
    c = _arq()
    os.makedirs(os.path.dirname(c), mode=0o700, exist_ok=True)
    C.gravar(c, json.dumps({**ler(), **v}).encode())


def _situacao(dir_=None):
    return os.path.join(dir_ or C.pasta(), "situacao.json")


def situacao(dir_=None):
    """{"ativo": bool, "desde": hora em que assumiu, "origens": [...]}. Sem o arquivo, o cofre antigo continua atendendo."""
    d = _json(_situacao(dir_))
    return {"ativo": d.get("ativo") is True, "desde": d["desde"] if type(d.get("desde")) is int else 0, "origens": [x for x in d.get("origens", []) if isinstance(x, str)] if isinstance(d.get("origens"), list) else []}


def situar(ativo, origens=None, dir_=None):
    s = situacao(dir_)
    C.gravar(_situacao(dir_), json.dumps({"ativo": ativo, "desde": int(time.time()) if ativo and not s["ativo"] else s["desde"], "origens": s["origens"] if origens is None else list(origens)}).encode())
