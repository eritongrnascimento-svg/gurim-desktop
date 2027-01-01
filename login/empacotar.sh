#!/usr/bin/env bash
# Gera dist/gurim-login_VERSAO_all.deb. Não compila nada.
set -euo pipefail
umask 022
cd "$(dirname "${BASH_SOURCE[0]}")"
nome=gurim-login
versao=$(sed -n 's/^Version: //p' empacotamento/control)
[[ $(sed -n "1s/^$nome (\(.*\)) .*/\1/p" empacotamento/changelog) == "$versao" ]] || { echo "versão do changelog diferente do pacote"; exit 1; }
SOURCE_DATE_EPOCH=$(date -d "$(sed -n 's/^ -- .*>  //p' empacotamento/changelog | head -1)" +%s); export SOURCE_DATE_EPOCH LC_ALL=C.UTF-8
mkdir -p ../dist; p=$(mktemp -d "../dist/.$nome.XXXXXX"); trap 'rm -rf -- "$p"' EXIT
install -Dm644 empacotamento/copyright "$p/usr/share/doc/$nome/copyright"
gzip -9n -c empacotamento/changelog > "$p/usr/share/doc/$nome/changelog.gz"
install -Dm755 gurim-login "$p/usr/bin/gurim-login"
install -d "$p/usr/share/sddm/themes/gurim-login"; cp -r tema/. "$p/usr/share/sddm/themes/gurim-login/"
ln -s /var/lib/gurim-login/theme.conf.user "$p/usr/share/sddm/themes/gurim-login/theme.conf.user"
install -Dm755 -t "$p/usr/lib/gurim-login" gurim-login-tema gurim-login-servico gurim-login-imagem gurim-login-fundo gurim-login-prova gurim-manutencao gurim-carregamento
install -Dm644 -t "$p/usr/share/plymouth/themes/gurim-voo" carregamento/*
install -Dm644 -t "$p/usr/share/wayland-sessions" zz-gurim-manutencao.desktop
install -Dm644 -t "$p/usr/share/applications" io.github.gurim.LoginFundo.desktop
install -Dm644 -t "$p/usr/lib/systemd/system" gurim-login.socket gurim-login@.service gurim-login-prova.service gurim-login-confirma.service
u="$p/usr/lib/systemd/user"; install -Dm644 -t "$u" gurim-login-tema.path gurim-login-tema.service
install -d "$u/default.target.wants"; for f in path service; do ln -s "../gurim-login-tema.$f" "$u/default.target.wants/gurim-login-tema.$f"; done
install -d "$p/DEBIAN"; install -m755 -t "$p/DEBIAN" empacotamento/{postinst,prerm,postrm}
tam=$(find "$p/usr" -type f -printf '%s\n' | awk '{s+=int(($1+1023)/1024)} END{print s}')
sed "/^Architecture:/a Installed-Size: $tam" empacotamento/control > "$p/DEBIAN/control"
(cd "$p" && find usr -type f -print0 | sort -z | xargs -0 md5sum) > "$p/DEBIAN/md5sums"; chmod 644 "$p/DEBIAN/"{control,md5sums}
chmod -R u=rwX,go=rX "$p"; find "$p" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group -Zxz --build "$p" "../dist/${nome}_${versao}_all.deb" >/dev/null
sha256sum "../dist/${nome}_${versao}_all.deb"
