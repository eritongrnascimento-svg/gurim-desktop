"""O cofre em arquivo. Dois arquivos KeePass (KDBX 4) e a chave, em ~/.local/share/gurim-safe.

  programas.kdbx   o que os programas guardam (logins do navegador, contas)
  pessoal.kdbx     o que a pessoa guarda (senhas, notas, códigos)
  chave.json       o código de recuperação, trancado com a senha da pessoa
  indice.json      só resumos com sal, para saber que um item existe com o cofre fechado
  copias/          versões anteriores dos dois arquivos

A senha mestra dos dois KDBX é o código de recuperação: 160 bits sorteados. Ele é impresso na criação. Com ele o arquivo abre no
Gurim Safe ou em qualquer programa que leia KeePass, mesmo sem a chave.json. A senha da pessoa só tranca esse código, então trocar
a senha não regrava o cofre. Nenhuma criptografia é nossa: Argon2id e ChaCha20-Poly1305 vêm do python3-cryptography, o KDBX do pykeepass.
"""
import base64
import contextlib
import fcntl
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from pykeepass import PyKeePass, create_database
from pykeepass.exceptions import CredentialsError

LETRAS = "ABCDEFGHJKMNPQRSTVWXYZ0123456789"  # 32 sinais, sem I, L, O e U: não se confundem no papel
COPIAS = 10
INTERVALO_COPIA = 3600


class ErroCofre(Exception):
    """Mensagem pronta para a pessoa."""


class SenhaErrada(ErroCofre):
    pass


class Estragado(ErroCofre):
    pass


def pasta():
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "gurim-safe")


def novo_codigo():
    s = "".join(secrets.choice(LETRAS) for _ in range(32))
    return "-".join(s[i:i + 4] for i in range(0, 32, 4))


def limpar_codigo(texto):
    """O código como foi impresso, mesmo digitado com minúsculas, espaços ou O no lugar de zero."""
    s = re.sub(r"[^A-Z0-9]", "", texto.upper()).replace("O", "0").replace("I", "1").replace("L", "1")
    if len(s) != 32 or set(s) - set(LETRAS):
        raise SenhaErrada("Esse código não está completo. São 8 grupos de 4 letras e números.")
    return "-".join(s[i:i + 4] for i in range(0, 32, 4))


def _sincronizar(caminho):
    fd = os.open(caminho, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def gravar(caminho, dados):
    """Troca o arquivo inteiro de uma vez. Se a energia cair, fica o antigo ou o novo, nunca um pedaço."""
    d = os.path.dirname(caminho)
    tmp = f"{caminho}.novo-{os.getpid()}-{secrets.token_hex(4)}"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(dados)
            f.flush()
            os.fsync(f.fileno())
        with open(tmp, "rb") as f:
            if f.read() != dados:
                raise OSError("o disco devolveu dados diferentes")
        os.replace(tmp, caminho)
        _sincronizar(d)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


# ---- a chave ----

def _derivar(senha, sal, c):
    return Argon2id(salt=sal, length=32, iterations=c["t"], lanes=c["p"], memory_cost=c["m"]).derive(senha.encode("utf-8", "surrogateescape"))


def trancar(codigo, senha):
    c = {"v": 1, "t": 4, "p": 4, "m": 131072}
    sal, n = os.urandom(16), os.urandom(12)
    cifrado = ChaCha20Poly1305(_derivar(senha, sal, c)).encrypt(n, codigo.encode(), json.dumps(c, sort_keys=True).encode())
    return json.dumps({**c, "sal": base64.b64encode(sal).decode(), "n": base64.b64encode(n).decode(), "chave": base64.b64encode(cifrado).decode()}).encode()


def destrancar(dados, senha):
    try:
        d = json.loads(dados)
        c = {k: int(d[k]) for k in ("v", "t", "p", "m")}
        if c["v"] != 1 or not (1 <= c["t"] <= 50 and 1 <= c["p"] <= 16 and 8192 <= c["m"] <= 2097152):
            raise ValueError
        sal, n, x = (base64.b64decode(d[k], validate=True) for k in ("sal", "n", "chave"))
    except (ValueError, KeyError, TypeError) as e:
        raise Estragado("O arquivo da chave está estragado. Use o código de recuperação.") from e
    try:
        return ChaCha20Poly1305(_derivar(senha, sal, c)).decrypt(n, x, json.dumps(c, sort_keys=True).encode()).decode()
    except InvalidTag:
        raise SenhaErrada("A senha não confere.") from None


class Chaveiro:
    """A pasta do cofre e a chave dela."""

    def __init__(self, dir_=None):
        self.dir = dir_ or pasta()

    def _c(self, nome):
        return os.path.join(self.dir, nome)

    def existe(self):
        return any(os.path.exists(self._c(n)) for n in ("chave.json", "programas.kdbx", "pessoal.kdbx"))

    def criar(self, senha):
        if self.existe():
            raise ErroCofre("Já existe um cofre nesta conta.")
        if not senha:
            raise ErroCofre("O cofre precisa de uma senha.")
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        os.chmod(self.dir, 0o700)
        codigo = novo_codigo()
        for nome in ("programas", "pessoal"):
            Arquivo(self.dir, nome, codigo, criar=True).fechar()
        gravar(self._c("chave.json"), trancar(codigo, senha))  # por último: sem ela a criação não terminou
        return codigo

    def abrir(self, senha):
        try:
            with open(self._c("chave.json"), "rb") as f:
                dados = f.read(65536)
        except FileNotFoundError:
            raise Estragado("Falta o arquivo da chave. Use o código de recuperação.") from None
        return destrancar(dados, senha)

    def conferir(self, codigo):
        """O código abre mesmo os arquivos desta pasta?"""
        codigo = limpar_codigo(codigo)
        ultimo = None
        for nome in ("programas.kdbx", "pessoal.kdbx"):
            try:
                PyKeePass(self._c(nome), password=codigo)
                return codigo
            except CredentialsError:
                ultimo = SenhaErrada("Esse código não é o deste cofre.")
            except Exception:  # arquivo ausente ou estragado: tenta o outro
                ultimo = ultimo or Estragado("Os arquivos do cofre não abriram.")
        for nome in ("programas", "pessoal"):
            for c in copias(self.dir, nome):
                with contextlib.suppress(Exception):
                    PyKeePass(c, password=codigo)
                    return codigo
        raise ultimo

    def trocar_senha(self, codigo, nova):
        if not nova:
            raise ErroCofre("A senha nova está vazia.")
        gravar(self._c("chave.json"), trancar(self.conferir(codigo), nova))


def copias(dir_, nome):
    p = os.path.join(dir_, "copias")
    try:
        return sorted((os.path.join(p, x) for x in os.listdir(p) if re.fullmatch(re.escape(nome) + r"-\d+\.kdbx", x)), reverse=True)
    except FileNotFoundError:
        return []


def _bytes(kp, memoria=8, voltas=2):
    """O KDBX pronto para gravar, com números sorteados na hora.

    O pykeepass 4.1.1 repete semente, IV e sal em toda gravação, e todo cofre novo nasce com os do modelo dele. Repetir o IV com a mesma
    chave mostra a quem compara duas cópias o que mudou entre elas. Por isso os quatro valores são trocados aqui, sempre."""
    v = kp.kdbx.header.value.dynamic_header
    v.master_seed.data, v.encryption_iv.data = os.urandom(32), os.urandom(16 if v.cipher_id.data != "chacha20" else 12)
    k = v.kdf_parameters.data.dict
    k["S"].value, k["M"].value, k["I"].value = os.urandom(32), memoria * 1024 * 1024, voltas
    kp.kdbx.body.payload.inner_header.protected_stream_key.data = os.urandom(64)
    kp.kdbx.header.pop("data", None)  # sem isto a biblioteca regrava o cabeçalho antigo, byte a byte
    b = io.BytesIO()
    kp.save(b)
    return b.getvalue()


class Arquivo:
    """Um dos dois KDBX, aberto. Quem muda usa `with arq.mudando():` e a gravação ocorre ao sair. Se ela falhar, a memória volta ao que está no disco."""

    def __init__(self, dir_, nome, codigo, criar=False):
        self.dir, self.nome, self.caminho = dir_, nome, os.path.join(dir_, nome + ".kdbx")
        self._codigo, self.recuperado = codigo, None
        self._trava = os.open(os.path.join(dir_, f".{nome}.trava"), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
        try:
            fcntl.flock(self._trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(self._trava)
            self._trava = None
            raise ErroCofre("O cofre já está aberto em outra janela.") from None
        try:
            if criar:
                # A chave já tem 160 bits sorteados: esticar mais só deixaria cada gravação lenta.
                self.kp = create_database(io.BytesIO(), password=codigo)
                self._gravar(copia=False)
            else:
                self._abrir()
        except BaseException:
            self.fechar()
            raise

    def fechar(self):
        if self._trava is not None:
            os.close(self._trava)
            self._trava = None
        self.kp = None

    def _ler(self, caminho):
        with open(caminho, "rb") as f:
            return PyKeePass(io.BytesIO(f.read()), password=self._codigo)

    def _abrir(self):
        try:
            self.kp = self._ler(self.caminho)
            return
        except CredentialsError:
            raise SenhaErrada("A chave não abre este cofre.") from None
        except PermissionError as e:
            raise ErroCofre("Sem permissão para ler o arquivo do cofre.") from e
        except Exception as e:  # ausente, cortado, bytes trocados: vale a cópia mais nova que abrir
            motivo = e
        for c in [self._gemea(), *copias(self.dir, self.nome)]:
            try:
                self.kp = self._ler(c)
            except Exception:
                continue
            if os.path.exists(self.caminho):  # o estragado fica guardado, nunca é apagado
                os.replace(self.caminho, f"{self.caminho}.estragado-{int(time.time())}")
            self.recuperado = os.path.getmtime(c)
            self._gravar(copia=False)
            return
        raise Estragado(f"O arquivo {self.nome}.kdbx não abre e não há cópia boa.") from motivo

    def _copiar(self):
        """Guarda a versão que está no disco: uma por hora no máximo, para muitas gravações seguidas não expulsarem as antigas."""
        if not os.path.exists(self.caminho):
            return
        cs = copias(self.dir, self.nome)
        agora = int(time.time())
        if cs and agora - int(re.search(r"-(\d+)\.kdbx$", cs[0])[1]) < INTERVALO_COPIA:
            return
        os.makedirs(os.path.join(self.dir, "copias"), mode=0o700, exist_ok=True)
        with open(self.caminho, "rb") as f:
            gravar(os.path.join(self.dir, "copias", f"{self.nome}-{agora}.kdbx"), f.read())
        for c in copias(self.dir, self.nome)[COPIAS:]:
            os.unlink(c)

    def _gravar(self, copia=True):
        b = _bytes(self.kp)
        if copia:
            self._copiar()
        gravar(self.caminho, b)
        with contextlib.suppress(OSError):  # o cofre já está salvo; a gêmea é para o disco que estragar só um dos dois
            os.makedirs(os.path.dirname(self._gemea()), mode=0o700, exist_ok=True)
            gravar(self._gemea(), b)

    def _gemea(self):
        """A mesma versão do cofre, em outro arquivo: se um estragar, nada se perde."""
        return os.path.join(self.dir, "copias", self.nome + "-gemea.kdbx")

    @contextlib.contextmanager
    def mudando(self):
        try:
            yield self.kp
            self._gravar()
        except BaseException as e:
            self.kp = self._ler(self.caminho)
            if isinstance(e, OSError):
                raise ErroCofre("Não consegui gravar no disco. Nada mudou no cofre.") from e
            raise

    def voltar(self, copia):
        """Põe uma cópia no lugar. A versão de agora vira cópia também, mesmo que a última tenha menos de uma hora."""
        novo = self._ler(copia)
        with open(self.caminho, "rb") as f:
            agora = f.read()
        os.makedirs(os.path.join(self.dir, "copias"), mode=0o700, exist_ok=True)
        t = int(time.time())
        while os.path.exists(c := os.path.join(self.dir, "copias", f"{self.nome}-{t}.kdbx")):
            t += 1
        antes = self.kp
        try:
            gravar(c, agora)
            self.kp = novo
            self._gravar(copia=False)
        except OSError as e:
            self.kp = antes
            raise ErroCofre("Não consegui gravar no disco. Nada mudou no cofre.") from e

    def exportar(self, senha):
        """Uma cópia protegida por senha escolhida, para levar em pendrive e abrir no KeePassXC."""
        if len(senha) < 8:
            raise ErroCofre("Use uma senha de pelo menos 8 letras para a cópia.")
        kp = PyKeePass(io.BytesIO(_bytes(self.kp)), password=self._codigo)
        kp.password = senha
        s = _bytes(kp, 64, 14)  # aqui a senha é da pessoa: precisa ser esticada
        PyKeePass(io.BytesIO(s), password=senha)
        return s


# ---- itens dos programas ----

CAMPO = "gurim"


def _xml_ok(t):
    return all(c in "\t\n" or "\x20" <= c <= "\ud7ff" or "\ue000" <= c <= "\ufffd" or c >= "\U00010000" for c in t)


class Itens:
    """O programas.kdbx visto como itens: rótulo, atributos e segredo em bytes, exatos."""

    def __init__(self, arquivo):
        self.arq = arquivo
        self._carregar()

    def _carregar(self):
        self.itens = {}
        for e in self.arq.kp.entries or []:
            if e.group is not None and self.arq.kp.recyclebin_group is not None and e.group.uuid == self.arq.kp.recyclebin_group.uuid:
                continue
            try:
                m = json.loads(e.get_custom_property(CAMPO) or "{}")
            except ValueError:
                m = {}
            id_ = e.uuid.hex
            self.itens[id_] = {"rotulo": m.get("rotulo", e.title or ""), "atributos": m.get("atributos", {}), "tipo": m.get("tipo", "text/plain"),
                               "b64": bool(m.get("b64")), "dono": m.get("dono"), "permitidos": m.get("permitidos", []), "negados": m.get("negados", []),
                               "criado": int(m.get("criado", 0)), "mudou": int(m.get("mudou", 0)), "origem": m.get("origem")}

    def _entrada(self, id_):
        import uuid
        e = self.arq.kp.find_entries(uuid=uuid.UUID(hex=id_), first=True)
        if e is None:
            raise KeyError(id_)
        return e

    def segredo(self, id_):
        e = self._entrada(id_)
        s = e.password or ""
        return base64.b64decode(s) if self.itens[id_]["b64"] else s.encode("utf-8")

    def buscar(self, atributos):
        """O mais novo primeiro, como o Chaveiro do GNOME: quem pede um só leva o que valia lá."""
        r = [i for i, v in self.itens.items() if all(v["atributos"].get(k) == x for k, x in atributos.items())]
        return sorted(r, key=lambda i: -self.itens[i]["mudou"])

    @contextlib.contextmanager
    def _mudando(self):
        try:
            with self.arq.mudando() as kp:
                yield kp
        except BaseException:
            self._carregar()
            raise

    @staticmethod
    def _preparar(segredo):
        try:
            t = segredo.decode("utf-8")
            if _xml_ok(t) and "\r" not in t and t == t.strip():
                return t, False
        except UnicodeDecodeError:
            pass
        return base64.b64encode(segredo).decode(), True

    def _escrever(self, e, v):
        e.title = v["rotulo"] if _xml_ok(v["rotulo"]) else "?"
        e.username = v["atributos"].get("user", "") if _xml_ok(v["atributos"].get("user", "")) else ""
        e.set_custom_property(CAMPO, json.dumps(v), protect=True)

    def criar(self, rotulo, atributos, segredo, tipo="text/plain", dono=None, criado=None, mudou=None, origem=None):
        return self.criar_varios([(rotulo, atributos, segredo, tipo, dono, criado, mudou, origem)])[0]

    def criar_varios(self, lista):
        """Tudo em uma gravação só: ou entram todos, ou nenhum."""
        ids = []
        agora = int(time.time())
        with self._mudando() as kp:
            for rotulo, atributos, segredo, tipo, dono, criado, mudou, origem in lista:
                t, b64 = self._preparar(segredo)
                v = {"rotulo": rotulo, "atributos": dict(atributos), "tipo": tipo, "b64": b64, "dono": dono, "permitidos": [], "negados": [],
                     "criado": criado or agora, "mudou": mudou or agora, "origem": origem}
                e = kp.add_entry(kp.root_group, "novo", "", t, force_creation=True)
                self._escrever(e, v)
                self.itens[e.uuid.hex] = v
                ids.append(e.uuid.hex)
        return ids

    def mudar(self, id_, segredo=None, **campos):
        with self._mudando():
            e, v = self._entrada(id_), dict(self.itens[id_])
            v.update(campos)
            if segredo is not None:
                e.password, v["b64"] = self._preparar(segredo)
            if segredo is not None or "atributos" in campos or "rotulo" in campos:
                v["mudou"] = int(time.time())
            self._escrever(e, v)
            self.itens[id_] = v

    def apagar(self, ids):
        with self._mudando() as kp:
            for i in ids:
                kp.delete_entry(self._entrada(i))
                del self.itens[i]


# ---- índice para o cofre fechado ----

def _resumo(sal, k, v):
    return hmac.new(sal, k.encode("utf-8", "surrogatepass") + b"\0" + v.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()


def gravar_indice(dir_, itens):
    """Sem isto, um programa que procura a chave com o cofre fechado ouve "não existe", cria outra e a pessoa sai de todas as contas."""
    sal = os.urandom(32)
    gravar(os.path.join(dir_, "indice.json"), json.dumps({"sal": sal.hex(), "itens": {i: sorted(_resumo(sal, k, x) for k, x in v["atributos"].items()) for i, v in itens.items()}}).encode())


def buscar_indice(dir_, atributos):
    """Itens que existem com esses atributos. None: não dá para saber."""
    try:
        with open(os.path.join(dir_, "indice.json"), "rb") as f:
            d = json.load(f)
        sal = bytes.fromhex(d["sal"])
        pedidos = {_resumo(sal, k, v) for k, v in atributos.items()}
        return [i for i, r in d["itens"].items() if pedidos <= set(r)]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
