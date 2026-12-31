#!/usr/bin/env bash
# Gera dist/gurim-safe_VERSAO_all.deb. Duas gerações da mesma fonte dão o mesmo arquivo.
set -euo pipefail
umask 022
cd "$(dirname "${BASH_SOURCE[0]}")"
nome=gurim-safe
versao=$(sed -n 's/^Version: //p' empacotamento/control)
[[ $(sed -n "1s/^$nome (\(.*\)) .*/\1/p" empacotamento/changelog) == "$versao" ]] || { echo "versão do changelog diferente do pacote"; exit 1; }
grep -Fq "\"$versao\"" safe/__init__.py || { echo "versão do programa diferente do pacote"; exit 1; }
SOURCE_DATE_EPOCH=$(date -d "$(sed -n 's/^ -- .*>  //p' empacotamento/changelog | head -1)" +%s)
export SOURCE_DATE_EPOCH LC_ALL=C.UTF-8
mkdir -p dist
p=$(mktemp -d "dist/.$nome.XXXXXX"); trap 'rm -rf -- "$p"' EXIT
b="$p/usr/lib/$nome"; s="$p/usr/share"
install -Dm755 bin/gurim-safe "$p/usr/bin/gurim-safe"
install -Dm755 -t "$b" bin/gurim-safed bin/entrada
install -Dm644 -t "$b/safe" safe/*.py
install -Dm644 -t "$s/$nome/icones" icones/*
install -Dm644 dados/gurim-safe.svg "$s/icons/hicolor/scalable/apps/gurim-safe.svg"
install -Dm644 sistema/cloud.gurimos.Safe.desktop "$s/applications/cloud.gurimos.Safe.desktop"
install -Dm644 sistema/cloud.gurimos.Safe.service "$s/dbus-1/services/cloud.gurimos.Safe.service"
install -Dm644 sistema/pam-config "$s/pam-configs/$nome"
install -Dm644 sistema/gurim-safe.service "$p/usr/lib/systemd/user/gurim-safe.service"
install -d "$p/usr/lib/systemd/user/graphical-session-pre.target.wants"
ln -s ../gurim-safe.service "$p/usr/lib/systemd/user/graphical-session-pre.target.wants/gurim-safe.service"
install -Dm644 empacotamento/copyright "$s/doc/$nome/copyright"
gzip -9n -c empacotamento/changelog > "$s/doc/$nome/changelog.gz"
python3 -I - "$b" <<'P'
import ast, pathlib, sys
for f in pathlib.Path(sys.argv[1]).rglob("*"):
    if f.is_file():
        ast.parse(f.read_text(), str(f))
P
mkdir -p "$p/DEBIAN"
install -m755 empacotamento/postinst empacotamento/prerm "$p/DEBIAN/"
tam=$(find "$p/usr" -type f -printf '%s\n' | awk '{s+=int(($1+1023)/1024)} END{print s}')
sed "/^Architecture:/a Installed-Size: $tam" empacotamento/control > "$p/DEBIAN/control"
(cd "$p" && find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum) > "$p/DEBIAN/md5sums"
chmod 644 "$p/DEBIAN/"{control,md5sums}; chmod -R u=rwX,go=rX "$p"
find "$p" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group -Zxz --build "$p" "dist/${nome}_${versao}_all.deb" >/dev/null
sha256sum "dist/${nome}_${versao}_all.deb"
