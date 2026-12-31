import csv, io, json, os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pykeepass import PyKeePass
from safe import cofre as C, gerador as G, pessoal as P


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.c = C.Chaveiro(self.d + "/s").criar("s"); self.p = P.Pessoal(self.d + "/s", self.c)

    def tearDown(self): self.p.fechar()
    def de_novo(self): self.p.fechar(); self.p = P.Pessoal(self.d + "/s", self.c)
    def arq(self, nome, dados): c = f"{self.d}/{nome}"; open(c, "wb").write(dados if isinstance(dados, bytes) else dados.encode()); return c

    def test_criar_mudar_apagar_desfazer(self):
        i = self.p.criar(nome=" Loja ", site="https://www.loja.exemplo.com/entrar", usuario="ana", senha=" com espaço ", obs="a\nb <&> 🙂", codigo="JBSW Y3DP EHPK 3PXP", sensivel=True); self.de_novo()
        x = self.p.item(i); self.assertEqual((x["nome"], x["usuario"], x["obs"], x["nota"], x["tem_codigo"], x["sensivel"]), ("Loja", "ana", "a\nb <&> 🙂", False, True, True)); self.assertEqual(self.p.senha(i), " com espaço ")
        self.p.mudar(i, senha="nova"); self.p.mudar(i, favorito=True); self.de_novo(); self.assertEqual(self.p.senha(i), "nova"); self.assertTrue(self.p.item(i)["favorito"] and self.p.item(i)["sensivel"]); self.assertEqual([h.password for h in self.p._e(i).history], [" com espaço "])
        for k in range(14): self.p.mudar(i, senha=f"s{k}")
        self.assertLessEqual(len(self.p._e(i).history), 11); self.p.mudar(i, codigo=""); self.assertFalse(self.p.item(i)["tem_codigo"])
        self.p.apagar(i); self.assertEqual(self.p.listar("tudo"), []); self.assertEqual(self.p.saude(), ([], 0)); self.assertEqual(self.p.desfazer(), i); self.de_novo(); self.assertEqual(self.p.senha(i), "s13"); self.assertIsNone(self.p.desfazer())

    def test_lista_nao_leva_senha(self):
        self.p.criar(nome="x", senha="SEGREDO", codigo="JBSWY3DPEHPK3PXP"); self.assertNotIn("SEGREDO", repr(self.p.listar("tudo"))); self.assertNotIn("JBSW", repr(self.p.listar("tudo")))

    def test_busca_e_grupos(self):
        self.p.criar(nome="Água da cidade", usuario="ana"); self.p.criar(nome="Banco", site="banco.exemplo.com", senha="x"); self.p.criar(nome="Cofre da casa", obs="12-34", nota=True)
        self.assertEqual([i["nome"] for i in self.p.listar("tudo", "ÁGUA")], ["Água da cidade"]); self.assertEqual(self.p.listar("tudo", "12-34"), []); self.assertEqual(self.p.contar(), {"senhas": 2, "notas": 1, "codigos": 0, "favoritos": 0})

    def test_codigo_de_6_digitos(self):
        self.assertEqual(P.codigo_agora("otpauth://totp/x?secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ&digits=8", 59), ("94287082", 1))  # do próprio padrão, RFC 6238
        for ruim in ("abc", "!!!!!!!!!!", "otpauth://hotp/x?secret=GEZDGNBVGY3TQOJQ&counter=1", "otpauth://totp/x", "https://x"):
            with self.assertRaises(C.ErroCofre): P.segredo_do_codigo(ruim)
        self.assertEqual(P.segredo_puro(P.segredo_do_codigo("jbsw y3dp-ehpk 3pxp")), "JBSWY3DPEHPK3PXP")

    def test_endereco(self):
        self.assertEqual(P.endereco("loja.exemplo.com"), "https://loja.exemplo.com")
        for r in ("javascript:alert(1)", "file:///etc/passwd", "", "x y.com", "ftp://a.b"): self.assertIsNone(P.endereco(r), r)

    def test_recusas(self):
        for v in ({}, {"nome": "  "}, {"nome": "a\0b"}, {"nome": "x", "codigo": "zz"}):
            with self.assertRaises(C.ErroCofre): self.p.criar(**v)
        self.assertEqual(self.p.listar("tudo"), [])

    def test_disco_cheio(self):
        i = self.p.criar(nome="x", senha="a"); real = C.gravar
        def cheio(*a): raise OSError(28, "cheio")
        C.gravar = cheio
        try:
            for f in (lambda: self.p.mudar(i, senha="b"), lambda: self.p.apagar(i), lambda: self.p.criar(nome="y")):
                with self.assertRaises(C.ErroCofre): f()
        finally: C.gravar = real
        self.assertEqual((self.p.senha(i), len(self.p.listar("tudo"))), ("a", 1)); self.p.mudar(i, senha="c"); self.de_novo(); self.assertEqual(self.p.senha(i), "c")

    def test_saude(self):
        s = G.palavras(6)[0]; self.p.criar(nome="fraca", senha="ana1234"); [self.p.criar(nome=f"r{k}", senha=s) for k in (1, 2)]; self.p.criar(nome="boa", senha=G.letras(24)[0]); self.p.criar(nome="nota", obs="x", nota=True); self.p.criar(nome="sem cadeado", site="http://a.exemplo.com", senha=G.letras(24)[0])
        r, n = self.p.saude(); self.assertEqual(([(i["nome"], k) for i, _m, k in r], n), ([("fraca", 1), ("r1", 2), ("r2", 2), ("sem cadeado", 2)], 5))

    def test_abre_no_keepass_comum(self):
        self.p.criar(nome="Loja", usuario="ana", senha="x", codigo="JBSWY3DPEHPK3PXP"); b = self.p.arq.exportar("senha do pendrive"); e = PyKeePass(io.BytesIO(b), password="senha do pendrive").entries[0]; self.assertEqual((e.title, e.username, e.password), ("Loja", "ana", "x")); self.assertTrue(e.otp.startswith("otpauth://totp/"))
        c = self.arq("x.kdbx", b)
        with self.assertRaises(P.PedeSenha): P.ler_arquivo(c)
        with self.assertRaises(C.SenhaErrada): P.ler_arquivo(c, "errada")
        self.assertEqual(self.p.importar(P.ler_arquivo(c, "senha do pendrive")), (0, 1))

    def test_importar(self):
        chrome = 'name,url,username,password,note\nLoja,https://loja.exemplo.com/,ana,"a,""b",\nLoja,https://loja.exemplo.com/,ana,"a,""b",\n,https://outra.exemplo.com/,bia,çé,oi\n,,,,\n'; self.assertEqual(self.p.importar(P.ler_arquivo(self.arq("c.csv", chrome))), (2, 1)); self.assertEqual([(i["nome"], self.p.senha(i["id"])) for i in self.p.listar()], [("Loja", 'a,"b'), ("outra.exemplo.com", "çé")])
        fire = '"url","username","password","httpRealm","formActionOrigin","guid","timeCreated"\n"https://f.exemplo.com","u","p","","","{1}","1"\n'; self.assertEqual(self.p.importar(P.ler_arquivo(self.arq("f.csv", fire))), (1, 0))
        bw = {"encrypted": False, "items": [{"type": 1, "name": "BW", "favorite": True, "notes": "n", "fields": [{"name": "pin", "value": "9"}], "login": {"uris": [{"uri": "https://b.exemplo.com"}], "username": "u", "password": "p", "totp": "steam://zz"}}, {"type": 2, "name": "Nota", "notes": "só texto"}, {"type": 3, "name": "Cartão", "card": {"brand": "X"}}]}
        self.assertEqual(self.p.importar(P.ler_arquivo(self.arq("b.json", json.dumps(bw)))), (3, 0)); i = self.p.listar("favoritos")[0]; self.assertIn("steam://zz", i["obs"]); self.assertIn("pin: 9", i["obs"]); self.assertEqual(len(self.p.listar("notas")), 2)
        for nome, x in (("a", b"\0\1\2"), ("b", "a,b\n1,2"), ("c", "{"), ("d", '{"items": 3}'), ("e", ""), ("f", b"\x03\xd9\xa2\x9a lixo"), ("g", json.dumps({"encrypted": True, "items": []})), ("h", '"password","url"\n"aberta')):
            with self.assertRaises(C.ErroCofre, msg=nome): P.ler_arquivo(self.arq(nome, x), "s")

    def test_exportar_sem_protecao_volta_igual(self):
        self.p.criar(nome="Loja, a", site="a.exemplo.com", usuario="u\"1", senha="=1+1", obs="l1\nl2", codigo="JBSWY3DPEHPK3PXP"); v = P.ler_arquivo(self.arq("e.csv", self.p.sem_protecao()))[0]; self.assertEqual((v["nome"], v["usuario"], v["senha"], v["obs"]), ("Loja, a", 'u"1', "=1+1", "l1\nl2")); self.assertEqual(P.segredo_puro(v["codigo"]), "JBSWY3DPEHPK3PXP")

    def test_gerador(self):
        self.assertEqual(len({G.palavras()[0] for _ in range(500)}), 500); self.assertTrue(G.palavras()[0].isascii()); self.assertGreaterEqual(G.nivel(G.palavras(5)[1])[0], 3); self.assertEqual(G.nivel(G.letras(20)[1])[0], 4)
        for n in (8, 40):
            s, _b = G.letras(n); self.assertTrue(any(c.isdigit() for c in s) and any(c in G.SIMBOLOS for c in s) and len(s) == n)
        for s in ("123456", "senha123", "ana2010", "aaaaaaaaaaaaaaaaaaaa", ""): self.assertEqual(G.nivel(G.bits(s, "ana"))[0], 1, s)

    def test_mil_itens(self):
        self.p.criar_varios([{"nome": f"n{k}", "senha": G.letras(20)[0], "usuario": "u"} for k in range(1000)]); a = time.time(); self.p.listar("senhas", "n9"); b = time.time(); self.p.saude(); c = time.time(); self.p.mudar(self.p.listar()[0]["id"], senha="z"); print("\n1000 itens: listar %.2f, saúde %.2f, mudar %.2f" % (b - a, c - b, time.time() - c))


if __name__ == "__main__": unittest.main(verbosity=1, warnings="ignore")
