#!/usr/bin/env bash
# Gera dist/gurim-desktop_VERSAO_amd64.deb. Baixa o Umbriel e o wlroots nos commits fixados em fontes.sh.
# Dependências de compilação: ver README.md.
set -euo pipefail
umask 022
cd "$(dirname "${BASH_SOURCE[0]}")"
. ./fontes.sh
nome=gurim-desktop raiz=$PWD
versao=$(sed -n 's/^Version: //p' empacotamento/control)
[[ $(sed -n "1s/^$nome (\(.*\)) .*/\1/p" empacotamento/changelog) == "$versao" ]] || { echo "versão do changelog diferente do pacote"; exit 1; }
SOURCE_DATE_EPOCH=$(date -d "$(sed -n 's/^ -- .*>  //p' empacotamento/changelog | head -1)" +%s)
export SOURCE_DATE_EPOCH LC_ALL=C.UTF-8
baixar() { # pasta url tag commit
  [ -d "trabalho/$1/.git" ] || git clone -q --depth 1 -b "$3" "$2" "trabalho/$1"
  [[ $(git -C "trabalho/$1" rev-parse HEAD) == "$4" ]] || { echo "$1: o commit baixado não é o esperado"; exit 1; }
}
mkdir -p trabalho dist
baixar umbriel "$UMBRIEL_URL" "$UMBRIEL_TAG" "$UMBRIEL_COMMIT"
baixar wlroots "$WLROOTS_URL" "$WLROOTS_TAG" "$WLROOTS_COMMIT"
rm -rf trabalho/{wl,b-wl,b-um,um}
export CFLAGS="-ffile-prefix-map=$raiz/trabalho=/fonte" CXXFLAGS="-ffile-prefix-map=$raiz/trabalho=/fonte"
meson setup trabalho/b-wl trabalho/wlroots --prefix="$raiz/trabalho/wl" --libdir=lib --buildtype=release -Dexamples=false -Dwerror=false
ninja -C trabalho/b-wl install
export PKG_CONFIG_PATH=$raiz/trabalho/wl/lib/pkgconfig
# Tudo do compositor fica em /usr/lib/gurim-desktop, sem se misturar com outro wlroots ou Umbriel do sistema.
meson setup trabalho/b-um trabalho/umbriel --prefix=/usr/lib/gurim-desktop --libdir=lib --buildtype=release -Dtests=disabled -Dinit=systemd \
  -Dcpp_link_args=-Wl,-rpath,/usr/lib/gurim-desktop/lib
DESTDIR=$raiz/trabalho/um ninja -C trabalho/b-um install
p=$(mktemp -d "dist/.$nome.XXXXXX"); trap 'rm -rf -- "$p"' EXIT
b="$p/usr/lib/$nome"; o="trabalho/um/usr/lib/$nome"
install -Dm755 -s "$o/bin/umbriel" "$b/bin/umbriel"
install -Dm755 "$o/bin/start-umbriel" "$b/bin/start-umbriel"
install -Dm644 -s trabalho/wl/lib/libwlroots-0.20.so "$b/lib/libwlroots-0.20.so"
cp -r "$o/share" "$b/share"; rm -rf "$b/share/wayland-sessions"
install -m755 sessao/sessao sessao/preparar sessao/escolher-arquivos sessao/bandeja sessao/bloquear "$b/"
install -Dm644 -t "$p/usr/share/applications" sessao/io.github.gurim.Desktop.Arquivos.desktop
install -Dm644 sessao/umbriel.toml "$p/usr/share/$nome/umbriel.toml"
install -Dm644 sessao/gurim-desktop.desktop "$p/usr/share/wayland-sessions/gurim-desktop.desktop"
install -Dm644 sessao/umbriel-portals.conf "$p/usr/share/xdg-desktop-portal/umbriel-portals.conf"
u="$p/usr/lib/systemd/user"
install -Dm644 -t "$u" sessao/umbriel.service sessao/gurim-desktop-{fundo,arquivos,senha,bandeja,bloqueio}.service
# Peças que a sessão liga e religa sozinha: papel de parede, ícones da bandeja e pedidos de senha.
install -d "$u/umbriel-session.target.wants"
for s in fundo arquivos senha bandeja bloqueio; do ln -s "../gurim-desktop-$s.service" "$u/umbriel-session.target.wants/gurim-desktop-$s.service"; done
# Itens que só servem ao Plasma: somem dos menus nesta sessão, sem desinstalar nem mudar o Plasma.
for s in kdesystemsettings systemsettings gurim-layout org.kde.kinfocenter org.kde.kmenuedit; do
  printf '[Desktop Entry]\nType=Application\nName=%s\nExec=true\nNoDisplay=true\n' "$s" | install -Dm644 /dev/stdin "$p/usr/share/$nome/ocultar/applications/$s.desktop"
done
install -Dm644 -t "$u" trabalho/umbriel/data/umbriel-session.target trabalho/umbriel/data/umbriel-shutdown.target
install -Dm644 sessao/ilha-depois-do-umbriel.conf "$u/ilha.service.d/gurim-desktop.conf"
d="$p/usr/share/doc/$nome"
install -Dm644 empacotamento/copyright "$d/copyright"
gzip -9n -c empacotamento/changelog > "$d/changelog.gz"
t="$p/t"; mkdir -p "$t/debian"; printf 'Source: %s\n\nPackage: %s\nArchitecture: any\n' $nome $nome > "$t/debian/control"
printf 'libwlroots 0.20\n' > "$t/debian/shlibs.local" # vai dentro do próprio pacote
libs=$(cd "$t" && dpkg-shlibdeps -O -l"$raiz/$b/lib" "$raiz/$b/bin/umbriel" "$raiz/$b/lib/libwlroots-0.20.so" | sed -n 's/^shlibs:Depends=//p')
rm -r "$t"
[[ $libs == *libinput10* ]] || { echo "não achei as dependências do programa"; exit 1; }
mkdir -p "$p/DEBIAN"
tam=$(find "$p/usr" -type f -printf '%s\n' | awk '{s+=int(($1+1023)/1024)} END{print s}')
sed "s/@SHLIBS@/$libs/; /^Architecture:/a Installed-Size: $tam" empacotamento/control > "$p/DEBIAN/control"
(cd "$p" && find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum) > "$p/DEBIAN/md5sums"
chmod 644 "$p/DEBIAN/"*; chmod -R u=rwX,go=rX "$p"
find "$p" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group -Zxz --build "$p" "dist/${nome}_${versao}_amd64.deb" >/dev/null
sha256sum "dist/${nome}_${versao}_amd64.deb"
