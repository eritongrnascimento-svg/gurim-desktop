#!/usr/bin/env bash
# Gera dist/gurim-desktop-manager_VERSAO_all.deb. Duas gerações da mesma fonte dão o mesmo arquivo.
set -euo pipefail
umask 022
cd "$(dirname "${BASH_SOURCE[0]}")"
nome=gurim-desktop-manager
versao=$(sed -n 's/^Version: //p' empacotamento/control)
[[ $(sed -n "1s/^$nome (\(.*\)) .*/\1/p" empacotamento/changelog) == "$versao" ]] || { echo "versão do changelog diferente do pacote"; exit 1; }
python3 -I testes/regras.py >/dev/null || { echo "a regra das sessões falhou no teste"; exit 1; }
SOURCE_DATE_EPOCH=$(date -d "$(sed -n 's/^ -- .*>  //p' empacotamento/changelog | head -1)" +%s)
export SOURCE_DATE_EPOCH LC_ALL=C.UTF-8
mkdir -p dist
p=$(mktemp -d "dist/.$nome.XXXXXX"); trap 'rm -rf -- "$p"' EXIT
b="$p/usr/lib/$nome"; s="$p/usr/share"
install -Dm755 bin/gurim-desktop-manager "$p/usr/bin/gurim-desktop-manager"
install -Dm755 aplicar "$b/aplicar"
install -Dm644 -t "$b/gestor" gestor/*.py
install -Dm644 -t "$s/$nome/icones" icones/*
install -Dm644 -t "$s/$nome/dados" dados/gde.svg dados/plasma.svg
install -Dm644 -t "$s/$nome/dados/apps" dados/apps/*.svg
install -Dm644 dados/gurim-desktop-manager.svg "$s/icons/hicolor/scalable/apps/gurim-desktop-manager.svg"
install -Dm644 -t "$s/applications" sistema/cloud.gurimos.DesktopManager.desktop
install -Dm644 -t "$s/polkit-1/actions" sistema/cloud.gurimos.desktop-manager.policy
install -Dm644 -t "$p/usr/lib/systemd/system" sistema/gurim-desktop-manager.service sistema/gurim-desktop-manager-remover.service
install -Dm644 empacotamento/copyright "$s/doc/$nome/copyright"
gzip -9n -c empacotamento/changelog > "$s/doc/$nome/changelog.gz"
python3 -I - "$p/usr/bin/$nome" "$b/aplicar" "$b"/gestor/*.py <<'P'
import ast, sys
for f in sys.argv[1:]:
    ast.parse(open(f).read(), f)
P
mkdir -p "$p/DEBIAN"
install -m755 empacotamento/{postinst,prerm,postrm} "$p/DEBIAN/"
install -m644 empacotamento/triggers "$p/DEBIAN/"
tam=$(find "$p/usr" -type f -printf '%s\n' | awk '{s+=int(($1+1023)/1024)} END{print s}')
sed "/^Architecture:/a Installed-Size: $tam" empacotamento/control > "$p/DEBIAN/control"
(cd "$p" && find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum) > "$p/DEBIAN/md5sums"
chmod 644 "$p/DEBIAN/"{control,md5sums}; chmod -R u=rwX,go=rX "$p"
find "$p" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group -Zxz --build "$p" "dist/${nome}_${versao}_all.deb" >/dev/null
sha256sum "dist/${nome}_${versao}_all.deb"
