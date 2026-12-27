#!/usr/bin/env bash
# Gera dist/gurim-pin_VERSAO_all.deb. Não compila nada.
set -euo pipefail
umask 022
cd "$(dirname "${BASH_SOURCE[0]}")"
nome=gurim-pin
versao=$(sed -n 's/^Version: //p' empacotamento/control)
[[ $(sed -n "1s/^$nome (\(.*\)) .*/\1/p" empacotamento/changelog) == "$versao" ]] || { echo "versão do changelog diferente do pacote"; exit 1; }
SOURCE_DATE_EPOCH=$(date -d "$(sed -n 's/^ -- .*>  //p' empacotamento/changelog | head -1)" +%s); export SOURCE_DATE_EPOCH LC_ALL=C.UTF-8
mkdir -p ../dist; p=$(mktemp -d "../dist/.$nome.XXXXXX"); trap 'rm -rf -- "$p"' EXIT
install -Dm755 gurim-pin "$p/usr/bin/gurim-pin"
install -Dm755 -t "$p/usr/lib/$nome" gurim-pin-servico conferir pam
install -Dm644 -t "$p/usr/lib/systemd/system" gurim-pin.socket gurim-pin@.service
install -Dm644 -t "$p/usr/share/polkit-1/actions" io.github.gurim.pin.policy
install -Dm644 empacotamento/copyright "$p/usr/share/doc/$nome/copyright"
gzip -9n -c empacotamento/changelog > "$p/usr/share/doc/$nome/changelog.gz"
install -d "$p/DEBIAN"; install -m755 -t "$p/DEBIAN" empacotamento/{postinst,prerm,postrm}
tam=$(find "$p/usr" -type f -printf '%s\n' | awk '{s+=int(($1+1023)/1024)} END{print s}')
sed "/^Architecture:/a Installed-Size: $tam" empacotamento/control > "$p/DEBIAN/control"
(cd "$p" && find usr -type f -print0 | sort -z | xargs -0 md5sum) > "$p/DEBIAN/md5sums"; chmod 644 "$p/DEBIAN/"{control,md5sums}
chmod 755 "$p"; find "$p" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group -Zxz --build "$p" "../dist/${nome}_${versao}_all.deb" >/dev/null
sha256sum "../dist/${nome}_${versao}_all.deb"
