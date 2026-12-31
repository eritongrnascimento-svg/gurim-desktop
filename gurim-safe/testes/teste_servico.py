"""O serviço de verdade num barramento só dele, com libsecret, KWallet e portal chamando."""
import base64, json, os, shutil, signal, socket, struct, subprocess, sys, tempfile, time, unittest
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, F)
import gi; gi.require_version("Secret", "1")
from gi.repository import Gio, GLib, Secret
from safe import cofre as C, kwallet as K, servico as V
T = tempfile.mkdtemp(); os.environ.update(XDG_DATA_HOME=T + "/d", XDG_RUNTIME_DIR=T + "/r", GURIM_SAFE_FONTE=F, TESTE_DIR=T, GURIM_SAFE_JANELA=F + "/testes/janela-falsa", GURIM_SAFE_ENTRADA=T + "/entrada", GURIM_SAFE_PORTAL="python3.14:" + os.path.abspath(sys.argv[0]))
os.makedirs(T + "/r"); BUS = Gio.bus_get_sync(Gio.BusType.SESSION, None)


def resposta(r): open(T + "/resposta", "w").write(r)
def pedidos():
    try: return [json.loads(l) for l in open(T + "/pedidos")]
    except FileNotFoundError: return []


def sh(*a, entrada=None): return subprocess.run(a, input=entrada, capture_output=True, timeout=40)
def guardar(rot, seg, *attrs): return sh("secret-tool", "store", "--label=" + rot, *attrs, entrada=seg)
def achar(*attrs): return sh("secret-tool", "lookup", *attrs)


# outro programa, com outro caminho: python com um roteiro
OUTRO = T + "/outro.py"; open(OUTRO, "w").write("import gi,sys; gi.require_version('Secret','1')\nfrom gi.repository import Secret\ns=Secret.Service.get_sync(Secret.ServiceFlags.LOAD_COLLECTIONS,None)\n"
    "for i in s.search_sync(None,dict([sys.argv[1].split('=')]),Secret.SearchFlags.ALL|Secret.SearchFlags.UNLOCK,None):\n i.load_secret_sync(None) if i.get_secret() is None else 0\n print(i.get_secret().get_text())\n")


class Base(unittest.TestCase):
    aberto, args = True, ()

    def setUp(self):
        for x in ("d", "pedidos", "entrada"): shutil.rmtree(f"{T}/{x}", ignore_errors=True) if x == "d" else os.path.exists(f"{T}/{x}") and os.unlink(f"{T}/{x}")
        self.cod = C.Chaveiro().criar("senha"); resposta("negar"); self.ligar()
        if self.aberto: V.falar({"op": "abrir", "codigo": self.cod})

    def ligar(self):
        self.log = open(T + "/log", "a"); self.p = subprocess.Popen([sys.executable, F + "/bin/gurim-safed", "--ja", *self.args], stderr=self.log, stdout=self.log)
        for _ in range(200):
            if BUS.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", ("cloud.gurimos.Safe",)), None, 0, -1, None).unpack()[0]: time.sleep(.05); return
            time.sleep(.03)
        self.fail("o serviço não subiu: " + open(T + "/log").read()[-900:])

    def desligar(self, s=signal.SIGTERM):
        self.p.send_signal(s); self.p.wait(10); self.log.close()

    def tearDown(self):
        if self.p.poll() is None: self.desligar()

    def kw(self, m, f, *a): return BUS.call_sync("org.kde.kwalletd6", "/modules/kwalletd6", "org.kde.KWallet", m, GLib.Variant(f, a) if f else None, None, 0, 20000, None).unpack()[0]


class Libsecret(Base):
    def test_guardar_ler_trocar_apagar(self):
        self.assertEqual(guardar("Chrome Safe Storage", b"um", "application", "chrome").returncode, 0)
        self.assertEqual(achar("application", "chrome").stdout, b"um"); guardar("Chrome Safe Storage", "dois ção 🙂".encode(), "application", "chrome")
        self.assertEqual(achar("application", "chrome").stdout.decode(), "dois ção 🙂"); self.assertEqual(V.falar({"op": "estado"})["itens"], 1)
        self.assertEqual(achar("application", "nada").returncode, 1); self.assertEqual(sh("secret-tool", "clear", "application", "chrome").returncode, 0)
        self.assertEqual(V.falar({"op": "estado"})["itens"], 0); self.assertEqual(pedidos(), [])

    def test_continua_depois_de_reiniciar_e_de_morrer(self):
        guardar("x", b"valor", "a", "1")
        for s in (signal.SIGTERM, signal.SIGKILL):
            self.desligar(s); self.ligar(); self.assertFalse(V.falar({"op": "estado"})["aberto"]); V.falar({"op": "abrir", "codigo": self.cod}); self.assertEqual(achar("a", "1").stdout, b"valor")

    def test_outro_programa_precisa_pedir(self):
        guardar("Senha do Chrome", b"meu", "application", "chrome")
        def outro(): return sh(sys.executable, OUTRO, "application=chrome").stdout.strip()
        self.assertNotIn(b"meu", outro()); p = pedidos()[-1][1]; self.assertIn("outro.py", p["quem"]); self.assertEqual((p["item"], p["dono"], p["sistema"]), ("Senha do Chrome", "/usr/bin/secret-tool", False))
        resposta("cair"); self.assertNotIn(b"meu", outro()); resposta("vez"); self.assertEqual(outro(), b"meu"); n = len(pedidos()); self.assertEqual(outro(), b"meu"); self.assertEqual(len(pedidos()), n + 1)  # só valeu uma vez
        resposta("sempre"); self.assertEqual(outro(), b"meu"); n = len(pedidos()); resposta("negar"); self.assertEqual(outro(), b"meu"); self.assertEqual(len(pedidos()), n)
        i = V.falar({"op": "listar", "codigo": self.cod})["itens"][0]; V.falar({"op": "permitir", "codigo": self.cod, "id": i["id"], "permitidos": [], "negados": i["permitidos"]})
        self.assertNotIn(b"meu", outro()); self.assertEqual(len(pedidos()), n); self.assertEqual(achar("application", "chrome").stdout, b"meu")

    def test_sem_criptografia_e_segredo_grande(self):
        s = "x" * 200000; e = Secret.Schema.new("t", Secret.SchemaFlags.DONT_MATCH_NAME, {"g": Secret.SchemaAttributeType.STRING}); self.assertTrue(Secret.password_store_sync(e, {"g": "1"}, None, "g", s, None)); self.assertEqual(Secret.password_lookup_sync(e, {"g": "1"}, None), s)

    def test_sessao_de_outro_nao_serve(self):
        r = BUS.call_sync("org.freedesktop.secrets", V.RAIZ, V.S + "Service", "OpenSession", GLib.Variant("(sv)", ("plain", GLib.Variant("s", ""))), None, 0, -1, None).unpack()[1]
        c = Gio.DBusConnection.new_for_address_sync(os.environ["DBUS_SESSION_BUS_ADDRESS"], Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        with self.assertRaises(GLib.Error): c.call_sync("org.freedesktop.secrets", V.RAIZ, V.S + "Service", "GetSecrets", GLib.Variant("(aoo)", ([], r)), None, 0, -1, None)

    def test_disco_cheio_avisa_o_programa(self):
        guardar("x", b"antigo", "a", "1"); os.chmod(T + "/d/gurim-safe", 0o500)
        try:
            if os.access(T + "/d/gurim-safe", os.W_OK): self.skipTest("administrador")
            self.assertNotEqual(guardar("x", b"novo", "a", "1").returncode, 0); self.assertEqual(achar("a", "1").stdout, b"antigo")
        finally: os.chmod(T + "/d/gurim-safe", 0o700)
        guardar("x", b"novo", "a", "1"); self.assertEqual(achar("a", "1").stdout, b"novo")


class Fechado(Base):
    aberto = False

    def setUp(self):
        super().setUp(); V.falar({"op": "abrir", "codigo": self.cod}); guardar("Chrome", b"chave", "application", "chrome"); V.falar({"op": "fechar", "codigo": self.cod})

    def test_nunca_diz_que_nao_existe(self):
        r = sh("secret-tool", "search", "application", "chrome"); self.assertNotEqual(achar("application", "chrome").stdout, b"chave")
        a, f = BUS.call_sync("org.freedesktop.secrets", V.RAIZ, V.S + "Service", "SearchItems", GLib.Variant("(a{ss})", ({"application": "chrome"},)), None, 0, -1, None).unpack(); self.assertEqual((len(a), len(f)), (0, 1))

    def test_pede_a_senha_e_entrega(self):
        resposta("abrir"); self.assertEqual(achar("application", "chrome").stdout, b"chave"); self.assertEqual([p[0] for p in pedidos()], ["--abrir"])

    def test_guardar_com_o_cofre_fechado(self):
        resposta("abrir"); self.assertEqual(guardar("n", b"novo", "b", "2").returncode, 0); self.assertEqual(achar("b", "2").stdout, b"novo"); self.assertEqual(achar("application", "chrome").stdout, b"chave")

    def test_desistir_nao_insiste_e_nao_cria_nada(self):
        for r in ("cair", "nada"): resposta(r); self.assertNotEqual(guardar("Chrome", b"OUTRA", "application", "chrome").returncode, 0)
        self.assertEqual(len(pedidos()), 1); V.falar({"op": "abrir", "codigo": self.cod}); self.assertEqual(achar("application", "chrome").stdout, b"chave")

    def test_sem_indice_espera_a_pessoa(self):
        os.unlink(T + "/d/gurim-safe/indice.json"); resposta("espera 1 abrir"); self.assertEqual(achar("application", "chrome").stdout, b"chave")

    def test_dois_pedidos_uma_janela(self):
        resposta("espera 1 abrir"); ps = [subprocess.Popen(["secret-tool", "lookup", "application", "chrome"], stdout=subprocess.PIPE) for _ in range(4)]
        self.assertEqual([p.communicate(timeout=20)[0] for p in ps], [b"chave"] * 4); self.assertEqual(len(pedidos()), 1)

    def test_carteira_do_kde_fechada(self):
        resposta("nada"); self.assertEqual(self.kw("open", "(sxs)", "kdewallet", 0, "t"), -1)

    def test_chave_do_login(self):
        self.desligar(); open(T + "/entrada", "w").write(self.cod); self.ligar(); self.assertTrue(V.falar({"op": "estado"})["aberto"]); self.assertFalse(os.path.exists(T + "/entrada"))
        self.desligar(); open(T + "/entrada", "w").write("errada"); self.ligar(); self.assertFalse(V.falar({"op": "estado"})["aberto"]); self.assertFalse(os.path.exists(T + "/entrada"))


class CarteiraKDE(Base):
    def test_tudo(self):
        h = self.kw("open", "(sxs)", "kdewallet", 0, "t"); self.assertGreater(h, 0); self.assertTrue(self.kw("createFolder", "(iss)", h, "Chrome Keys", "t")); self.assertTrue(self.kw("hasFolder", "(iss)", h, "Chrome Keys", "t"))
        self.assertEqual(self.kw("writePassword", "(issss)", h, "Chrome Keys", "Chrome Safe Storage", "çé", "t"), 0); self.assertEqual(self.kw("readPassword", "(isss)", h, "Chrome Keys", "Chrome Safe Storage", "t"), "çé")
        m = {"a": "z", "b": "ção", "": "v"}; self.assertEqual(self.kw("writeMap", "(issays)", h, "M", "m", K.mapa_para_bytes(m), "t"), 0); self.assertEqual(K.bytes_para_mapa(bytes(self.kw("readMap", "(isss)", h, "M", "m", "t"))), m)
        b = bytes(range(256)); self.assertEqual(self.kw("writeEntry", "(issayis)", h, "M", "b", b, 2, "t"), 0); self.assertEqual(bytes(self.kw("readEntry", "(isss)", h, "M", "b", "t")), b)
        self.assertEqual([self.kw("entryType", "(isss)", h, "M", k, "t") for k in ("m", "b", "x")], [3, 2, 0]); self.assertEqual(self.kw("entryList", "(iss)", h, "M", "t"), ["b", "m"]); self.assertEqual(self.kw("folderList", "(is)", h, "t"), ["Chrome Keys", "Form Data", "M", "Passwords"])
        self.assertEqual(self.kw("renameEntry", "(issss)", h, "M", "b", "c", "t"), 0); self.assertTrue(self.kw("hasEntry", "(isss)", h, "M", "c", "t")); self.assertEqual(self.kw("removeEntry", "(isss)", h, "M", "c", "t"), 0); self.assertEqual(self.kw("removeEntry", "(isss)", h, "M", "c", "t"), -3)
        self.assertEqual(self.kw("writeMap", "(issays)", h, "M", "r", b"\0\0\0\5xx", "t"), -1); self.assertFalse(self.kw("keyDoesNotExist", "(sss)", "kdewallet", "Chrome Keys", "Chrome Safe Storage")); self.assertEqual(self.kw("readPassword", "(isss)", 7, "Chrome Keys", "Chrome Safe Storage", "t"), "")

    def test_cliente_do_kde(self):
        if not shutil.which("kwallet-query"): self.skipTest("sem kwallet-query")
        e = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}; q = lambda *a, **k: subprocess.run(["kwallet-query", *a, "kdewallet"], capture_output=True, timeout=30, env=e, **k)
        h = self.kw("open", "(sxs)", "kdewallet", 0, "t"); self.kw("writePassword", "(issss)", h, "Passwords", "chave", "antes", "t"); resposta("sempre"); r = q("-f", "Passwords", "-w", "chave", input=b"do kde"); self.assertEqual(r.returncode, 0, r); self.assertEqual(q("-f", "Passwords", "-r", "chave").stdout.strip(), b"do kde"); self.assertIn(b"chave", q("-f", "Passwords", "-l").stdout)

    def test_mesmo_item_pelos_dois_lados(self):
        h = self.kw("open", "(sxs)", "kdewallet", 0, "t"); self.kw("writePassword", "(issss)", h, "P", "k", "v", "t"); resposta("sempre"); self.assertEqual(achar("server", "P", "user", "k").stdout, b"v")


class PortalEPorta(Base):
    def portal(self, app):
        r, w = os.pipe(); l = Gio.UnixFDList(); l.append(w); os.close(w)
        x = BUS.call_with_unix_fd_list_sync("org.freedesktop.impl.portal.desktop.kwallet", "/org/freedesktop/portal/desktop", "org.freedesktop.impl.portal.Secret", "RetrieveSecret", GLib.Variant("(osha{sv})", ("/a/b", app, 0, {})), None, 0, 20000, l, None)[0].unpack()[0]
        del l; import gc, select; gc.collect(); s = b""
        while True:  # até o fim do canal: o Chromium espera por ele, não só pelos dados
            self.assertTrue(select.select([r], [], [], 5)[0], "o canal ficou aberto")
            d = os.read(r, 999); s += d
            if not d: break
        os.close(r); return x, s

    def test_flatpak_recebe_sempre_a_mesma(self):
        a, b = self.portal("com.obsproject.Studio"), self.portal("org.outro"); self.assertEqual((a[0], len(a[1])), (0, 64)); self.assertNotEqual(a, b); self.assertEqual(self.portal("com.obsproject.Studio"), a)
        self.desligar(); self.ligar(); self.assertEqual(self.portal("org.outro")[0], 2); time.sleep(.1); V.falar({"op": "abrir", "codigo": self.cod}); self.assertEqual(self.portal("com.obsproject.Studio"), a)

    def test_porta_exige_a_chave(self):
        guardar("x", b"v", "a", "1")
        for op in ({"op": "listar"}, {"op": "listar", "codigo": C.novo_codigo()}, {"op": "fechar"}, {"op": "resumos", "codigo": ""}, {"op": "codigo"}, {"op": "abrir", "codigo": C.novo_codigo()}):
            with self.assertRaises(C.ErroCofre): V.falar(op)
        self.assertEqual(achar("a", "1").stdout, b"v"); self.assertEqual(os.stat(T + "/r/gurim-safe").st_mode & 0o777, 0o700)

    def test_portal_so_para_o_portal(self):
        r = sh("python3", "-c", "import gi,os;from gi.repository import Gio,GLib;c=Gio.bus_get_sync(2,None);l=Gio.UnixFDList();r,w=os.pipe();l.append(w);print(c.call_with_unix_fd_list_sync('org.freedesktop.impl.portal.desktop.kwallet','/org/freedesktop/portal/desktop','org.freedesktop.impl.portal.Secret','RetrieveSecret',GLib.Variant('(osha{sv})',('/a','x',0,{})),None,0,9000,l,None))"); self.assertIn(b"AccessDenied", r.stderr)

    def test_devolver_e_limpar(self):
        d = T + "/r/dbus-1/services"; self.assertEqual(len(os.listdir(d)), 4); V.falar({"op": "devolver", "codigo": self.cod}); self.desligar(); from safe import ajustes as A; self.assertFalse(A.situacao()["ativo"])
        lim = lambda s: subprocess.run([sys.executable, F + "/bin/gurim-safed", "--limpar"], env={**os.environ, "SERVICE_RESULT": s}); lim("core-dump"); self.assertEqual(len(os.listdir(d)), 4); lim("success"); self.assertEqual(os.listdir(d), [])

    def test_lixo_na_porta(self):
        for lixo in (b"\n", b"{}\n", b"[]\n", b"\xff\xfe\n", b'{"op":"abrir","codigo":[1]}\n', b"sem fim", b'{"op":"permitir"}\n'):
            s = socket.socket(socket.AF_UNIX); s.connect(T + "/r/gurim-safe/porta"); s.sendall(lixo); s.shutdown(socket.SHUT_WR); s.settimeout(5); s.recv(999); s.close()
        mudos = [socket.socket(socket.AF_UNIX) for _ in range(20)]
        for m in mudos: m.connect(T + "/r/gurim-safe/porta")
        self.assertTrue(V.falar({"op": "estado"})["aberto"]); [m.close() for m in mudos]

    def test_memoria_fechada_a_outros(self):
        if os.getuid() == 0: self.skipTest("administrador")
        with self.assertRaises(PermissionError): open(f"/proc/{self.p.pid}/mem", "rb")

    def test_segunda_copia_nao_atrapalha(self):
        r = subprocess.run([sys.executable, F + "/bin/gurim-safed"], capture_output=True, timeout=20); self.assertEqual(r.returncode, 3); guardar("x", b"v", "a", "1"); self.assertEqual(achar("a", "1").stdout, b"v"); self.assertTrue(V.falar({"op": "estado"})["aberto"])


class SemCofre(unittest.TestCase):
    def test_nao_assume_sem_cofre(self):
        shutil.rmtree(T + "/d", ignore_errors=True); r = subprocess.run([sys.executable, F + "/bin/gurim-safed"], capture_output=True, timeout=20); self.assertEqual(r.returncode, 0); self.assertIn("ainda não há cofre".encode(), r.stderr)


if __name__ == "__main__":
    try: unittest.main(verbosity=1, warnings="ignore")
    finally:
        x = [l for l in open(T + "/log") if "defeito" in l or "Traceback" in l]; print("defeitos no registro:", len(x), *sorted(set(x))[:8], file=sys.stderr)
