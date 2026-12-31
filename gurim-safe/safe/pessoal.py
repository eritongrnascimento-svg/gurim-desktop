"""As senhas da pessoa, no pessoal.kdbx. Só a janela abre este arquivo: o serviço nem sabe o que tem nele.

Cada item usa os campos comuns do KeePass (título, usuário, senha, URL, notas, otp), então aparece certo no KeePassXC."""
import csv
import io
import json
import os
import re
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import parse_qs, quote, urlsplit

from pykeepass import PyKeePass
from pykeepass.exceptions import CredentialsError

from . import cofre as C
from . import gerador

CAMPOS = ("nome", "site", "usuario", "senha", "codigo", "obs")
NOTA, FAVORITO, SENSIVEL = "Nota", "Favorito", "Pedir senha"
MAX_ARQUIVO = 64 << 20


def segredo_do_codigo(t):
    """Aceita o texto que o site mostra (letras em blocos) ou o endereço otpauth:// do QR. Devolve o otpauth://."""
    t = (t or "").strip()
    if not t:
        return ""
    import pyotp
    try:
        if t.lower().startswith("otpauth://"):
            u = pyotp.parse_uri(t)
            if not isinstance(u, pyotp.TOTP):
                raise ValueError
            u.now()
            return t
        s = re.sub(r"[\s-]", "", t).upper().rstrip("=")
        if len(s) < 8:
            raise ValueError
        pyotp.TOTP(s).now()
        return "otpauth://totp/conta?secret=" + s
    except Exception:
        raise C.ErroCofre("Esse não é um código de configuração válido. Copie o texto que o site mostra junto com o QR.") from None


def codigo_agora(otp, agora=None):
    """(6 dígitos, segundos que faltam)."""
    import pyotp
    t = pyotp.parse_uri(otp)
    agora = time.time() if agora is None else agora
    return t.at(int(agora)), int(t.interval - agora % t.interval)


def dominio(site):
    s = (site or "").strip()
    if not s:
        return ""
    try:
        h = urlsplit(s if "://" in s else "https://" + s).hostname or ""
    except ValueError:
        return ""
    return h.removeprefix("www.")


def endereco(site):
    """O que pode ser aberto no navegador. Nada além de http e https."""
    s = (site or "").strip()
    if "://" not in s:
        s = "https://" + s
    return s if re.match(r"^https?://[^\s/]+\.[^\s]+$", s, re.I) else None


class Pessoal:
    def __init__(self, dir_, codigo):
        self.arq = C.Arquivo(dir_, "pessoal", codigo)
        self._apagado = None

    def fechar(self):
        self._apagado = None
        self.arq.fechar()

    @property
    def recuperado(self):
        return self.arq.recuperado

    def _vivos(self):
        lixo = self.arq.kp.recyclebin_group
        for e in self.arq.kp.entries or []:
            if lixo is None or e.group is None or e.group.uuid != lixo.uuid:
                yield e

    def _e(self, id_):
        e = self.arq.kp.find_entries(uuid=uuid.UUID(hex=id_), first=True)
        if e is None:
            raise C.ErroCofre("Esse item não existe mais.")
        return e

    @staticmethod
    def _item(e):
        tags = [x for x in (e.tags or []) if x]
        m = e.mtime or datetime.now(timezone.utc)
        nota = NOTA in tags or not (e.username or e.password or e.url or e.otp) and bool(e.notes)
        return {"id": e.uuid.hex, "nome": e.title or "", "usuario": e.username or "", "site": e.url or "", "obs": e.notes or "", "nota": nota, "tem_codigo": bool(e.otp),
                "favorito": FAVORITO in tags, "sensivel": SENSIVEL in tags, "mudou": m.timestamp()}

    def listar(self, o_que="senhas", busca=""):
        """Nada de senha aqui: a lista só leva o que aparece na tela."""
        f = {"senhas": lambda i: not i["nota"], "notas": lambda i: i["nota"], "codigos": lambda i: i["tem_codigo"], "favoritos": lambda i: i["favorito"], "tudo": lambda i: True}[o_que]
        p = busca.casefold().split()
        r = [i for i in map(self._item, self._vivos()) if f(i) and all(x in f'{i["nome"]} {i["usuario"]} {i["site"]} {"" if i["nota"] else i["obs"]}'.casefold() for x in p)]
        return sorted(r, key=lambda i: (i["nome"].casefold(), i["usuario"].casefold()))

    def contar(self):
        t = self.listar("tudo")
        return {"senhas": sum(not i["nota"] for i in t), "notas": sum(i["nota"] for i in t), "codigos": sum(i["tem_codigo"] for i in t), "favoritos": sum(i["favorito"] for i in t)}

    def item(self, id_):
        return self._item(self._e(id_))

    def senha(self, id_):
        return self._e(id_).password or ""

    def otp(self, id_):
        return self._e(id_).otp or ""

    @staticmethod
    def _limpo(v):
        r = {k: (v.get(k) or "").replace("\r\n", "\n") for k in CAMPOS}
        for k in ("nome", "site", "usuario"):
            r[k] = r[k].strip()
        if not all(C._xml_ok(x) for x in r.values()):
            raise C.ErroCofre("Um dos campos tem um caractere que não dá para guardar.")
        r["codigo"] = segredo_do_codigo(r["codigo"])
        r["nome"] = r["nome"] or dominio(r["site"]) or r["usuario"]
        if not r["nome"]:
            raise C.ErroCofre("Dê um nome.")
        return r

    @staticmethod
    def _por(e, r, tags):
        e.title, e.url, e.username, e.password, e.notes = r["nome"], r["site"], r["usuario"], r["senha"], r["obs"]
        if r["codigo"]:
            e.otp = r["codigo"]
        elif e.otp:
            e.otp = ""
        e.tags = tags

    def criar(self, nota=False, favorito=False, sensivel=False, **v):
        return self.criar_varios([{**v, "nota": nota, "favorito": favorito, "sensivel": sensivel}])[0]

    def criar_varios(self, lista):
        prontos = [(self._limpo(v), [t for t, k in ((NOTA, "nota"), (FAVORITO, "favorito"), (SENSIVEL, "sensivel")) if v.get(k)]) for v in lista]
        ids = []
        with self.arq.mudando() as kp:
            for r, tags in prontos:
                e = kp.add_entry(kp.root_group, "novo", "", "", force_creation=True)
                self._por(e, r, tags)
                ids.append(e.uuid.hex)
        return ids

    def mudar(self, id_, **v):
        """Só os campos dados. A versão anterior fica no histórico do item, que o KeePassXC também mostra."""
        e = self._e(id_)
        i = self._item(e)
        r = {"nome": i["nome"], "site": i["site"], "usuario": i["usuario"], "obs": i["obs"], "senha": e.password or "", "codigo": e.otp or "", **{k: x for k, x in v.items() if k in CAMPOS}}
        r = self._limpo(r)
        meus = {NOTA: v.get("nota", i["nota"]), FAVORITO: v.get("favorito", i["favorito"]), SENSIVEL: v.get("sensivel", i["sensivel"])}
        tags = [t for t in (e.tags or []) if t and t not in meus] + [t for t, x in meus.items() if x]
        with self.arq.mudando():
            e = self._e(id_)
            if any(k in v for k in CAMPOS):
                e.save_history()
                for velho in e.history[:-10]:
                    e.delete_history(velho)
                e.touch(modify=True)
            self._por(e, r, tags)

    def apagar(self, id_):
        """Vai para a lixeira do cofre. Dá para desfazer."""
        with self.arq.mudando() as kp:
            kp.trash_entry(self._e(id_))
        self._apagado = id_

    def desfazer(self):
        if self._apagado:
            id_, self._apagado = self._apagado, None
            with self.arq.mudando() as kp:
                kp.move_entry(self._e(id_), kp.root_group)
            return id_
        return None

    def saude(self):
        """[(item, motivo, nível)] só do que pede cuidado. Tudo é calculado aqui, sem consultar nada na internet."""
        iguais, r = {}, []
        es = [(self._item(e), e.password or "") for e in self._vivos()]
        es = [(i, s) for i, s in es if s]
        for _i, s in es:
            iguais[s] = iguais.get(s, 0) + 1
        for i, s in es:
            n, t = gerador.nivel(gerador.bits(s, i["nome"], i["usuario"], dominio(i["site"])))
            if n == 1:
                r.append((i, "Senha fraca" + (f" e repetida em {iguais[s]} lugares" if iguais[s] > 1 else ""), 1))
            elif iguais[s] > 1:
                r.append((i, f"Senha repetida em {iguais[s]} lugares", 2))
            elif i["site"].lower().startswith("http://"):
                r.append((i, "O site não protege o que você digita", 2))
        return sorted(r, key=lambda x: (x[2], x[0]["nome"].casefold())), len(es)

    def sobre(self, id_):
        """(nível, texto, repetida em quantos outros) da senha de um item."""
        s, i = self.senha(id_), self.item(id_)
        if not s:
            return 0, "", 0
        return *gerador.nivel(gerador.bits(s, i["nome"], i["usuario"], dominio(i["site"]))), sum((e.password or "") == s for e in self._vivos()) - 1

    def importar(self, itens):
        """Pula o que já existe igual. Devolve (novos, repetidos)."""
        def marca(nome, site, usuario, senha, obs):
            return (dominio(site) or nome.casefold(), usuario, senha, "" if senha else obs)
        ja = {marca(e.title or "", e.url or "", e.username or "", e.password or "", e.notes or "") for e in self._vivos()}
        novos = []
        for v in itens:
            m = marca(v.get("nome", ""), v.get("site", ""), v.get("usuario", ""), v.get("senha", ""), v.get("obs", ""))
            if m not in ja:
                ja.add(m)
                novos.append(v)
        if novos:
            self.criar_varios(novos)
        return len(novos), len(itens) - len(novos)

    def sem_protecao(self):
        """O CSV que Chrome, Firefox e Bitwarden sabem ler."""
        b = io.StringIO()
        w = csv.writer(b)
        w.writerow(("name", "url", "username", "password", "note", "totp"))
        for e in self._vivos():
            w.writerow([e.title or "", e.url or "", e.username or "", e.password or "", e.notes or "", e.otp or ""])
        return b.getvalue().encode()


# ---- arquivo de outro gerenciador ----

class PedeSenha(C.ErroCofre):
    pass


_COLUNAS = {"nome": ("name", "title", "nome", "account"), "site": ("url", "login_uri", "website", "web site", "site", "hostname"), "usuario": ("username", "login_username", "user", "login name", "usuário", "usuario"),
            "senha": ("password", "login_password", "senha"), "obs": ("note", "notes", "extra", "observação", "comments"), "codigo": ("totp", "login_totp", "otpauth", "otp", "otp_auth")}


def _arruma(v):
    """Um código que não entendemos vai para a observação: melhor à vista do que perdido."""
    try:
        v["codigo"] = segredo_do_codigo(v.get("codigo"))
    except C.ErroCofre:
        v["obs"], v["codigo"] = (v.get("obs", "") + "\nCódigo de 6 dígitos: " + v["codigo"]).strip(), ""
    v = {k: "".join(c for c in x if C._xml_ok(c)) if isinstance(x, str) else x for k, x in v.items()}
    if not v.get("nome"):
        v["nome"] = dominio(v.get("site")) or v.get("usuario") or "Sem nome"
    return v


def ler_arquivo(caminho, senha=None):
    """KeePass, Bitwarden (JSON ou CSV), Chrome e Firefox (CSV). Devolve a lista para importar()."""
    if os.path.getsize(caminho) > MAX_ARQUIVO:
        raise C.ErroCofre("Esse arquivo é grande demais para ser um cofre de senhas.")
    with open(caminho, "rb") as f:
        b = f.read()
    if b[:4] == b"\x03\xd9\xa2\x9a":
        if senha is None:
            raise PedeSenha("Digite a senha desse arquivo KeePass.")
        try:
            kp = PyKeePass(io.BytesIO(b), password=senha)
        except CredentialsError:
            raise C.SenhaErrada("A senha não abre esse arquivo.") from None
        except Exception:
            raise C.ErroCofre("Esse arquivo KeePass não abriu. Ele pode estar estragado.") from None
        lixo = kp.recyclebin_group
        return [_arruma({"nome": e.title or "", "site": e.url or "", "usuario": e.username or "", "senha": e.password or "", "obs": e.notes or "", "codigo": e.otp or "",
                         "nota": NOTA in (e.tags or []), "favorito": FAVORITO in (e.tags or [])}) for e in kp.entries if lixo is None or e.group.uuid != lixo.uuid]
    try:
        t = b.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            t = b.decode("utf-16") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b.decode("cp1252")
        except UnicodeDecodeError:
            raise C.ErroCofre("Não reconheci esse arquivo.") from None
    if t.lstrip()[:1] == "{":
        try:
            d = json.loads(t)
            if d.get("encrypted"):
                raise C.ErroCofre("Esse arquivo do Bitwarden está protegido. Exporte de novo no formato .json comum.")
            r = []
            for i in d["items"]:
                lo = i.get("login") or {}
                extra = "\n".join(f'{x.get("name")}: {x.get("value")}' for x in i.get("fields") or [] if x.get("value"))
                for k in ("card", "identity", "sshKey"):
                    extra += "".join(f"\n{a}: {c}" for a, c in (i.get(k) or {}).items() if c)
                r.append(_arruma({"nome": i.get("name") or "", "site": next((u.get("uri") for u in lo.get("uris") or [] if u.get("uri")), ""), "usuario": lo.get("username") or "", "senha": lo.get("password") or "",
                                  "codigo": lo.get("totp") or "", "obs": ((i.get("notes") or "") + "\n" + extra).strip(), "favorito": bool(i.get("favorite")), "nota": not lo.get("password") and not lo.get("username")}))
            return r
        except (ValueError, KeyError, TypeError, AttributeError):
            raise C.ErroCofre("Não reconheci esse arquivo.") from None
    try:
        linhas = list(csv.reader(io.StringIO(t, newline=""), strict=True))
    except csv.Error:
        raise C.ErroCofre("Não reconheci esse arquivo.") from None
    topo = [x.strip().casefold() for x in linhas[0]] if linhas else []
    onde = {k: next((topo.index(n) for n in nomes if n in topo), None) for k, nomes in _COLUNAS.items()}
    if onde["senha"] is None or onde["site"] is None and onde["nome"] is None:
        raise C.ErroCofre("Não reconheci esse arquivo. Use a exportação do Chrome, Firefox, Bitwarden ou KeePass.")
    r = []
    for x in linhas[1:]:
        v = {k: x[n] if n is not None and n < len(x) else "" for k, n in onde.items()}
        if any(v.values()):
            v["nota"] = not v["senha"] and not v["usuario"] and not v["site"]
            r.append(_arruma(v))
    return r


def otpauth(nome, segredo):
    return f"otpauth://totp/{quote(nome or 'conta')}?secret={segredo}"


def segredo_puro(otp):
    """O que a pessoa colou, para mostrar de volta ao editar."""
    return (parse_qs(urlsplit(otp).query).get("secret") or [""])[0] if otp else ""
