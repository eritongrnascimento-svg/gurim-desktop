#!/usr/bin/python3
"""fonte.py ORIGEM PATCH DESTINO: põe em DESTINO o código limpo com o patch, tocando só no que mudou (o resto não recompila)."""
import filecmp, os, shutil, subprocess, sys, tempfile
origem, remendo, para = map(os.path.abspath, sys.argv[1:])
with tempfile.TemporaryDirectory(dir=os.path.dirname(para)) as de:
    tar = subprocess.run(["git", "-C", origem, "archive", "HEAD"], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", de], input=tar, check=True)
    with open(remendo, "rb") as f:
        subprocess.run(["patch", "-s", "-p1", "--no-backup-if-mismatch"], cwd=de, stdin=f, check=True)
    def lista(raiz):
        return {os.path.relpath(os.path.join(p, a), raiz) for p, _, aa in os.walk(raiz) for a in aa}
    os.makedirs(para, exist_ok=True)
    novos = lista(de)
    for a in lista(para) - novos:
        os.remove(os.path.join(para, a))
    for a in novos:
        x, y = os.path.join(de, a), os.path.join(para, a)
        if os.path.islink(x) or not (os.path.exists(y) and filecmp.cmp(x, y, False)):
            os.makedirs(os.path.dirname(y), exist_ok=True)
            if os.path.lexists(y):
                os.remove(y)
            shutil.copy(x, y, follow_symlinks=False)
