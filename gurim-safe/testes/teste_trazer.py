"""Migração com o ksecretd e o gnome-keyring de verdade, cheios de dados falsos, ligados do mesmo jeito que no PC: o GNOME atende o nome comum, o KDE o dele."""
import base64, glob, hashlib, json, os, shutil, socket, subprocess, sys, tempfile, time, unittest
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, F)
T = tempfile.mkdtemp(); os.environ.update(XDG_DATA_HOME=T + "/d", XDG_CONFIG_HOME=T + "/c", XDG_RUNTIME_DIR=T + "/r", XDG_CURRENT_DESKTOP="Gurim:KDE", QT_QPA_PLATFORM="offscreen", GURIM_SAFE_FONTE=F, TESTE_DIR=T, GURIM_SAFE_JANELA=F + "/testes/janela-falsa", GURIM_SAFE_ENTRADA=T + "/entrada", PAM_KWALLET5_LOGIN=T + "/kw.sock", GURIM_SAFE_PORTAL="python3.14:" + os.path.abspath(sys.argv[0]))
ANTES = "import gi,sys; gi.require_version('Secret','1'); from gi.repository import Secret as S\ne=S.Schema.new('t',S.SchemaFlags.DONT_MATCH_NAME,{'application':S.SchemaAttributeType.STRING})\nf=lambda: print(S.password_lookup_sync(e,{'application':'code'},None),flush=True)\nf(); sys.stdin.readline(); f()"
for x in ("d/kwalletd", "c", "r"): os.makedirs(f"{T}/{x}")
import gi; gi.require_version("Secret", "1")
from gi.repository import Gio, GLib, Secret
from safe import cofre as C, kwallet as K, servico as V, trazer as Z
BUS = Gio.bus_get_sync(Gio.BusType.SESSION, None); LOG = open(T + "/log", "w"); APP = "teste"
def kd(m, f, *a): return BUS.call_sync("org.kde.ksecretd", "/ksecretd", "org.kde.KWallet", m, GLib.Variant(f, a), None, 0, 20000, None).unpack()[0]
def esperar(nome):
    for _ in range(300):
        if BUS.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (nome,)), None, 0, -1, None).unpack()[0]: return time.sleep(.3)
        time.sleep(.05)
    raise SystemExit("não subiu: " + nome + open(T + "/log").read()[-800:])
def guardar(nome, rot, seg, attrs):
    """Direto no cofre escolhido, pela língua comum."""
    b = Z.Barramento(); Z._abrir_tudo(b, nome, [b.chamar(nome, V.RAIZ, V.S + "Service", "ReadAlias", GLib.Variant("(s)", ("default",)))[0]])
    ses = BUS.call_sync(nome, V.RAIZ, V.S + "Service", "OpenSession", GLib.Variant("(sv)", ("plain", GLib.Variant("s", ""))), None, 0, -1, None).unpack()[1]
    col = BUS.call_sync(nome, V.RAIZ, V.S + "Service", "ReadAlias", GLib.Variant("(s)", ("default",)), None, 0, -1, None).unpack()[0]
    BUS.call_sync(nome, col, V.S + "Collection", "CreateItem", GLib.Variant("(a{sv}(oayays)b)", ({V.S + "Item.Label": GLib.Variant("s", rot), V.S + "Item.Attributes": GLib.Variant("a{ss}", attrs)}, (ses, b"", seg, "text/plain"), False)), None, 0, 20000, None)


def antigos():
    e = subprocess.run(["gnome-keyring-daemon", "--components=secrets", "--login", "--daemonize"], input=b"senha", stdout=LOG, stderr=LOG); subprocess.run(["gnome-keyring-daemon", "--start", "--components=secrets"], stdout=LOG, stderr=LOG); esperar("org.freedesktop.secrets")
    sal = os.urandom(56); open(T + "/d/kwalletd/kdewallet.salt", "wb").write(sal); open(T + "/c/kwalletrc", "w").write("[Wallet]\nEnabled=true\nFirst Use=false\n")
    r, w = os.pipe(); s = socket.socket(socket.AF_UNIX); s.bind(T + "/kw.sock"); s.listen(1); p = subprocess.Popen(["/usr/bin/ksecretd", "--pam-login", str(r), str(s.fileno())], pass_fds=(r, s.fileno()), stdout=LOG, stderr=LOG)
    os.write(w, hashlib.pbkdf2_hmac("sha512", b"senha", sal, 50000, 56)); os.close(w); subprocess.run("/usr/share/libpam-kwallet-common/pam_kwallet_init", stdout=LOG, stderr=LOG); esperar("org.kde.secretservicecompat"); return p


MAPA = {"login": "ana", "senha": "ç\n<&>"}; BIN = bytes(range(256)); FLATPAK = os.urandom(64)
def encher():
    h = kd("open", "(sxs)", "kdewallet", 0, APP)
    for p in ("Chrome Keys", "Mapa", "Bin", "xdg-desktop-portal", "Vazia"): kd("createFolder", "(iss)", h, p, APP)
    kd("writePassword", "(issss)", h, "Chrome Keys", "Chrome Safe Storage", "chave do chrome", APP); kd("writeMap", "(issays)", h, "Mapa", "site", K.mapa_para_bytes(MAPA), APP); kd("writeEntry", "(issayis)", h, "Bin", "todos", BIN, 2, APP); kd("writeEntry", "(issayis)", h, "xdg-desktop-portal", "com.obsproject.Studio", FLATPAK, 2, APP)
    guardar("org.kde.secretservicecompat", "Claude", b"chave claude kde", {"application": "Claude"}); guardar("org.kde.secretservicecompat", "igual", b"mesma", {"a": "igual"}); guardar("org.kde.secretservicecompat", "briga", b"velha", {"a": "briga"})
    time.sleep(1.2); guardar("org.freedesktop.secrets", "igual", b"mesma", {"a": "igual"}); guardar("org.freedesktop.secrets", "briga", b"nova", {"a": "briga"}); guardar("org.freedesktop.secrets", "Code", "vs ção 🙂".encode(), {"application": "code"}); guardar("org.freedesktop.secrets", "sem atributos", b"solto", {})


def foto():
    """O conteúdo dos arquivos antigos: a migração não pode mudar nem um byte."""
    return {f: hashlib.sha256(open(f, "rb").read()).hexdigest() for d in ("keyrings", "kwalletd") for f in glob.glob(f"{T}/d/{d}/*")}


class Migracao(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.kde = antigos(); encher()

    def setUp(self):
        shutil.rmtree(T + "/d/gurim-safe", ignore_errors=True); self.cod = C.Chaveiro().criar("senha"); self.sv = None; self.subir("--so-janela"); V.falar({"op": "abrir", "codigo": self.cod})

    def subir(self, *a):
        if self.sv: self.sv.terminate(); self.sv.wait(10)
        self.sv = subprocess.Popen([sys.executable, F + "/bin/gurim-safed", *a], stdout=LOG, stderr=LOG); esperar("cloud.gurimos.Safe")

    def tearDown(self): self.sv.terminate(); self.sv.wait(10)

    def test_1_acha_os_dois(self):
        self.assertEqual([(x["id"], x["pronto"]) for x in Z.procurar()], [("kde", True), ("gnome", True)]); kde = Z.ler("kde"); self.assertEqual({i["rotulo"] for i in kde}, {"Chrome Keys/Chrome Safe Storage", "Mapa/site", "Bin/todos", "xdg-desktop-portal/com.obsproject.Studio", "Claude", "igual", "briga"})

    def test_2_traz_tudo_igual_e_nao_toca_nos_antigos(self):
        antes = foto(); passos = []; r = Z.trazer(["kde", "gnome"], self.cod, lambda a, b: passos.append((a, b))); self.assertEqual(r, {"total": 10, "novos": 10, "repetidos": 1, "conflitos": 1}); self.assertEqual(passos[-1], (10, 10)); self.assertEqual(foto(), antes)
        self.assertEqual(Z.trazer(["kde", "gnome"], self.cod)["novos"], 0)  # de novo: nada dobra
        self.sv.terminate(); self.sv.wait(10); i = C.Itens(C.Arquivo(C.pasta(), "programas", self.cod)); um = lambda **a: [i.segredo(x) for x in i.buscar(a)]
        self.assertEqual(um(user="Chrome Safe Storage"), [b"chave do chrome"]); self.assertEqual(json.loads(um(user="site")[0]), MAPA); self.assertEqual(base64.b64decode(um(user="todos")[0]), BIN); self.assertEqual(base64.b64decode(um(user="com.obsproject.Studio")[0]), FLATPAK)
        self.assertEqual(um(application="Claude"), [b"chave claude kde"]); self.assertEqual(um(application="code"), ["vs ção 🙂".encode()]); self.assertEqual(um(a="igual"), [b"mesma"]); self.assertEqual(um(a="briga"), [b"nova"])
        self.assertEqual([i.segredo(x) for x, v in i.itens.items() if "mais antiga" in v["rotulo"]], [b"velha"]); self.assertIn(b"solto", [i.segredo(x) for x in i.itens]); i.arq.fechar()

    def test_2b_centenas_de_sessoes(self):
        b = Z.Barramento(); espera = {o: sorted(map(Z._assinatura, Z.ler(o))) for o in ("kde", "gnome")}
        for o, nome, vezes in (("kde", "org.kde.secretservicecompat", 3000), ("gnome", "org.freedesktop.secrets", 300)):
            bom = sorted(i["segredo"] for i in Z._ler_secrets(b, nome, o))
            for _ in range(vezes): self.assertEqual(sorted(i["segredo"] for i in Z._ler_secrets(b, nome, o)), bom)

    def test_2c_de_novo_vale_o_mais_novo(self):
        Z.trazer(["gnome"], self.cod); time.sleep(1.1); x = next(i for i in V.falar({"op": "resumos", "codigo": self.cod})["itens"] if i["atributos"].get("a") == "briga")
        itens = Z.ler("gnome"); real = Z.ler
        for valor, dif, espera in (("lá é mais nova".encode(), 10, None), ("lá é velha".encode(), -20, None)):
            for i in itens:
                if i["rotulo"] == "briga": i["segredo"], i["mudou"] = valor, x["mudou"] + dif
            Z.ler = lambda o, b=None: [dict(i) for i in itens]
            try: r = Z.trazer(["gnome"], self.cod); self.assertEqual((r["conflitos"], r["novos"]), (1, 1)); self.assertEqual(Z.trazer(["gnome"], self.cod)["novos"], 0)
            finally: Z.ler = real
            v = [i for i in V.falar({"op": "resumos", "codigo": self.cod})["itens"] if i["atributos"].get("a") == "briga"]; self.assertEqual([i["resumo"] for i in v], [hashlib.sha256("lá é mais nova".encode()).hexdigest()])

    def test_3_mudanca_no_meio_desfaz(self):
        real, n = Z.ler, []
        def ler(o, b=None):
            n.append(o)
            if len(n) == 3: guardar("org.freedesktop.secrets", "Code", b"mudou agora", {"application": "code", "n": str(time.time())})
            return real(o, b)
        Z.ler = ler
        try:
            with self.assertRaises(C.ErroCofre): Z.trazer(["kde", "gnome"], self.cod)
        finally: Z.ler = real
        self.assertEqual(V.falar({"op": "estado"})["itens"], 0); self.assertGreater(Z.trazer(["kde", "gnome"], self.cod)["novos"], 9)

    def test_4_servico_cai_no_meio(self):
        import unittest.mock as m
        real = V.falar
        def cai(p, e=60):
            if p["op"] == "trazer": self.sv.kill(); self.sv.wait()
            return real(p, e)
        with m.patch.object(Z, "falar", cai), self.assertRaises(C.ErroCofre): Z.trazer(["kde"], self.cod)
        self.sv = None; self.subir("--so-janela"); V.falar({"op": "abrir", "codigo": self.cod}); self.assertGreater(Z.trazer(["kde"], self.cod)["total"], 6)

    def test_5_depois_da_troca_os_programas_acham(self):
        """Fecha os antigos, o Gurim Safe assume, e cada programa acha o que era dele pelo caminho de sempre."""
        Z.trazer(["kde", "gnome"], self.cod); arqs = foto(); vivo = subprocess.Popen([sys.executable, "-c", ANTES], stdin=subprocess.PIPE, stdout=subprocess.PIPE); antes = vivo.stdout.readline().strip(); self.assertIn(antes, ("vs ção 🙂".encode(), b"mudou agora"))
        self.assertEqual(V.falar({"op": "assumir", "codigo": self.cod, "origens": ["kde", "gnome"]}), {"agora": False}); guardar("org.freedesktop.secrets", "Depois", b"entre a troca e a entrada", {"application": "depois"}); vivo.stdin.write(b"x\n"); vivo.stdin.flush(); self.assertEqual(vivo.communicate(timeout=20)[0].strip(), antes)  # um programa que já estava aberto continua achando
        self.subir(); self.kde.wait(5); self.assertTrue(V.falar({"op": "estado"})["atendendo"]); arqs = foto(); V.falar({"op": "abrir", "codigo": self.cod}); self.assertEqual(subprocess.run(["secret-tool", "lookup", "application", "depois"], capture_output=True, timeout=20).stdout, b"entre a troca e a entrada")
        kw = lambda m, f, *a: BUS.call_sync("org.kde.kwalletd6", "/modules/kwalletd6", "org.kde.KWallet", m, GLib.Variant(f, a), None, 0, 20000, None).unpack()[0]
        h = kw("open", "(sxs)", "kdewallet", 0, "Chrome"); self.assertEqual(kw("readPassword", "(isss)", h, "Chrome Keys", "Chrome Safe Storage", "Chrome"), "chave do chrome"); self.assertEqual(K.bytes_para_mapa(bytes(kw("readMap", "(isss)", h, "Mapa", "site", "x"))), MAPA); self.assertEqual(bytes(kw("readEntry", "(isss)", h, "Bin", "todos", "x")), BIN)
        self.assertEqual(subprocess.run(["secret-tool", "lookup", "application", "Claude"], capture_output=True, timeout=20).stdout, b"chave claude kde")
        r, w = os.pipe(); l = Gio.UnixFDList(); l.append(w); os.close(w); BUS.call_with_unix_fd_list_sync("org.freedesktop.impl.portal.desktop.kwallet", "/org/freedesktop/portal/desktop", "org.freedesktop.impl.portal.Secret", "RetrieveSecret", GLib.Variant("(osha{sv})", ("/a/b", "com.obsproject.Studio", 0, {})), None, 0, 20000, l, None); self.assertEqual(os.read(r, 99), FLATPAK)
        self.assertEqual(foto(), arqs); self.assertEqual([x["pronto"] for x in Z.procurar()], [False, False])  # existem, mas fechados: aparecem com o motivo


if __name__ == "__main__": unittest.main(verbosity=1, warnings="ignore")
