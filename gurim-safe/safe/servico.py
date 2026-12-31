"""O serviço: guarda o que os programas pedem e responde nas línguas que eles já usam.

  org.freedesktop.secrets                     libsecret: Chrome, Electron, VS Code, Evolution
  org.kde.kwalletd6 / kwalletd5               a carteira do KDE, para quem só conhece ela
  org.freedesktop.impl.portal.desktop.kwallet   a chave de cada Flatpak, pelo portal. É o nome que a sessão já usa

A janela, o login e os avisos falam com ele por um socket em $XDG_RUNTIME_DIR/gurim-safe/porta, nunca pelo D-Bus, onde outro programa
da mesma conta pode escutar. As senhas da pessoa (pessoal.kdbx) não passam por aqui.

Regra que não pode ser quebrada: com o cofre fechado, nunca responder que um item não existe se ele existir. Um navegador que ouve isso
cria outra chave e a pessoa sai de todas as contas.
"""
import base64
import ctypes
import fcntl
import hashlib
import hmac
import json
import os
import resource
import signal
import socket
import subprocess
import sys
import time

from cryptography.hazmat.primitives import hashes, padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from gi.repository import Gio, GLib

from . import ajustes as A
from . import cofre as C
from . import quem as Q
from . import sessao as X

RAIZ = "/org/freedesktop/secrets"
COL = RAIZ + "/collection/gurim"
COLS = (COL, RAIZ + "/aliases/default", RAIZ + "/collection/login")
S = "org.freedesktop.Secret."
ESPERA_NEGADO = 30
ACOMPANHAR = int(os.environ.get("GURIM_SAFE_ACOMPANHAR", 60))
PORTAL = os.environ.get("GURIM_SAFE_PORTAL", "/usr/libexec/xdg-desktop-portal")
PRIMO = int("FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DDEF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7EDEE386BFB5A899FA5AE9F24117C4B1FE649286651ECE65381FFFFFFFFFFFFFFFF", 16)

XML = """<node>
<interface name="org.freedesktop.Secret.Service">
 <method name="OpenSession"><arg type="s" direction="in"/><arg type="v" direction="in"/><arg type="v" direction="out"/><arg type="o" direction="out"/></method>
 <method name="CreateCollection"><arg type="a{sv}" direction="in"/><arg type="s" direction="in"/><arg type="o" direction="out"/><arg type="o" direction="out"/></method>
 <method name="SearchItems"><arg type="a{ss}" direction="in"/><arg type="ao" direction="out"/><arg type="ao" direction="out"/></method>
 <method name="Unlock"><arg type="ao" direction="in"/><arg type="ao" direction="out"/><arg type="o" direction="out"/></method>
 <method name="Lock"><arg type="ao" direction="in"/><arg type="ao" direction="out"/><arg type="o" direction="out"/></method>
 <method name="GetSecrets"><arg type="ao" direction="in"/><arg type="o" direction="in"/><arg type="a{o(oayays)}" direction="out"/></method>
 <method name="ReadAlias"><arg type="s" direction="in"/><arg type="o" direction="out"/></method>
 <method name="SetAlias"><arg type="s" direction="in"/><arg type="o" direction="in"/></method>
 <property name="Collections" type="ao" access="read"/>
 <signal name="CollectionCreated"><arg type="o"/></signal><signal name="CollectionDeleted"><arg type="o"/></signal><signal name="CollectionChanged"><arg type="o"/></signal>
</interface>
<interface name="org.freedesktop.Secret.Collection">
 <method name="Delete"><arg type="o" direction="out"/></method>
 <method name="SearchItems"><arg type="a{ss}" direction="in"/><arg type="ao" direction="out"/></method>
 <method name="CreateItem"><arg type="a{sv}" direction="in"/><arg type="(oayays)" direction="in"/><arg type="b" direction="in"/><arg type="o" direction="out"/><arg type="o" direction="out"/></method>
 <property name="Items" type="ao" access="read"/><property name="Label" type="s" access="readwrite"/><property name="Locked" type="b" access="read"/>
 <property name="Created" type="t" access="read"/><property name="Modified" type="t" access="read"/>
 <signal name="ItemCreated"><arg type="o"/></signal><signal name="ItemDeleted"><arg type="o"/></signal><signal name="ItemChanged"><arg type="o"/></signal>
</interface>
<interface name="org.freedesktop.Secret.Item">
 <method name="Delete"><arg type="o" direction="out"/></method>
 <method name="GetSecret"><arg type="o" direction="in"/><arg type="(oayays)" direction="out"/></method>
 <method name="SetSecret"><arg type="(oayays)" direction="in"/></method>
 <property name="Locked" type="b" access="read"/><property name="Attributes" type="a{ss}" access="readwrite"/><property name="Label" type="s" access="readwrite"/>
 <property name="Created" type="t" access="read"/><property name="Modified" type="t" access="read"/>
</interface>
<interface name="org.freedesktop.Secret.Session"><method name="Close"/></interface>
<interface name="org.freedesktop.Secret.Prompt">
 <method name="Prompt"><arg type="s" direction="in"/></method><method name="Dismiss"/>
 <signal name="Completed"><arg type="b"/><arg type="v"/></signal>
</interface>
<interface name="org.freedesktop.impl.portal.Secret">
 <method name="RetrieveSecret"><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="h" direction="in"/><arg type="a{sv}" direction="in"/><arg type="u" direction="out"/><arg type="a{sv}" direction="out"/></method>
 <property name="version" type="u" access="read"/>
</interface>
</node>"""
IF = {i.name: i for i in Gio.DBusNodeInfo.new_for_xml(XML).interfaces}


class Erro(Exception):
    def __init__(self, nome, texto):
        super().__init__(texto)
        self.nome = nome


FECHADO = ("org.freedesktop.Secret.Error.IsLocked", "O cofre está fechado.")
SEM_SESSAO = ("org.freedesktop.Secret.Error.NoSession", "Sessão desconhecida.")
SEM_ITEM = ("org.freedesktop.Secret.Error.NoSuchObject", "Esse item não existe.")
NEGADO = ("org.freedesktop.DBus.Error.AccessDenied", "O acesso não foi permitido.")


VELHO = " (versão mais antiga)"


def diz(*a):
    print("gurim-safe:", *a, file=sys.stderr, flush=True)


def blindar():
    """Outro programa da mesma conta não lê a memória deste, e uma queda não deixa as senhas num arquivo."""
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    ctypes.CDLL(None, use_errno=True).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE


class Servico:
    def __init__(self, dir_=None, kwallet=True, nomes=None, janela=None):
        self.ch = C.Chaveiro(dir_)
        self.kwallet = kwallet
        # antes da troca, ou fora do Gurim Desktop, o cofre antigo continua atendendo os programas
        self.com_nomes = A.situacao(self.ch.dir)["ativo"] and X.no_gurim() if nomes is None else nomes
        self.janela = janela or [os.environ.get("GURIM_SAFE_JANELA", "/usr/bin/gurim-safe")]
        self.itens = None
        self._codigo = None
        self.sessoes, self.objetos, self.avisos = {}, {}, {}
        self.n = 0
        self.esperando_abrir, self._abrindo, self._negou_abrir = [], None, 0.0
        self.perguntas, self.uma_vez, self.negou = {}, set(), {}
        self.vigiados = {}
        self._acomp = None
        self.laco = GLib.MainLoop()
        self.saida = 0

    # ---- vida ----
    def rodar(self):
        os.umask(0o077)
        d = os.path.join(os.environ["XDG_RUNTIME_DIR"], "gurim-safe")
        os.makedirs(d, mode=0o700, exist_ok=True)
        self.unico = open(os.path.join(d, "unico"), "w")
        try:  # antes de tocar na porta: uma segunda cópia não pode calar a primeira
            fcntl.flock(self.unico, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            diz("já está rodando")
            return 3
        self.con = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        for c in (RAIZ,):
            self._registrar(c, S + "Service")
        for c in COLS:
            self._registrar(c, S + "Collection")
        self._registrar("/org/freedesktop/portal/desktop", "org.freedesktop.impl.portal.Secret")
        self._porta()
        self._do_login()
        self._refazer_itens()
        if self.kwallet:
            from . import kwallet
            self.kw = kwallet.Carteira(self)
        if self.com_nomes:
            self._assumir()
        else:
            X.soltar(self.con)
        if self.saida:
            return self.saida
        self._ter_nome("cloud.gurimos.Safe")  # por último: é ele que diz ao sistema que está tudo pronto
        for s in (signal.SIGTERM, signal.SIGINT):
            GLib.unix_signal_add(GLib.PRIORITY_HIGH, s, self._sair)
        GLib.timeout_add_seconds(ACOMPANHAR, lambda: self._acompanhar() or True)
        self.con.connect("closed", lambda *_: self.laco.quit())
        self.laco.run()
        self.fechar()
        return self.saida

    def _sair(self):
        if not self._acompanhar(self.laco.quit):
            self.laco.quit()
        GLib.timeout_add_seconds(15, self.laco.quit)
        return True

    def _acompanhar(self, depois=lambda: None):
        """Escolhido, mas ainda sem atender (até a próxima entrada, ou no Plasma): o que os programas mudarem no cofre antigo vem para cá.
        Outro processo faz isso, conversando com este pela porta. Devolve True se ficou alguém trabalhando."""
        s = A.situacao(self.ch.dir)
        if self.com_nomes or self.itens is None or not s["ativo"] or not s["origens"]:
            return False
        if self._acomp is None:
            self._acomp = []
            try:
                p = Gio.Subprocess.new([sys.executable, "-I", sys.argv[0], "--acompanhar"], Gio.SubprocessFlags.STDIN_PIPE)
            except GLib.Error as e:
                diz("não consegui acompanhar o cofre antigo:", e.message)
                self._acomp = None
                return False

            def fim(_p, _r):
                fila, self._acomp = self._acomp, None
                for f in fila:
                    f()
            p.communicate_utf8_async(json.dumps({"codigo": self._codigo, "origens": s["origens"]}), None, fim)
        self._acomp.append(depois)
        return True

    def _ter_nome(self, n):
        Gio.bus_own_name_on_connection(self.con, n, Gio.BusNameOwnerFlags.DO_NOT_QUEUE, None, self._sem_nome)

    def _assumir(self):
        X.desviar(self.con)  # antes de encerrar os antigos: um pedido nesse meio tempo espera por nós, não acorda o cofre antigo
        if not X.encerrar_antigos():
            X.soltar(self.con)
            raise C.ErroCofre("O cofre antigo não saiu do lugar.")
        for n in X.NOMES:
            if self.kwallet or "kwalletd" not in n:
                self._ter_nome(n)

    def _sem_nome(self, _c, nome):
        if self.con.is_closed():  # fim da sessão: não foi outro programa
            return self.laco.quit()
        diz(f"outro programa já atende {nome}")
        if nome in ("cloud.gurimos.Safe", "org.freedesktop.secrets"):  # metade em cada cofre seria pior do que não abrir
            self.saida = 3
            self.laco.quit()

    def abrir(self, codigo):
        if self.itens is not None:
            if not hmac.compare_digest(codigo.encode(), self._codigo.encode()):
                raise C.SenhaErrada("A chave não confere.")
            return
        arq = C.Arquivo(self.ch.dir, "programas", codigo)
        try:
            self.itens = C.Itens(arq)
        except BaseException:
            arq.fechar()
            raise
        self._codigo = codigo
        if arq.recuperado:
            diz("o arquivo estava estragado e voltou da cópia de", time.strftime("%d/%m/%Y %H:%M", time.localtime(arq.recuperado)))
        self._indice()
        self._refazer_itens()
        self._mudou_trava()
        self._soltar_espera(True)

    def fechar(self):
        if self.itens is not None:
            self.itens.arq.fechar()
        self.itens = self._codigo = None
        self.uma_vez.clear()
        self._refazer_itens()
        self._mudou_trava()

    def _mudou_trava(self):
        for c in COLS:
            self._prop_mudou(c, S + "Collection", {"Locked": GLib.Variant("b", self.itens is None)})

    def _indice(self):
        try:
            C.gravar_indice(self.ch.dir, self.itens.itens)
        except OSError as e:
            diz("não consegui gravar o índice:", e)
            try:  # um índice velho mentiria com o cofre fechado; sem ele o serviço espera a pessoa abrir
                os.unlink(os.path.join(self.ch.dir, "indice.json"))
            except OSError:
                pass

    def _do_login(self):
        """A chave que a tela de login deixou, já destrancada com a senha da entrada. Lê uma vez e apaga."""
        p = os.environ.get("GURIM_SAFE_ENTRADA", f"/run/gurim-safe/{os.getuid()}/chave")
        try:
            fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError:
            return
        try:
            with os.fdopen(fd) as f:
                codigo = f.read(200).strip()
            self.abrir(codigo)
        except (C.ErroCofre, OSError) as e:
            diz("a chave do login não abriu o cofre:", e)
        finally:
            try:
                os.unlink(p)
            except OSError:
                pass

    # ---- objetos no D-Bus ----
    def _registrar(self, caminho, iface):
        self.objetos[caminho] = self.con.register_object(caminho, IF[iface], self._chamada, self._ler, self._gravar_prop)

    def _tirar(self, caminho):
        r = self.objetos.pop(caminho, None)
        if r:
            self.con.unregister_object(r)

    def _refazer_itens(self):
        if not hasattr(self, "con"):
            return
        for c in [c for c in self.objetos if c.startswith(COL + "/")]:
            self._tirar(c)
        for i in self._ids():
            self._registrar(f"{COL}/{i}", S + "Item")

    def _ids(self):
        if self.itens is not None:
            return list(self.itens.itens)
        return C.buscar_indice(self.ch.dir, {}) or []

    def _sinal(self, caminho, iface, nome, v):
        self.con.emit_signal(None, caminho, iface, nome, v)

    def _prop_mudou(self, caminho, iface, props):
        self._sinal(caminho, "org.freedesktop.DBus.Properties", "PropertiesChanged", GLib.Variant("(sa{sv}as)", (iface, props, [])))

    def _novo(self, prefixo):
        self.n += 1
        return f"{RAIZ}/{prefixo}{self.n}"

    # ---- quem pede ----
    def quem(self, remetente):
        try:
            pid = self.con.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "GetConnectionUnixProcessID",
                                     GLib.Variant("(s)", (remetente,)), None, 0, 2000, None).unpack()[0]
        except GLib.Error:
            return "desconhecido"
        return Q.identificar(pid)

    def _vigiar(self, remetente):
        """Quando o programa sai do barramento, some a sessão dele e o que valia só desta vez."""
        if remetente not in self.vigiados:
            self.vigiados[remetente] = Gio.bus_watch_name_on_connection(self.con, remetente, Gio.BusNameWatcherFlags.NONE, None, self._saiu)

    def _saiu(self, _c, remetente):
        w = self.vigiados.pop(remetente, None)
        if w:
            Gio.bus_unwatch_name(w)
        for c in [c for c, s in self.sessoes.items() if s["de"] == remetente]:
            del self.sessoes[c]
            self._tirar(c)
        for c in [c for c, a in self.avisos.items() if a == remetente]:
            del self.avisos[c]
            self._tirar(c)
        self.uma_vez = {x for x in self.uma_vez if x[0] != remetente}
        self.negou = {k: v for k, v in self.negou.items() if k[0] != remetente}

    # ---- pedidos à pessoa ----
    def pedir_abrir(self, feito):
        """feito(True) quando o cofre abrir, feito(False) se a pessoa desistir."""
        if self.itens is not None:
            return feito(True)
        if time.monotonic() - self._negou_abrir < ESPERA_NEGADO and self._negou_abrir:
            return feito(False)
        self.esperando_abrir.append(feito)
        if self._abrindo is None:
            self._abrindo = self._janela(["--abrir"], None, self._fim_abrir)
            if self._abrindo is None:
                self._soltar_espera(False)

    def _fim_abrir(self, _saida):
        self._abrindo = None
        if self.itens is None:
            self._negou_abrir = time.monotonic()
            self._soltar_espera(False)

    def _soltar_espera(self, ok):
        fila, self.esperando_abrir = self.esperando_abrir, []
        for f in fila:
            try:
                f(ok)
            except Exception as e:  # um pedido com defeito não segura os outros
                diz("pedido interrompido:", repr(e))

    def _janela(self, args, entrada, fim):
        """Abre a janela à parte. Se ela cair ou não existir, a resposta é não."""
        try:
            p = Gio.Subprocess.new(self.janela + args, Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE)
        except GLib.Error as e:
            diz("a janela não abriu:", e.message)
            return None

        def pronto(p, r):
            try:
                _, s, _ = p.communicate_utf8_finish(r)
            except GLib.Error:
                s = None
            fim((s or "").strip() if p.get_if_exited() and p.get_exit_status() == 0 else "")
        p.communicate_utf8_async(json.dumps(entrada) if entrada else None, None, pronto)
        return p

    def pode(self, id_, remetente, feito):
        """O programa pode ver ou mudar este item? O dono pode sempre. Item trazido de outro cofre não tem dono: fica com o primeiro que usar."""
        v = self.itens.itens.get(id_)
        if v is None:
            return feito(False)
        q = self.quem(remetente)
        if q in v["negados"]:
            return feito(False)
        if v["dono"] == q or q in v["permitidos"] or (remetente, id_) in self.uma_vez:
            return feito(True)
        if v["dono"] is None and q != "desconhecido":
            try:
                self.itens.mudar(id_, dono=q)
            except C.ErroCofre as e:
                diz(e)
            return feito(True)
        k = (remetente, id_)
        if k in self.negou:
            return feito(False)
        if k in self.perguntas:
            return self.perguntas[k].append(feito)
        self.perguntas[k] = [feito]
        self._vigiar(remetente)

        def resposta(r):
            ok = r in ("sempre", "vez")
            try:
                atual = self.itens and self.itens.itens.get(id_)
                if atual is None:
                    ok = False
                elif r == "sempre":
                    self.itens.mudar(id_, permitidos=sorted({*atual["permitidos"], q}))
                elif r == "nunca":
                    self.itens.mudar(id_, negados=sorted({*atual["negados"], q}))
            except C.ErroCofre as e:
                diz(e)
            if r == "vez" and ok:
                self.uma_vez.add(k)
            elif not ok:
                self.negou[k] = True
            for f in self.perguntas.pop(k, []):
                f(ok)
        if self._janela(["--pedido"], {"quem": q, "sistema": Q.do_sistema(q), "item": v["rotulo"], "dono": v["dono"]}, resposta) is None:
            resposta("")

    # ---- segredo em trânsito ----
    def _sessao(self, caminho, remetente):
        s = self.sessoes.get(caminho)
        if s is None or s["de"] != remetente:
            raise Erro(*SEM_SESSAO)
        return s

    def _cifrar(self, caminho, s, segredo, tipo):
        if s["chave"] is None:
            return (caminho, b"", segredo, tipo)
        iv = os.urandom(16)
        p = padding.PKCS7(128).padder()
        c = Cipher(algorithms.AES(s["chave"]), modes.CBC(iv)).encryptor()
        return (caminho, iv, c.update(p.update(segredo) + p.finalize()) + c.finalize(), tipo)

    def _decifrar(self, seg, remetente):
        caminho, iv, dados, tipo = seg
        s = self._sessao(caminho, remetente)
        iv, dados = bytes(iv), bytes(dados)
        if s["chave"] is None:
            return dados, tipo
        try:
            c = Cipher(algorithms.AES(s["chave"]), modes.CBC(iv)).decryptor()
            p = padding.PKCS7(128).unpadder()
            return p.update(c.update(dados) + c.finalize()) + p.finalize(), tipo
        except ValueError:
            raise Erro("org.freedesktop.DBus.Error.InvalidArgs", "O segredo não chegou inteiro.") from None

    # ---- chamadas ----
    def _chamada(self, _con, de, caminho, iface, metodo, args, inv):
        try:
            r = getattr(self, f"_{iface.rsplit('.', 1)[1].lower()}_{metodo}")(inv, de, caminho, *args.unpack())
            if r is not NotImplemented:
                inv.return_value(r)
        except Erro as e:
            inv.return_dbus_error(e.nome, str(e))
        except C.ErroCofre as e:
            inv.return_dbus_error("org.freedesktop.DBus.Error.Failed", str(e))
        except Exception as e:
            diz("defeito em", metodo, repr(e))
            inv.return_dbus_error("org.freedesktop.DBus.Error.Failed", "O Gurim Safe não conseguiu atender.")

    def _id(self, caminho):
        i = caminho.rsplit("/", 1)[1]
        if self.itens is None:
            raise Erro(*FECHADO)
        if i not in self.itens.itens:
            raise Erro(*SEM_ITEM)
        return i

    def _service_OpenSession(self, _inv, de, _c, alg, entrada):
        if alg == "plain":
            chave, saida = None, GLib.Variant("s", "")
        elif alg == "dh-ietf1024-sha256-aes128-cbc-pkcs7":
            y = int.from_bytes(bytes(entrada), "big")
            if not 1 < y < PRIMO - 1:
                raise Erro("org.freedesktop.DBus.Error.InvalidArgs", "Chave pública inválida.")
            x = int.from_bytes(os.urandom(128), "big") % (PRIMO - 3) + 2
            comum = pow(y, x, PRIMO).to_bytes(128, "big")
            chave = HKDF(hashes.SHA256(), 16, None, b"").derive(comum)
            saida = GLib.Variant("ay", pow(2, x, PRIMO).to_bytes(128, "big"))
        else:
            raise Erro("org.freedesktop.DBus.Error.NotSupported", "Forma de sessão desconhecida.")
        c = self._novo("session/s")
        self.sessoes[c] = {"de": de, "chave": chave}
        self._registrar(c, S + "Session")
        self._vigiar(de)
        return GLib.Variant("(vo)", (saida, c))

    def _session_Close(self, _inv, de, c):
        self._sessao(c, de)
        del self.sessoes[c]
        self._tirar(c)

    def _service_CreateCollection(self, _inv, _de, _c, _props, _alias):
        return GLib.Variant("(oo)", (COL, "/"))  # só existe uma: quem pede outra recebe esta

    def _buscar(self, inv, atributos, responder):
        if self.itens is None:
            ids = C.buscar_indice(self.ch.dir, atributos)
            if ids is None:  # sem índice não dá para dizer que não existe
                def depois(ok):
                    if ok:
                        responder(self.itens.buscar(atributos), [])
                    else:
                        inv.return_dbus_error(*FECHADO)
                self.pedir_abrir(depois)
            else:
                responder([], ids)
        else:
            responder(self.itens.buscar(atributos), [])
        return NotImplemented

    def _service_SearchItems(self, inv, _de, _c, atributos):
        return self._buscar(inv, atributos, lambda a, f: inv.return_value(GLib.Variant("(aoao)", ([f"{COL}/{i}" for i in a], [f"{COL}/{i}" for i in f]))))

    def _collection_SearchItems(self, inv, _de, _c, atributos):
        return self._buscar(inv, atributos, lambda a, f: inv.return_value(GLib.Variant("(ao)", ([f"{COL}/{i}" for i in a + f],))))

    def _aviso(self, de):
        c = self._novo("prompt/p")
        self.avisos[c] = de
        self._registrar(c, S + "Prompt")
        self._vigiar(de)
        return c

    def _service_Unlock(self, _inv, de, _c, objetos):
        if self.itens is not None:
            return GLib.Variant("(aoo)", (objetos, "/"))
        c = self._aviso(de)
        self.objetos_do_aviso = getattr(self, "objetos_do_aviso", {})
        self.objetos_do_aviso[c] = objetos
        return GLib.Variant("(aoo)", ([], c))

    def _prompt_Prompt(self, _inv, de, c, _janela):
        if self.avisos.get(c) != de:
            raise Erro(*SEM_ITEM)

        def feito(ok):
            if c not in self.avisos:
                return
            del self.avisos[c]
            objs = self.objetos_do_aviso.pop(c, [])
            self.con.emit_signal(de, c, S + "Prompt", "Completed", GLib.Variant("(bv)", (not ok, GLib.Variant("ao", objs if ok else []))))
            self._tirar(c)
        GLib.idle_add(lambda: self.pedir_abrir(feito) and False)

    def _prompt_Dismiss(self, _inv, de, c):
        if self.avisos.pop(c, None) == de:
            self.con.emit_signal(de, c, S + "Prompt", "Completed", GLib.Variant("(bv)", (True, GLib.Variant("ao", []))))
            GLib.idle_add(lambda: self._tirar(c) and False)

    def _service_Lock(self, _inv, _de, _c, _objetos):
        return GLib.Variant("(aoo)", ([], "/"))  # um programa não fecha o cofre dos outros

    def _service_ReadAlias(self, _inv, _de, _c, nome):
        return GLib.Variant("(o)", (COL if nome in ("default", "login", "session") else "/",))

    def _service_SetAlias(self, *_):
        return None

    def _service_GetSecrets(self, inv, de, _c, caminhos, sessao):
        s = self._sessao(sessao, de)
        if self.itens is None:
            raise Erro(*FECHADO)
        ids = [i for i in dict.fromkeys(c.rsplit("/", 1)[1] for c in caminhos) if i in self.itens.itens]
        falta, r = [len(ids)], {}

        def um(i, ok):
            if ok and self.itens is not None and i in self.itens.itens:
                r[f"{COL}/{i}"] = self._cifrar(sessao, s, self.itens.segredo(i), self.itens.itens[i]["tipo"])
            falta[0] -= 1
            if falta[0] == 0:
                inv.return_value(GLib.Variant("(a{o(oayays)})", (r,)))
        if not ids:
            return GLib.Variant("(a{o(oayays)})", ({},))
        for i in ids:
            self.pode(i, de, lambda ok, i=i: um(i, ok))
        return NotImplemented

    def _collection_Delete(self, *_):
        raise Erro("org.freedesktop.DBus.Error.AccessDenied", "Só a pessoa apaga o cofre, pela janela do Gurim Safe.")

    def guardar(self, rotulo, atributos, segredo, tipo, dono, trocar_id=None):
        """Grava e só então responde. Devolve o id."""
        if trocar_id:
            self.itens.mudar(trocar_id, segredo=segredo, rotulo=rotulo, tipo=tipo, atributos=atributos)
            i, sinal = trocar_id, "ItemChanged"
        else:
            novo = dono != "desconhecido" and not any(v["dono"] == dono for v in self.itens.itens.values())
            i, sinal = self.itens.criar(rotulo, atributos, segredo, tipo, dono), "ItemCreated"
            if novo:
                self._avisar(dono)
            self._registrar(f"{COL}/{i}", S + "Item")
        self._indice()
        self._sinal(COL, S + "Collection", sinal, GLib.Variant("(o)", (f"{COL}/{i}",)))
        return i

    def _avisar(self, dono):
        """Um programa novo começou a usar o cofre."""
        if A.ler()["avisar"]:
            self.con.call("org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "Notify", GLib.Variant("(susssasa{sv}i)", (
                "Gurim Safe", 0, "gurim-safe", "Um programa novo usou o cofre", f"{Q.nome(dono)} guardou a primeira senha. Ele só enxerga o que é dele.", [], {}, 8000)), None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, lambda c, r: None)

    def _collection_CreateItem(self, inv, de, _c, props, seg, trocar):
        if self.itens is None:
            raise Erro(*FECHADO)
        segredo, tipo = self._decifrar(seg, de)
        atributos, rotulo = props.get(S + "Item.Attributes", {}), props.get(S + "Item.Label", "")
        igual = [i for i in self.itens.buscar(atributos) if self.itens.itens[i]["atributos"] == atributos] if trocar else []

        def feito(ok):
            try:
                if not ok or self.itens is None:
                    return inv.return_dbus_error(*(NEGADO if self.itens is not None else FECHADO))
                i = self.guardar(rotulo, atributos, segredo, tipo, self.quem(de), igual[0] if igual and igual[0] in self.itens.itens else None)
                inv.return_value(GLib.Variant("(oo)", (f"{COL}/{i}", "/")))
            except C.ErroCofre as e:
                inv.return_dbus_error("org.freedesktop.DBus.Error.Failed", str(e))
        if igual:
            self.pode(igual[0], de, feito)
        else:
            feito(True)
        return NotImplemented

    def apagar(self, i):
        self.itens.apagar([i])
        self._indice()
        self._tirar(f"{COL}/{i}")
        self._sinal(COL, S + "Collection", "ItemDeleted", GLib.Variant("(o)", (f"{COL}/{i}",)))

    def _com_item(self, inv, de, caminho, acao):
        i = self._id(caminho)

        def feito(ok):
            try:
                if not ok or self.itens is None:
                    return inv.return_dbus_error(*NEGADO)
                inv.return_value(acao(i))
            except Erro as e:
                inv.return_dbus_error(e.nome, str(e))
            except (C.ErroCofre, KeyError) as e:
                inv.return_dbus_error("org.freedesktop.DBus.Error.Failed", str(e))
        self.pode(i, de, feito)
        return NotImplemented

    def _item_Delete(self, inv, de, c):
        def acao(i):
            self.apagar(i)
            return GLib.Variant("(o)", ("/",))
        return self._com_item(inv, de, c, acao)

    def _item_GetSecret(self, inv, de, c, sessao):
        s = self._sessao(sessao, de)
        return self._com_item(inv, de, c, lambda i: GLib.Variant("((oayays))", (self._cifrar(sessao, s, self.itens.segredo(i), self.itens.itens[i]["tipo"]),)))

    def _item_SetSecret(self, inv, de, c, seg):
        segredo, tipo = self._decifrar(seg, de)

        def acao(i):
            v = self.itens.itens[i]
            self.guardar(v["rotulo"], v["atributos"], segredo, tipo, None, i)
        return self._com_item(inv, de, c, acao)

    # ---- propriedades ----
    def _ler(self, _con, _de, caminho, iface, prop):
        if iface == S + "Service":
            return GLib.Variant("ao", [COL])
        if iface.endswith("portal.Secret"):
            return GLib.Variant("u", 1)
        v = {}
        if iface == S + "Item":
            v = (self.itens.itens.get(caminho.rsplit("/", 1)[1]) if self.itens is not None else None) or {}
        if prop == "Items":
            return GLib.Variant("ao", [f"{COL}/{i}" for i in self._ids()])
        if prop == "Locked":
            return GLib.Variant("b", self.itens is None)
        if prop == "Label":
            return GLib.Variant("s", v.get("rotulo", "") if iface == S + "Item" else "Gurim Safe")
        if prop == "Attributes":
            return GLib.Variant("a{ss}", v.get("atributos", {}))
        return GLib.Variant("t", v.get({"Created": "criado", "Modified": "mudou"}[prop], 0))

    def _gravar_prop(self, _con, de, caminho, iface, prop, valor):
        """O D-Bus daqui exige resposta na hora: só muda sem perguntar quem já tem permissão."""
        if iface != S + "Item" or self.itens is None:
            return False
        i = caminho.rsplit("/", 1)[1]
        v, q = self.itens.itens.get(i), self.quem(de)
        if v is None or not (v["dono"] in (None, q) or q in v["permitidos"]):
            return False
        self.itens.mudar(i, **{{"Label": "rotulo", "Attributes": "atributos"}[prop]: valor.unpack()})
        self._indice()
        self._sinal(COL, S + "Collection", "ItemChanged", GLib.Variant("(o)", (caminho,)))
        return True

    # ---- portal dos Flatpaks ----
    def _secret_RetrieveSecret(self, inv, de, _c, _pedido, app, fd, _op):
        # Tira os canais da mensagem: uma cópia esquecida aberta deixa quem pediu esperando o fim para sempre.
        lista = inv.get_message().get_unix_fd_list()
        canais = lista.steal_fds() if lista else []
        certo = self.quem(de) == PORTAL and 0 <= fd < len(canais)  # a chave de um Flatpak só sai pelo portal, que confere quem pediu
        for i, c in enumerate(canais):
            if i != fd or not certo:
                os.close(c)
        if not certo:
            raise Erro(*NEGADO)
        saida = canais[fd]

        def feito(ok):
            r = 2
            try:
                if ok:
                    os.write(saida, self.chave_do_flatpak(app))
                    r = 0
            except (C.ErroCofre, OSError) as e:
                diz("portal:", e)
            finally:
                os.close(saida)
            inv.return_value(GLib.Variant("(ua{sv})", (r, {})))
        self.pedir_abrir(feito)
        return NotImplemented

    def chave_do_flatpak(self, app):
        for a in ({"server": "xdg-desktop-portal", "user": app}, {"app_id": app}):
            for i in self.itens.buscar(a):
                s = self.itens.segredo(i)
                return base64.b64decode(s) if self.itens.itens[i]["atributos"].get("type") == "base64" else s
        s = os.urandom(64)
        self.guardar(f"Chave do Flatpak {app}", {"app_id": app, "xdg:schema": "cloud.gurimos.Safe.Portal"}, s, "application/octet-stream", "flatpak:" + app)
        return s

    # ---- porta da janela ----
    def _porta(self):
        d = os.path.join(os.environ["XDG_RUNTIME_DIR"], "gurim-safe")
        os.makedirs(d, mode=0o700, exist_ok=True)
        p = os.path.join(d, "porta")
        try:
            os.unlink(p)
        except FileNotFoundError:
            pass
        self.porta = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC | socket.SOCK_NONBLOCK)
        self.porta.bind(p)
        self.porta.listen(128)
        GLib.unix_fd_add_full(GLib.PRIORITY_DEFAULT, self.porta.fileno(), GLib.IOCondition.IN, self._chegou)

    def _chegou(self, *_):
        try:
            c, _ = self.porta.accept()
        except OSError:
            return True
        uid = int.from_bytes(c.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)[4:8], sys.byteorder)
        if uid not in (0, os.getuid()):
            c.close()
            return True
        c.setblocking(False)
        est = {"b": b"", "id": 0}
        raiz = uid == 0

        def mudo():  # quem conecta e não fala não fica ocupando lugar
            GLib.source_remove(est["id"])
            c.close()
            return False
        relogio = GLib.timeout_add_seconds(20, mudo)

        def le(fd, _cond):
            try:
                d = c.recv(1 << 20)
            except BlockingIOError:
                return True
            except OSError:
                d = b""
            est["b"] += d
            if d and len(est["b"]) <= 1 << 26 and b"\n" not in est["b"]:
                return True
            GLib.source_remove(relogio)
            if b"\n" not in est["b"] or len(est["b"]) > 1 << 26:
                c.close()
                return False
            linha = est["b"].split(b"\n", 1)[0]
            try:
                p = json.loads(linha)
                if not isinstance(p, dict):
                    raise ValueError
            except ValueError:
                c.close()
                return False
            try:
                r = {"ok": True, **(self._comando(p, raiz) or {})}
            except C.ErroCofre as e:
                r = {"ok": False, "erro": str(e)}
            except Exception as e:
                diz("defeito na porta:", repr(e))
                r = {"ok": False, "erro": "O serviço não conseguiu atender."}
            try:
                c.setblocking(True)
                c.settimeout(3)
                c.sendall(json.dumps(r).encode() + b"\n")
            except OSError:
                pass
            c.close()
            return False
        est["id"] = GLib.unix_fd_add_full(GLib.PRIORITY_DEFAULT, c.fileno(), GLib.IOCondition.IN | GLib.IOCondition.HUP, le)
        return True

    def _comando(self, p, raiz=False):
        op = p.get("op")
        if op == "estado":
            return {"existe": self.ch.existe(), "aberto": self.itens is not None, "itens": len(self._ids()), "atendendo": self.com_nomes}
        if op == "abrir":
            return self.abrir(str(p.get("codigo", "")))
        # daqui em diante só com a chave do cofre: um programa qualquer não se dá permissão
        if self.itens is None:
            raise C.ErroCofre("O cofre está fechado.")
        if op == "codigo":  # a troca da senha do computador, pelo PAM
            if not raiz:
                raise C.ErroCofre("Só o sistema pede isso.")
            return {"codigo": self._codigo}
        if not hmac.compare_digest(str(p.get("codigo", "")).encode(), self._codigo.encode()):
            raise C.SenhaErrada("A chave não confere.")
        if op == "fechar":
            return self.fechar()
        if op == "listar":
            return {"itens": [{"id": i, **{k: v[k] for k in ("rotulo", "dono", "permitidos", "negados", "criado", "mudou", "origem")}, "sistema": bool(v["dono"]) and Q.do_sistema(v["dono"])}
                              for i, v in self.itens.itens.items()]}
        if op == "permitir":
            v = self.itens.itens.get(p["id"])
            if v is None:
                raise C.ErroCofre("Esse item não existe mais.")
            return self.itens.mudar(p["id"], permitidos=[str(x) for x in p["permitidos"]], negados=[str(x) for x in p["negados"]])
        if op == "apagar":
            for i in p["ids"]:
                if i in self.itens.itens:
                    self.apagar(i)
            return None
        if op == "trazer":
            if any(i not in self.itens.itens for i in p.get("afastar", [])):
                raise C.ErroCofre("O cofre mudou durante a cópia. Tente de novo.")
            novos = [(x["rotulo"], x["atributos"], base64.b64decode(x["segredo"]), x["tipo"], None, x["criado"], x["mudou"], x["origem"]) for x in p["itens"]]
            ids = self.itens.criar_varios(novos)
            for i in p.get("afastar", []):  # a versão que chegou é mais nova: a daqui sai da frente, sem ser apagada
                v = self.itens.itens[i]
                self.itens.mudar(i, rotulo=v["rotulo"] + VELHO, atributos={"cloud.gurimos.guardado": json.dumps(v["atributos"], sort_keys=True)})
            self._indice()
            self._refazer_itens()
            return {"ids": ids, "resumos": [hashlib.sha256(self.itens.segredo(i)).hexdigest() for i in ids]}
        if op == "reaproximar":  # a cópia foi desfeita: o que saiu da frente volta
            for i in p["ids"]:
                v = self.itens.itens.get(i)
                if v and "cloud.gurimos.guardado" in v["atributos"]:
                    self.itens.mudar(i, rotulo=v["rotulo"].removesuffix(VELHO), atributos=json.loads(v["atributos"]["cloud.gurimos.guardado"]))
            self._indice()
            return None
        if op == "assumir":
            A.situar(True, p.get("origens"), self.ch.dir)
            if X.no_gurim() and not self.com_nomes and not X.vivos():  # nenhum cofre antigo em uso: não há o que esperar
                self._assumir()
                self.com_nomes = True
            # Com um antigo no ar, só na próxima entrada: um programa aberto fica preso a ele e receberia erro.
            return {"agora": self.com_nomes}
        if op == "devolver":  # vale na próxima entrada: trocar com os programas abertos poderia tirar alguém da conta
            return A.situar(False, None, self.ch.dir)
        if op == "resumos":  # para conferir a cópia sem devolver nenhum segredo
            return {"itens": [{"id": i, "atributos": v["atributos"], "mudou": v["mudou"], "resumo": hashlib.sha256(self.itens.segredo(i)).hexdigest()} for i, v in self.itens.itens.items()]}
        raise C.ErroCofre("Pedido desconhecido.")


def falar(pedido, espera=60):
    """Da janela para o serviço."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(espera)
    try:
        s.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], "gurim-safe", "porta"))
        s.sendall(json.dumps(pedido).encode() + b"\n")
        b = b""
        while not b.endswith(b"\n"):
            d = s.recv(1 << 20)
            if not d:
                break
            b += d
        r = json.loads(b)
    except (OSError, ValueError, KeyError) as e:
        raise C.ErroCofre("O serviço do Gurim Safe não respondeu.") from e
    finally:
        s.close()
    if not r.pop("ok", False):
        raise C.ErroCofre(r.get("erro", "Não deu certo."))
    return r


def principal(args):
    blindar()
    if "--limpar" in args:  # fim da sessão. Se ele caiu e vai voltar, os nomes continuam reservados.
        if os.environ.get("SERVICE_RESULT", "success") == "success":
            X.soltar()
        return 0
    if "--acompanhar" in args:
        from . import trazer
        p = json.loads(sys.stdin.read())
        try:
            b = trazer.Barramento()
            prontos = {x["id"] for x in trazer.procurar(b) if x["pronto"]}
            r = trazer.trazer([o for o in p["origens"] if o in prontos], p["codigo"], b=b)
            if r["novos"]:
                diz("vieram do cofre antigo:", r["novos"])
        except C.ErroCofre as e:
            diz("acompanhar:", e)
            return 1
        return 0
    sv = Servico(kwallet="--sem-kwallet" not in args, nomes=False if "--so-janela" in args else True if "--ja" in args else None)
    if not sv.ch.existe():
        diz("ainda não há cofre nesta conta")
        return 0
    try:
        return sv.rodar()
    except C.ErroCofre as e:
        diz(e)
        return 3
