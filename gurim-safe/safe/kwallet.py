"""A carteira do KDE sobre os mesmos itens. Pasta, nome e tipo viram os atributos server, user e type, iguais aos que o ksecretd do KDE usa."""
import base64
import json
import struct

from gi.repository import Gio, GLib

from . import cofre as C

NOME = "kdewallet"
TIPOS = {1: "plaintext", 2: "base64", 3: "map"}
_M = """changePassword sxs -|close ibs i|closeAllWallets - -|createFolder iss b|deleteWallet s i|disconnectApplication ss b|entriesList iss a{sv}|entryList iss as
entryType isss i|folderDoesNotExist ss b|folderList is as|hasEntry isss b|hasFolder iss b|isEnabled - b|keyDoesNotExist sss b|localWallet - s|mapList iss a{sv}
networkWallet - s|open sxs i|openAsync sxsb i|openPath sxs i|openPathAsync sxsb i|passwordList iss a{sv}|readEntry isss ay|readMap isss ay|readPassword isss s
reconfigure - -|removeEntry isss i|removeFolder iss b|renameEntry issss i|sync is -|users s as|wallets - as|writeEntry issayis i|writeMap issays i|writePassword issss i"""


def _partes(a):
    r, k = [], 0
    while k < len(a) and a != "-":
        n = 5 if a[k:k + 5] == "a{sv}" else 2 if a[k] == "a" else 1
        r.append(a[k:k + n])
        k += n
    return r


XML = '<node><interface name="org.kde.KWallet">' + "".join(
    f'<method name="{n}">' + "".join(f'<arg type="{x}" direction="in"/>' for x in _partes(e)) + "".join(f'<arg type="{x}" direction="out"/>' for x in _partes(s)) + "</method>"
    for n, e, s in (m.split() for m in _M.replace("\n", "|").split("|"))) + "".join(
    f'<signal name="{n}">' + "".join(f'<arg type="{x}"/>' for x in a) + "</signal>" for n, a in
    (("walletOpened", "s"), ("walletAsyncOpened", "ii"), ("walletClosed", "s"), ("folderListUpdated", "s"), ("folderUpdated", "ss"), ("allWalletsClosed", ""), ("walletListDirty", ""))) + "</interface></node>"
SAIDA = {m.split()[0]: m.split()[2] for m in _M.replace("\n", "|").split("|")}


def mapa_para_bytes(m):
    """QMap<QString, QString> no formato do QDataStream, em ordem de nome, como o Qt grava."""
    b = struct.pack(">I", len(m))
    for k in sorted(m):
        for t in (k, m[k]):
            x = t.encode("utf-16-be")
            b += struct.pack(">I", len(x)) + x
    return b


def bytes_para_mapa(b):
    n, k, r = struct.unpack_from(">I", b)[0], 4, {}
    for _ in range(n):
        par = []
        for _ in range(2):
            t = struct.unpack_from(">I", b, k)[0]
            k += 4
            if t == 0xFFFFFFFF:
                par.append("")
                continue
            if k + t > len(b):
                raise ValueError("mapa cortado")
            par.append(b[k:k + t].decode("utf-16-be"))
            k += t
        r[par[0]] = par[1]
    return r


class Carteira:
    def __init__(self, sv):
        self.sv, self.n, self.abertas, self.pastas = sv, 1000, {}, {"Passwords", "Form Data"}  # as que toda carteira nova do KDE tem
        info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
        for c in ("/modules/kwalletd6", "/modules/kwalletd5"):
            sv.con.register_object(c, info, self._chamada, None, None)

    def _chamada(self, _con, de, caminho, _if, metodo, args, inv):
        def responder(v=None):
            s = SAIDA[metodo]
            inv.return_value(None if s == "-" else GLib.Variant(f"({s})", (v,)))
        try:
            r = getattr(self, metodo)(responder, de, caminho, *args.unpack())
            if r is not NotImplemented:
                responder(r)
        except C.ErroCofre as e:
            print("gurim-safe: carteira:", e, flush=True)
            responder({"i": -1, "b": False, "s": "", "as": [], "ay": b"", "a{sv}": {}}.get(SAIDA[metodo]))
        except Exception as e:
            print("gurim-safe: defeito em", metodo, repr(e), flush=True)
            inv.return_dbus_error("org.freedesktop.DBus.Error.Failed", "O Gurim Safe não conseguiu atender.")

    # ---- carteira ----
    def isEnabled(self, *_): return True
    def localWallet(self, *_): return NOME
    def networkWallet(self, *_): return NOME
    def wallets(self, *_): return [NOME]
    def users(self, *_): return []
    def sync(self, *_): return None
    def reconfigure(self, *_): return None
    def changePassword(self, *_): return None
    def closeAllWallets(self, *_): return None  # um programa não fecha o cofre dos outros
    def deleteWallet(self, *_): return -1
    def disconnectApplication(self, *_): return True

    def _novo(self, de):
        self.n += 1
        self.abertas[self.n] = de
        return self.n

    def open(self, responder, de, _c, _nome, _janela, _app):
        self.sv.pedir_abrir(lambda ok: responder(self._novo(de) if ok else -1))
        return NotImplemented

    openPath = open

    def openAsync(self, _r, de, c, _nome, _janela, _app, _sessao):
        self.n += 1
        t = self.n

        def feito(ok):
            self.sv.con.emit_signal(None, c, "org.kde.KWallet", "walletAsyncOpened", GLib.Variant("(ii)", (t, self._novo(de) if ok else -1)))
        GLib.idle_add(lambda: self.sv.pedir_abrir(feito) and False)
        return t

    openPathAsync = openAsync

    def close(self, _r, de, _c, h, _forcar, _app):
        if self.abertas.get(h) == de:
            del self.abertas[h]
        return 0

    # ---- itens ----
    def _ok(self, h, de):
        return self.abertas.get(h) == de and self.sv.itens is not None

    def _todos(self, pasta=None):
        r = {}
        if self.sv.itens is None:
            return r
        for i, v in self.sv.itens.itens.items():
            a = v["atributos"]
            if "server" in a and "user" in a and a.get("type") in (*TIPOS.values(), "binary") and pasta in (None, a["server"]):
                r[(a["server"], a["user"])] = i
        return r

    def folderList(self, _r, de, _c, h, _app):
        return sorted({p for p, _ in self._todos()} | self.pastas) if self._ok(h, de) else []

    def hasFolder(self, r, de, c, h, pasta, app):
        return pasta in self.folderList(r, de, c, h, app)

    def createFolder(self, _r, de, _c, h, pasta, _app):
        if not self._ok(h, de):
            return False
        self.pastas.add(pasta)
        return True

    def entryList(self, _r, de, _c, h, pasta, _app):
        return sorted(k for _, k in self._todos(pasta)) if self._ok(h, de) else []

    def hasEntry(self, _r, de, _c, h, pasta, chave, _app):
        return self._ok(h, de) and (pasta, chave) in self._todos(pasta)

    def folderDoesNotExist(self, _r, _de, _c, _nome, pasta):
        # com o cofre fechado, "não existe" seria um chute: o KWallet também responde só o que sabe
        return self.sv.itens is not None and pasta not in {p for p, _ in self._todos()}

    def keyDoesNotExist(self, _r, _de, _c, _nome, pasta, chave):
        return self.sv.itens is not None and (pasta, chave) not in self._todos(pasta)

    def entryType(self, _r, de, _c, h, pasta, chave, _app):
        i = self._todos(pasta).get((pasta, chave)) if self._ok(h, de) else None
        return {"binary": 2, **{v: k for k, v in TIPOS.items()}}[self.sv.itens.itens[i]["atributos"]["type"]] if i else 0

    def _valor(self, i, forma):
        """O mesmo segredo na forma pedida: s texto, ay os bytes que o KDE espera."""
        s, tipo = self.sv.itens.segredo(i), self.sv.itens.itens[i]["atributos"]["type"]
        if tipo == "base64":
            s = base64.b64decode(s)
        elif tipo == "map":
            s = mapa_para_bytes(json.loads(s) if s else {})
        return s.decode("utf-8", "replace") if forma == "s" else s

    def _ler(self, responder, de, h, pasta, chave, forma):
        vazio = "" if forma == "s" else b""
        i = self._todos(pasta).get((pasta, chave)) if self._ok(h, de) else None
        if i is None:
            return vazio
        self.sv.pode(i, de, lambda ok: responder(self._valor(i, forma) if ok and self.sv.itens and i in self.sv.itens.itens else vazio))
        return NotImplemented

    def readPassword(self, r, de, _c, h, pasta, chave, _app): return self._ler(r, de, h, pasta, chave, "s")
    def readEntry(self, r, de, _c, h, pasta, chave, _app): return self._ler(r, de, h, pasta, chave, "ay")
    def readMap(self, r, de, _c, h, pasta, chave, _app): return self._ler(r, de, h, pasta, chave, "ay")

    def _lista(self, responder, de, h, pasta, tipo):
        ids = {k: i for (_, k), i in self._todos(pasta).items() if tipo in (None, self.sv.itens.itens[i]["atributos"]["type"])} if self._ok(h, de) else {}
        if not ids:
            return {}
        r, falta = {}, [len(ids)]

        def um(k, i, ok):
            if ok and self.sv.itens and i in self.sv.itens.itens:
                r[k] = GLib.Variant("s", self._valor(i, "s")) if tipo == "plaintext" else GLib.Variant("ay", self._valor(i, "ay"))
            falta[0] -= 1
            if not falta[0]:
                responder(r)
        for k, i in ids.items():
            self.sv.pode(i, de, lambda ok, k=k, i=i: um(k, i, ok))
        return NotImplemented

    def passwordList(self, r, de, _c, h, pasta, _app): return self._lista(r, de, h, pasta, "plaintext")
    def mapList(self, r, de, _c, h, pasta, _app): return self._lista(r, de, h, pasta, "map")
    def entriesList(self, r, de, _c, h, pasta, _app): return self._lista(r, de, h, pasta, None)

    def _mexer(self, responder, de, h, pasta, chave, acao):
        """Grava ou apaga. 0 deu certo, -1 não."""
        if not self._ok(h, de):
            return -1
        i = self._todos(pasta).get((pasta, chave))

        def feito(ok):
            try:
                if ok and self.sv.itens is not None:
                    return responder(acao(i))
            except (C.ErroCofre, KeyError) as e:
                print("gurim-safe: carteira:", e, flush=True)
            responder(-1)
        if i is None:
            feito(True)
        else:
            self.sv.pode(i, de, feito)
        return NotImplemented

    def _escrever(self, r, de, h, pasta, chave, segredo, tipo):
        def acao(i):
            a = {"xdg:schema": "org.qt.keychain", "server": pasta, "user": chave, "type": tipo}
            self.sv.guardar(f"{pasta}/{chave}", {**(self.sv.itens.itens[i]["atributos"] if i else {}), **a}, segredo, "text/plain", self.sv.quem(de), i)
            self.pastas.add(pasta)
            self.sv.con.emit_signal(None, "/modules/kwalletd6", "org.kde.KWallet", "folderUpdated", GLib.Variant("(ss)", (NOME, pasta)))
            return 0
        return self._mexer(r, de, h, pasta, chave, acao)

    def writePassword(self, r, de, _c, h, pasta, chave, valor, _app):
        return self._escrever(r, de, h, pasta, chave, valor.encode("utf-8", "replace"), "plaintext")

    def writeMap(self, r, de, _c, h, pasta, chave, valor, _app):
        try:
            m = bytes_para_mapa(bytes(valor))
        except (struct.error, ValueError, UnicodeDecodeError):
            return -1
        return self._escrever(r, de, h, pasta, chave, json.dumps(m, ensure_ascii=False).encode(), "map")

    def writeEntry(self, r, de, c, h, pasta, chave, valor, tipo, app):
        valor = bytes(valor)
        if tipo == 3:
            return self.writeMap(r, de, c, h, pasta, chave, valor, app)
        if tipo == 1:
            if len(valor) >= 4 and struct.unpack(">I", valor[:4])[0] == len(valor) - 4:  # uma QString serializada, como o KDE antigo mandava
                valor = valor[4:].decode("utf-16-be", "replace").encode()
            return self._escrever(r, de, h, pasta, chave, valor, "plaintext")
        return self._escrever(r, de, h, pasta, chave, base64.b64encode(valor), "base64")

    def removeEntry(self, r, de, _c, h, pasta, chave, _app):
        def acao(i):
            if i is None:
                return -3  # não havia: o mesmo número do KWallet
            self.sv.apagar(i)
            return 0
        return self._mexer(r, de, h, pasta, chave, acao)

    def renameEntry(self, r, de, _c, h, pasta, velho, novo, _app):
        if (pasta, novo) in self._todos(pasta):
            return -1

        def acao(i):
            if i is None:
                return -1
            self.sv.itens.mudar(i, rotulo=f"{pasta}/{novo}", atributos={**self.sv.itens.itens[i]["atributos"], "user": novo})
            self.sv._indice()
            return 0
        return self._mexer(r, de, h, pasta, velho, acao)

    def removeFolder(self, r, de, _c, h, pasta, _app):
        if not self._ok(h, de):
            return False
        ids = list(self._todos(pasta).values())
        q = self.sv.quem(de)
        if any(self.sv.itens.itens[i]["dono"] not in (None, q) for i in ids):
            return False
        for i in ids:
            self.sv.apagar(i)
        self.pastas.discard(pasta)
        return True
