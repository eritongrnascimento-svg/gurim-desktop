"""Traz o que está na Carteira do KDE e no Chaveiro do GNOME.

Só lê. Nada é escrito, apagado ou fechado nos cofres antigos. Cada cofre é lido duas vezes, para pegar mudança no meio do caminho, e cada
item guardado é comparado com o original. Se algo não bate, o que entrou sai e o cofre antigo continua atendendo.

O KDE precisa de duas leituras: a comum (org.freedesktop.secrets) traz os atributos, mas esconde pastas como a xdg-desktop-portal, onde está
a chave dos Flatpaks. A interna (org.kde.ksecretd) traz tudo, mas sem os atributos.
"""
import base64
import hashlib
import json
import os

from cryptography.hazmat.primitives import hashes, padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from gi.repository import Gio, GLib

from . import cofre as C
from .kwallet import TIPOS, bytes_para_mapa
from .servico import PRIMO, RAIZ, S, VELHO, falar

ESPERA = 180


class Barramento:
    def __init__(self):
        self.con = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def chamar(self, nome, caminho, iface, metodo, args=None, espera=30):
        try:
            return self.con.call_sync(nome, caminho, iface, metodo, args, None, Gio.DBusCallFlags.NONE, espera * 1000, None).unpack()
        except GLib.Error as e:
            raise C.ErroCofre(f"O cofre antigo não respondeu ({e.message}).") from e

    def dono(self, nome):
        """(conexão, executável) de quem atende o nome agora. Não acorda ninguém."""
        try:
            u = self.con.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "GetNameOwner", GLib.Variant("(s)", (nome,)), None, 0, 2000, None).unpack()[0]
            pid = self.con.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "GetConnectionUnixProcessID", GLib.Variant("(s)", (u,)), None, 0, 2000, None).unpack()[0]
        except GLib.Error:
            return None, ""
        try:
            with open(f"/proc/{pid}/comm") as f:
                return u, f.read().strip()
        except OSError:
            return u, ""

    def prop(self, nome, caminho, iface, prop):
        return self.chamar(nome, caminho, "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (iface, prop)))[0]


def _sessao(b, nome):
    """O ksecretd 6.24 erra a conta em dois casos, 4 vezes em mil: número combinado que começa com zero e chave pública que começa com 0xFF.
    Não dá para corrigir o lado de lá, então a chave é sorteada de novo até cair fora deles."""
    while True:
        x = int.from_bytes(os.urandom(128), "big") % (PRIMO - 3) + 2
        pub = pow(2, x, PRIMO).to_bytes(128, "big")
        if not 1 <= pub[0] <= 127:
            continue
        y, c = b.chamar(nome, RAIZ, S + "Service", "OpenSession", GLib.Variant("(sv)", ("dh-ietf1024-sha256-aes128-cbc-pkcs7", GLib.Variant("ay", pub))))
        y = bytes(y)
        comum = pow(int.from_bytes(y, "big"), x, PRIMO).to_bytes(128, "big")
        if comum[0]:
            return c, HKDF(hashes.SHA256(), 16, None, b"").derive(comum)
        b.chamar(nome, c, S + "Session", "Close")


def _abrir_tudo(b, nome, objetos):
    livres, aviso = b.chamar(nome, RAIZ, S + "Service", "Unlock", GLib.Variant("(ao)", (objetos,)), ESPERA)
    if aviso == "/":
        return
    laco, r = GLib.MainLoop(), {}

    def fim(_c, _s, _o, _i, _n, v):
        r["negou"] = v.unpack()[0]
        laco.quit()
    a = b.con.signal_subscribe(None, S + "Prompt", "Completed", aviso, None, 0, fim)
    t = GLib.timeout_add_seconds(ESPERA, laco.quit)
    try:
        b.chamar(nome, aviso, S + "Prompt", "Prompt", GLib.Variant("(s)", ("",)))
        laco.run()
    finally:
        b.con.signal_unsubscribe(a)
        if r:
            GLib.source_remove(t)
    if r.get("negou", True):
        raise C.ErroCofre("O cofre antigo não foi aberto.")


def _ler_secrets(b, nome, origem):
    r = []
    cols = b.prop(nome, RAIZ, S + "Service", "Collections")
    fechadas = [c for c in cols if b.prop(nome, c, S + "Collection", "Locked")]
    if fechadas:
        _abrir_tudo(b, nome, fechadas)
    sessao, chave = _sessao(b, nome)
    try:
        for col in cols:
            for item in b.prop(nome, col, S + "Collection", "Items"):
                p = b.chamar(nome, item, "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (S + "Item",)))[0]
                _, iv, dados, tipo = b.chamar(nome, item, S + "Item", "GetSecret", GLib.Variant("(o)", (sessao,)))[0]
                c = Cipher(algorithms.AES(chave), modes.CBC(bytes(iv))).decryptor()
                u = padding.PKCS7(128).unpadder()
                segredo = u.update(c.update(bytes(dados)) + c.finalize()) + u.finalize()
                r.append({"rotulo": p.get("Label", ""), "atributos": p.get("Attributes", {}), "segredo": segredo, "tipo": tipo or "text/plain",
                          "criado": p.get("Created", 0), "mudou": p.get("Modified", 0), "origem": origem})
    finally:
        try:
            b.chamar(nome, sessao, S + "Session", "Close")
        except C.ErroCofre:
            pass
    return r


def _ler_carteira(b, itens):
    """Junta as duas leituras do KDE. O conteúdo e o tipo vêm da interna, que é completa. Da comum vêm as datas, os atributos e o que os programas
    guardaram por ela. Conforme a versão do KDE que gravou, a comum mostra o mesmo item sem atributos ou com os bytes crus."""
    nome, cam, ifa, app = "org.kde.ksecretd", "/ksecretd", "org.kde.KWallet", "gurim-safe"

    def k(m, f, *a):
        return b.chamar(nome, cam, ifa, m, GLib.Variant(f, a), ESPERA)[0]
    sobra, r = list(itens), []
    for carteira in b.chamar(nome, cam, ifa, "wallets")[0]:
        h = k("open", "(sxs)", carteira, 0, app)
        if h < 0:
            raise C.ErroCofre("A Carteira do KDE não foi aberta.")
        try:
            soltos = 0
            for pasta in k("folderList", "(is)", h, app):
                chaves = k("entryList", "(iss)", h, pasta, app)
                if pasta == "Secret Service":
                    soltos = len(chaves)
                    continue
                for ch in chaves:
                    t = k("entryType", "(isss)", h, pasta, ch, app)
                    if t == 1:
                        seg = k("readPassword", "(isss)", h, pasta, ch, app).encode()
                    elif t == 3:
                        seg = json.dumps(bytes_para_mapa(bytes(k("readMap", "(isss)", h, pasta, ch, app))), ensure_ascii=False, sort_keys=True).encode()
                    else:
                        t, seg = 2, base64.b64encode(bytes(k("readEntry", "(isss)", h, pasta, ch, app)))
                    par = next((i for i in sobra if (i["atributos"].get("server"), i["atributos"].get("user")) == (pasta, ch)), None) \
                        or next((i for i in sobra if "server" not in i["atributos"] and i["rotulo"] == f"{pasta}/{ch}"), None)
                    if par:
                        sobra.remove(par)
                    par = par or {"atributos": {}, "criado": 0, "mudou": 0}
                    r.append({"rotulo": f"{pasta}/{ch}", "atributos": {"xdg:schema": "org.qt.keychain", **par["atributos"], "server": pasta, "user": ch, "type": TIPOS[t]},
                              "segredo": seg, "tipo": "text/plain", "criado": par["criado"], "mudou": par["mudou"], "origem": "kde"})
            if soltos > len(sobra):
                raise C.ErroCofre("A Carteira do KDE tem itens que não consegui ler.")
        finally:
            try:
                k("close", "(ibs)", h, False, app)
            except C.ErroCofre:
                pass
    return r + sobra


def _tem_arquivo(sub, fim):
    d = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), sub)
    try:
        return any(x.endswith(fim) for x in os.listdir(d))
    except OSError:
        return False


def procurar(b=None):
    """[{"id", "nome", "pronto", "motivo"}]. Um cofre que existe e não pode ser lido aparece com o motivo, nunca some da lista."""
    b, r = b or Barramento(), []
    u, _ = b.dono("org.kde.secretservicecompat")
    if u or _tem_arquivo("kwalletd", ".kwl"):
        r.append({"id": "kde", "nome": "Carteira do KDE", "pronto": bool(u), "motivo": "" if u else "Ela existe, mas não está aberta nesta sessão."})
    g, quem = b.dono("org.freedesktop.secrets")
    if quem.startswith("gnome-keyring"):
        r.append({"id": "gnome", "nome": "Chaveiro do GNOME", "pronto": True, "motivo": ""})
    elif _tem_arquivo("keyrings", ".keyring"):
        r.append({"id": "gnome", "nome": "Chaveiro do GNOME", "pronto": False, "motivo": "Ele existe, mas não está aberto nesta sessão."})
    return r


def ler(id_, b=None):
    b = b or Barramento()
    if id_ == "gnome":
        u, quem = b.dono("org.freedesktop.secrets")
        if not quem.startswith("gnome-keyring"):
            raise C.ErroCofre("O Chaveiro do GNOME não está aberto.")
        return _ler_secrets(b, u, "gnome")
    u, _ = b.dono("org.kde.secretservicecompat")
    if not u:
        raise C.ErroCofre("A Carteira do KDE não está aberta.")
    return _ler_carteira(b, _ler_secrets(b, u, "kde"))


def _assinatura(i):
    return json.dumps(i["atributos"], sort_keys=True), hashlib.sha256(i["segredo"]).hexdigest()


GENERICO = {"xdg:schema": "org.freedesktop.Secret.Generic"}


def _sem_generico(a):
    """O GNOME põe esta etiqueta por conta própria. Ela não faz do item outro item."""
    return {k: v for k, v in a.items() if GENERICO.get(k) != v}


def juntar(listas):
    """Um item igual nos dois cofres entra uma vez. Se só o segredo difere, vale o mais novo. O outro é guardado de lado, onde nenhum programa o acha por engano."""
    por = {}
    for i in [i for lista in listas for i in lista]:
        por.setdefault(json.dumps(_sem_generico(i["atributos"]), sort_keys=True) if i["atributos"] else object(), []).append(i)
    r, conflitos = [], 0
    for grupo in por.values():
        grupo.sort(key=lambda i: -i["mudou"])
        if any(GENERICO.items() <= i["atributos"].items() for i in grupo):
            grupo[0] = {**grupo[0], "atributos": {**grupo[0]["atributos"], **GENERICO}}
        vistos = set()
        for n, i in enumerate(grupo):
            h = hashlib.sha256(i["segredo"]).hexdigest()
            if h in vistos:
                continue
            if vistos:
                conflitos += 1
                i = {**i, "rotulo": i["rotulo"] + VELHO, "atributos": {"cloud.gurimos.guardado": json.dumps(i["atributos"], sort_keys=True)}}
            vistos.add(h)
            r.append(i)
    return r, conflitos


def trazer(ids, codigo, passo=lambda feito, total: None, b=None):
    """Copia, confere e devolve {"total", "novos", "repetidos", "conflitos"}. Em qualquer dúvida desfaz e avisa."""
    b = b or Barramento()
    passo(0, 0)
    primeira = {i: ler(i, b) for i in ids}
    itens, conflitos = juntar(primeira.values())
    aqui = falar({"op": "resumos", "codigo": codigo})["itens"]
    ja = {(json.dumps(x["atributos"], sort_keys=True), x["resumo"]) for x in aqui}
    vivos = {json.dumps(_sem_generico(x["atributos"]), sort_keys=True): x for x in aqui if x["atributos"]}
    novos, afastar = [], []
    for n, i in enumerate(itens):  # numa segunda vez, o mesmo item pode ter mudado aqui ou lá: vale o mais novo
        x = vivos.get(json.dumps(_sem_generico(i["atributos"]), sort_keys=True)) if i["atributos"] else None
        if _assinatura(i) in ja or x and x["resumo"] == _assinatura(i)[1]:
            itens[n] = {**i, "atributos": x["atributos"]} if x else i
            continue
        if x:
            conflitos += 1
            if i["mudou"] > x["mudou"]:
                afastar.append(x["id"])
            else:
                i = itens[n] = {**i, "rotulo": i["rotulo"] + VELHO, "atributos": {"cloud.gurimos.guardado": json.dumps(i["atributos"], sort_keys=True)}}
                if _assinatura(i) in ja:
                    continue
        novos.append(i)
    entraram = []
    try:
        if novos:
            r = falar({"op": "trazer", "codigo": codigo, "afastar": afastar, "itens": [{**i, "segredo": base64.b64encode(i["segredo"]).decode()} for i in novos]}, 180)
            entraram = r["ids"]
            if len(entraram) != len(novos) or r["resumos"] != [hashlib.sha256(i["segredo"]).hexdigest() for i in novos]:
                raise C.ErroCofre("A cópia não saiu igual ao original.")
        guardados = {(json.dumps(x["atributos"], sort_keys=True), x["resumo"]) for x in falar({"op": "resumos", "codigo": codigo})["itens"]}
        for n, i in enumerate(itens, 1):
            if _assinatura(i) not in guardados:
                raise C.ErroCofre("Um item não ficou guardado.")
            passo(n, len(itens))
        for o in ids:
            if sorted(map(_assinatura, ler(o, b))) != sorted(map(_assinatura, primeira[o])):
                raise C.ErroCofre("Um programa mudou o cofre antigo durante a cópia. Tente de novo.")
    except BaseException:
        if entraram:
            falar({"op": "apagar", "codigo": codigo, "ids": entraram})
            falar({"op": "reaproximar", "codigo": codigo, "ids": afastar})
        raise
    return {"total": len(itens), "novos": len(novos), "repetidos": sum(map(len, primeira.values())) - len(itens), "conflitos": conflitos}
