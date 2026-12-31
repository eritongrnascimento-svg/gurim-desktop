"""Cofre em arquivo: o que entra sai igual, e nenhuma falha perde o que já estava guardado."""
import glob, io, json, os, shutil, signal, subprocess, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from safe import cofre as C
from pykeepass import PyKeePass


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(); self.d = self.t + "/s"
        self.ch = C.Chaveiro(self.d); self.cod = self.ch.criar("senha da ana")

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def abrir(self, nome="programas"):
        a = C.Arquivo(self.d, nome, self.ch.abrir("senha da ana")); self.addCleanup(a.fechar); return a


class Chave(Base):
    def test_senha_e_codigo(self):
        self.assertEqual(self.ch.abrir("senha da ana"), self.cod)
        for ruim in ("", "Senha da ana", "senha da ana "):
            with self.assertRaises(C.SenhaErrada): self.ch.abrir(ruim)
        self.assertEqual(self.ch.conferir(self.cod.lower().replace("-", " ").replace("0", "o").replace("1", "l")), self.cod)
        with self.assertRaises(C.SenhaErrada): self.ch.conferir(C.novo_codigo())
        with self.assertRaises(C.SenhaErrada): self.ch.conferir("abc")

    def test_trocar_senha(self):
        self.ch.trocar_senha(self.cod, "nova ção 🙂")
        self.assertEqual(self.ch.abrir("nova ção 🙂"), self.cod)
        with self.assertRaises(C.SenhaErrada): self.ch.abrir("senha da ana")

    def test_chave_estragada_ou_ausente(self):
        p = self.d + "/chave.json"; bom = open(p, "rb").read()
        for ruim in (b"", b"{", b"[]", b'{"v":1}', bom[:50], json.dumps({**json.loads(bom), "m": 10**12}).encode()):
            open(p, "wb").write(ruim)
            with self.assertRaises(C.Estragado): self.ch.abrir("senha da ana")
        d = json.loads(bom); d["t"] = 1; open(p, "w").write(json.dumps(d))  # enfraquecer a conta não passa
        with self.assertRaises(C.SenhaErrada): self.ch.abrir("senha da ana")
        os.unlink(p); self.assertTrue(self.ch.existe())
        with self.assertRaises(C.ErroCofre): self.ch.criar("x")  # nunca cria por cima
        self.ch.trocar_senha(self.cod, "outra"); self.assertEqual(self.ch.abrir("outra"), self.cod)

    def test_permissoes_e_sem_texto_claro(self):
        i = C.Itens(self.abrir()); i.criar("Rotulo-Visivel", {"conta": "atributo-visivel"}, b"segredo-visivel"); C.gravar_indice(self.d, i.itens)
        self.assertEqual(os.stat(self.d).st_mode & 0o777, 0o700)
        for f in glob.glob(self.d + "/**", recursive=True) + glob.glob(self.d + "/.*"):
            if os.path.isfile(f):
                self.assertEqual(os.stat(f).st_mode & 0o077, 0, f); b = open(f, "rb").read()
                for x in (b"segredo-visivel", b"Rotulo-Visivel", b"atributo-visivel", self.cod.encode(), b"senha da ana"): self.assertNotIn(x, b, f)


class Conteudo(Base):
    CASOS = [b"", b"simples", "ação 🙂 日本".encode(), b"\0\1\2\xff", b"\r\n fim \n", b" espaco ", b"<a>&amp;]]>", bytes(range(256)) * 40, b"\x0b", "\ufffe".encode(), b"x" * 300000]

    def test_exato_depois_de_reabrir(self):
        a = self.abrir(); i = C.Itens(a)
        ids = [i.criar(f"r{k}\x01" if k % 2 else "mesmo", {"a": "1", "k\n": str(k), "ç": "\x02 v "}, s, dono="/usr/bin/x") for k, s in enumerate(self.CASOS)]
        a.fechar(); i = C.Itens(self.abrir())
        for k, (x, s) in enumerate(zip(ids, self.CASOS)):
            self.assertEqual(i.segredo(x), s, k); self.assertEqual(i.itens[x]["atributos"], {"a": "1", "k\n": str(k), "ç": "\x02 v "})
        self.assertEqual(i.itens[ids[1]]["rotulo"], "r1\x01"); self.assertEqual(len(i.buscar({"a": "1"})), len(ids)); self.assertEqual(i.buscar({"k\n": "3"}), [ids[3]])
        for x, s in zip(ids, reversed(self.CASOS)):
            i.mudar(x, segredo=s); self.assertEqual(i.segredo(x), s)
        i.apagar(ids[:3]); self.assertEqual(len(i.itens), len(ids) - 3)

    def test_abre_com_o_codigo_em_outro_programa(self):
        a = self.abrir("pessoal")
        with a.mudando() as kp: kp.add_entry(kp.root_group, "Loja", "ana", "s3", url="loja.exemplo.com")
        self.assertEqual(PyKeePass(self.d + "/pessoal.kdbx", password=self.cod).find_entries(title="Loja", first=True).password, "s3")
        self.assertEqual(PyKeePass(io.BytesIO(a.exportar("senha da copia")), password="senha da copia").entries[0].username, "ana")
        with self.assertRaises(C.ErroCofre): a.exportar("curta")

    def test_numeros_sorteados_a_cada_gravacao(self):
        def quatro(b, s):
            k = PyKeePass(io.BytesIO(b), password=s).kdbx; v = k.header.value.dynamic_header
            return v.master_seed.data, v.encryption_iv.data, v.kdf_parameters.data.dict["S"].value, k.body.payload.inner_header.protected_stream_key.data
        a = self.abrir(); vistos = [quatro(open(self.d + "/pessoal.kdbx", "rb").read(), self.cod)]
        for _ in range(3): a._gravar(); vistos.append(quatro(open(a.caminho, "rb").read(), self.cod))
        vistos.append(quatro(a.exportar("senha da copia"), "senha da copia"))
        for c in zip(*vistos): self.assertEqual(len(set(c)), len(vistos))

    def test_indice(self):
        i = C.Itens(self.abrir()); x = i.criar("c", {"application": "chrome", "v": "2"}, b"s"); C.gravar_indice(self.d, i.itens)
        self.assertEqual(C.buscar_indice(self.d, {"application": "chrome"}), [x]); self.assertEqual(C.buscar_indice(self.d, {"application": "code"}), [])
        open(self.d + "/indice.json", "w").write("{"); self.assertIsNone(C.buscar_indice(self.d, {"a": "b"}))


class Falhas(Base):
    def test_estragou_um_e_nada_se_perde(self):
        k = C.Chaveiro(self.d + "/g"); cod = k.criar("senha"); a = C.Arquivo(k.dir, "programas", cod); it = C.Itens(a)
        for n in range(4): it.criar(f"i{n}", {"n": str(n)}, b"v%d" % n, "text/plain", "eu")
        a.fechar()
        for lixo in (b"", os.urandom(900)):
            with open(k.dir + "/programas.kdbx", "wb") as f: f.write(lixo)
            a = C.Arquivo(k.dir, "programas", cod); self.assertTrue(a.recuperado); it = C.Itens(a); self.assertEqual(sorted(it.segredo(i) for i in it.itens), [b"v0", b"v1", b"v2", b"v3"]); a.fechar()

    def test_arquivo_estragado_volta_da_copia(self):
        a = self.abrir(); i = C.Itens(a); x = i.criar("um", {}, b"1")
        C.INTERVALO_COPIA, velho = 0, C.INTERVALO_COPIA; self.addCleanup(setattr, C, "INTERVALO_COPIA", velho)
        time.sleep(1.1); i.criar("dois", {}, b"2"); a.fechar()
        for estrago in ("cortar", "trocar", "vazio", "sumir"):
            p = self.d + "/programas.kdbx"; b = open(p, "rb").read()
            if estrago == "sumir": os.unlink(p)
            else: open(p, "wb").write({"cortar": b[:len(b) // 2], "trocar": b[:-90] + bytes(90), "vazio": b""}[estrago])
            a = C.Arquivo(self.d, "programas", self.cod); self.assertIsNotNone(a.recuperado, estrago); self.assertEqual(C.Itens(a).segredo(x), b"1"); a.fechar()
        self.assertEqual(len(glob.glob(self.d + "/*.estragado-*")) > 0, True)

    def test_sem_copia_boa_nao_apaga_nem_cria(self):
        import shutil; shutil.rmtree(self.d + "/copias"); p = self.d + "/programas.kdbx"; open(p, "wb").write(b"lixo")
        with self.assertRaises(C.Estragado): C.Arquivo(self.d, "programas", self.cod)
        self.assertEqual(open(p, "rb").read(), b"lixo")

    def test_disco_cheio(self):
        a = self.abrir(); i = C.Itens(a); x = i.criar("um", {}, b"1"); antes = open(self.d + "/programas.kdbx", "rb").read(); real = os.fsync
        def cheio(fd): raise OSError(28, "cheio")
        os.fsync = cheio
        try:
            for f in (lambda: i.criar("dois", {}, b"2"), lambda: i.mudar(x, segredo=b"9"), lambda: i.apagar([x])):
                with self.assertRaises(C.ErroCofre): f()
        finally: os.fsync = real
        self.assertEqual(open(self.d + "/programas.kdbx", "rb").read(), antes); self.assertEqual((list(i.itens), i.segredo(x)), ([x], b"1")); self.assertEqual(glob.glob(self.d + "/*.novo-*"), [])
        i.criar("dois", {}, b"2"); self.assertEqual(len(i.itens), 2)

    def test_dois_ao_mesmo_tempo(self):
        self.abrir()
        with self.assertRaises(C.ErroCofre): C.Arquivo(self.d, "programas", self.cod)

    def test_morte_no_meio_da_gravacao(self):
        """Mata o processo em momentos variados. O arquivo sempre abre, com tudo o que foi confirmado."""
        prog = ("import sys; sys.path.insert(0,%r)\nfrom safe import cofre as C\nC.INTERVALO_COPIA=0\na=C.Arquivo(%r,'programas',%r); i=C.Itens(a)\n"
                "n=len(i.itens)\nwhile True:\n i.criar(str(n),{'n':str(n)},b'%%d'%%n); print(n,flush=True); n+=1\n" % (os.path.dirname(os.path.dirname(os.path.abspath(__file__))), self.d, self.cod))
        visto = -1
        for k in range(25):
            p = subprocess.Popen([sys.executable, "-c", prog], stdout=subprocess.PIPE); p.stdout.readline(); time.sleep(0.004 * k); p.send_signal(signal.SIGKILL)
            for l in p.stdout.read().split(): visto = max(visto, int(l))
            p.wait(); p.stdout.close(); a = C.Arquivo(self.d, "programas", self.cod); i = C.Itens(a); self.assertIsNone(a.recuperado); a.fechar()
            tem = {int(v["atributos"]["n"]) for v in i.itens.values()}; self.assertTrue(set(range(visto + 1)) <= tem, k)
        self.assertLessEqual(len(C.copias(self.d, "programas")), C.COPIAS)


if __name__ == "__main__":
    unittest.main(verbosity=1)
