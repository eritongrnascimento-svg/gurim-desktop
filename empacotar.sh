#!/usr/bin/env bash
# Gera dist/gurim-desktop_VERSAO_amd64.deb. Baixa o Umbriel, o wlroots e o portal de captura nos commits fixados em fontes.sh.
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
baixar portal "$PORTAL_URL" "$PORTAL_TAG" "$PORTAL_COMMIT"
# As mudanças do Gurim no compositor, sempre a partir do código original limpo.
# Só o arquivo que mudou é recompilado. Para publicar, sempre com LIMPO=1: começa do zero.
[ -z "${LIMPO:-}" ] || rm -rf trabalho/{wl,b-wl,b-um,b-portal,f-umbriel,f-wlroots}
rm -rf trabalho/um
for f in umbriel wlroots; do python3 fonte.py "trabalho/$f" "$f/gurim.patch" "trabalho/f-$f"; done
export CFLAGS="-ffile-prefix-map=$raiz/trabalho=/fonte" CXXFLAGS="-ffile-prefix-map=$raiz/trabalho=/fonte"
# Prefixo do sistema, para a pasta de quem compilou não ficar gravada na biblioteca; só o arquivo do pkg-config aponta para cá.
# O modo automático do wlroots pode aceitar um compositor só para tela virtual.
# Exigir os recursos da sessão física e conferir também as árvores já configuradas.
[ -d trabalho/b-wl ] || meson setup trabalho/b-wl trabalho/f-wlroots --prefix=/usr --libdir=lib --buildtype=release -Dexamples=false -Dwerror=false \
  -Dbackends=drm,libinput,x11 -Dsession=enabled -Dxwayland=enabled -Drenderers=gles2,vulkan \
  -Dallocators=gbm,udmabuf -Dcolor-management=enabled
rm -rf trabalho/wl trabalho/wl-usr
DESTDIR=$raiz/trabalho/wl-usr ninja -C trabalho/b-wl install
mv trabalho/wl-usr/usr trabalho/wl; rmdir trabalho/wl-usr
for recurso in DRM_BACKEND LIBINPUT_BACKEND SESSION GBM_ALLOCATOR GLES2_RENDERER VULKAN_RENDERER XWAYLAND COLOR_MANAGEMENT; do
  grep -Fxq "#define WLR_HAS_$recurso 1" trabalho/wl/include/wlroots-0.20/wlr/config.h || {
    echo "wlroots sem $recurso. Confira as dependências e refaça com LIMPO=1." >&2
    exit 1
  }
done
sed -i "s#^prefix=.*#prefix=$raiz/trabalho/wl#" trabalho/wl/lib/pkgconfig/wlroots-0.20.pc
export PKG_CONFIG_PATH="$raiz/trabalho/wl/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
# Tudo do compositor fica em /usr/lib/gurim-desktop, sem se misturar com outro wlroots ou Umbriel do sistema.
[ -d trabalho/b-um ] || meson setup trabalho/b-um trabalho/f-umbriel --prefix=/usr/lib/gurim-desktop --libdir=lib --buildtype=release -Dtests=disabled -Dinit=systemd \
  -Dcpp_link_args=-Wl,-rpath,/usr/lib/gurim-desktop/lib
DESTDIR=$raiz/trabalho/um ninja -C trabalho/b-um install
# O portal de captura, sem mudança nenhuma no código. Só a sessão do Gurim usa este; o do sistema fica como está.
[ -z "$(git -C trabalho/portal status --porcelain)" ] || { echo "portal: a cópia baixada foi alterada"; exit 1; }
[ -d trabalho/b-portal ] || meson setup trabalho/b-portal trabalho/portal --prefix=/usr --buildtype=release -Dsd-bus-provider=libsystemd -Dman-pages=disabled
ninja -C trabalho/b-portal
p=$(mktemp -d "dist/.$nome.XXXXXX"); trap 'rm -rf -- "$p"' EXIT
b="$p/usr/lib/$nome"; o="trabalho/um/usr/lib/$nome"
install -Dm755 -s "$o/bin/umbriel" "$b/bin/umbriel"
install -Dm755 "$o/bin/start-umbriel" "$b/bin/start-umbriel"
install -Dm755 -s trabalho/b-portal/xdg-desktop-portal-wlr "$b/bin/xdg-desktop-portal-wlr"
install -Dm644 -s trabalho/wl/lib/libwlroots-0.20.so "$b/lib/libwlroots-0.20.so"
nm -D --defined-only "$b/lib/libwlroots-0.20.so" | awk '$NF == "wlr_drm_backend_create" { drm=1 } END { exit !drm }' || {
  echo "Biblioteca final sem suporte DRM para a tela física. Pacote recusado." >&2
  exit 1
}
cp -r "$o/share" "$b/share"; rm -rf "$b/share/wayland-sessions"
install -m755 sessao/grade sessao/posicoes sessao/sessao sessao/preparar sessao/escolher-arquivos sessao/escolher-tela sessao/bandeja sessao/bloquear sessao/carteira sessao/ponte sessao/aparelhos sessao/sair sessao/copiados sessao/mesa sessao/sem-plasma sessao/aquecer sessao/avisos sessao/pedir-senha sessao/aplicativos sessao/visao-geral sessao/abrir-app sessao/cortina sessao/abriu sessao/impressao "$b/"
install -Dm755 reparar.sh "$p/usr/bin/gurim-desktop-reparar"
install -m644 sessao/papeis.py sessao/ponteiros.py sessao/posicoes.py sessao/tile.py sessao/visual.py sessao/bloqueio.py sessao/ilharc.py sessao/layouts.py sessao/destaque.py "$b/"
# A tela de bloqueio tem programa próprio: só um arquivo do administrador pode ser autorizado a trancar a tela.
gcc -O2 -Wall -fPIE -pie -Wl,-z,relro,-z,now -s -o "$b/tela-bloqueio" sessao/tela-bloqueio.c -Wl,--no-as-needed -l:libgtk4-layer-shell.so.0 -l:libpython3.14.so.1.0
chmod 755 "$b/tela-bloqueio"
bash tema/instalar.sh "$p/usr/share/$nome/ocultar"
# Um @import para arquivo que não existe deixa os apps GTK sem tema nenhum, e sem aviso na tela.
for f in $(grep -rhoP '@import url\("file://\K[^"]+' "$p/usr/share/$nome/ocultar/themes" | sort -u); do
  [ -s "$f" ] || { echo "tema: $f não existe (pacotes breeze-gtk-theme e gurim-comum)"; exit 1; }
done
install -Dm755 -t "$b/comandos" sessao/comandos/*
# Os dez ponteiros, desenhados na hora. O "Gurim" de sempre já vem no sistema.
mkdir -p "$p/usr/share/icons"; python3 ponteiros/gerar.py "$p/usr/share/icons"
# O painel e a busca dele só existem nesta sessão: ficam na pasta que só ela lê.
install -m755 painel/configuracoes "$b/"
python3 painel/gerar-ajustes.py; install -Dm644 painel/ajustes.json "$p/usr/share/$nome/ajustes.json"
install -Dm644 painel/krunnerrc "$p/usr/share/$nome/ajustes/krunnerrc"
install -Dm644 painel/io.github.gurim.ConfiguracoesGDE.desktop -t "$p/usr/share/applications"
install -Dm644 painel/systemsettings.desktop "$p/usr/share/$nome/ocultar/applications/systemsettings.desktop"
install -Dm644 -t "$p/usr/share/$nome/ocultar/applications" sessao/gurim-desktop-aplicativos.desktop sessao/gurim-desktop-impressao.desktop
install -Dm644 sessao/nvidia-settings.desktop "$p/usr/share/$nome/ocultar/applications/nvidia-settings.desktop"
install -Dm644 sessao/gurim-visao-geral.desktop "$p/usr/share/$nome/ocultar/applications/gurim-visao-geral.desktop"
install -Dm644 -t "$p/usr/share/$nome/icones" sessao/icones/*.svg
install -Dm644 -t "$p/usr/share/$nome/entrada" sessao/entrada/*
install -Dm644 -t "$p/usr/share/icons/hicolor/scalable/apps" sessao/gurim-desktop.svg sessao/gurim-visao-geral.svg sessao/gurim-visao-geral-symbolic.svg
install -Dm644 painel/gurim-ajustes.desktop "$p/usr/share/$nome/ocultar/krunner/dbusplugins/gurim-ajustes.desktop"
# Liga a oferta dos apps do Gurim na primeira entrada. Sem este arquivo ela nunca abre.
printf 'Com este arquivo, a primeira entrada oferece os apps do Gurim que faltam.\n' | install -Dm644 /dev/stdin "$p/usr/share/$nome/oferecer-apps"
# Quem pode ver janelas, fotografar a tela e ler o que foi copiado. Só o administrador muda.
install -Dm644 sessao/autorizados "$p/usr/share/$nome/autorizados"
install -Dm644 -t "$p/usr/share/applications" sessao/io.github.gurim.Desktop.Arquivos.desktop sessao/io.github.gurim.Desktop.Tela.desktop
install -Dm644 sessao/umbriel.toml "$p/usr/share/$nome/umbriel.toml"
install -Dm644 sessao/gurim-desktop.desktop "$p/usr/share/wayland-sessions/gurim-desktop.desktop"
install -Dm644 sessao/gurim-portals.conf "$p/usr/share/xdg-desktop-portal/gurim-portals.conf"
install -Dm644 sessao/umbriel-portals.conf "$p/usr/share/xdg-desktop-portal/umbriel-portals.conf"
# De novo na pasta que só esta sessão lê: o Gurim Files escreve um kde-portals.conf em /etc/xdg, que ganharia do de cima
# e deixaria a sessão sem gravar nem compartilhar a tela.
install -Dm644 sessao/gurim-portals.conf "$p/usr/share/$nome/ajustes/xdg-desktop-portal/gurim-portals.conf"
install -Dm644 sessao/umbriel-portals.conf "$p/usr/share/$nome/ajustes/xdg-desktop-portal/umbriel-portals.conf"
install -Dm644 sessao/portal-wlr.conf "$p/etc/xdg/xdg-desktop-portal-wlr/Gurim"
install -Dm644 sessao/portal-wlr.conf "$p/etc/xdg/xdg-desktop-portal-wlr/umbriel"
u="$p/usr/lib/systemd/user"
install -Dm644 -t "$u" sessao/umbriel.service sessao/gurim-desktop-{cortina,fundo,mesa,arquivos,aquecer,senha,senha-reserva,aplicativos,bandeja,bloqueio,carteira,ponte,aparelhos,impressao}.service
# Peças que a sessão liga e religa sozinha: papel de parede, ícones da bandeja e pedidos de senha.
install -d "$u/umbriel-session.target.wants"
# A senha-reserva só entra se a do Gurim falhar.
for s in cortina mesa arquivos aquecer aplicativos senha bandeja bloqueio carteira ponte aparelhos impressao; do ln -s "../gurim-desktop-$s.service" "$u/umbriel-session.target.wants/gurim-desktop-$s.service"; done
# Itens automáticos que mexem no Plasma: ficam parados nesta sessão.
for s in gurim-layout gurim-layout-vigia gurim-dock gurim-desempenho gurim-captura-atalhos org.kde.plasma-fallback-session-restore; do
  install -Dm644 sessao/so-no-plasma.conf "$u/app-$(systemd-escape "$s")@autostart.service.d/gurim-desktop.conf"
done
# Itens que só servem ao Plasma: somem dos menus nesta sessão, sem desinstalar nem mudar o Plasma.
# O fundo do login fica no painel; o gammastep é a peça da luz noturna, não um app.
for s in io.github.gurim.ConfiguracoesGDE foot footclient foot-server gammastep gammastep-indicator io.github.gurim.LoginFundo kdesystemsettings org.kde.kwalletmanager org.kde.bluedevilwizard org.kde.bluedevilsendfile org.kde.kinfocenter org.kde.kmenuedit; do
  printf '[Desktop Entry]\nType=Application\nName=%s\nExec=true\nNoDisplay=true\n' "$s" | install -Dm644 /dev/stdin "$p/usr/share/$nome/ocultar/applications/$s.desktop"
done
install -Dm644 -t "$u" trabalho/f-umbriel/data/umbriel-session.target trabalho/f-umbriel/data/umbriel-shutdown.target
install -Dm644 sessao/ilha-depois-do-umbriel.conf "$u/ilha.service.d/gurim-desktop.conf"
d="$p/usr/share/doc/$nome"
install -Dm644 empacotamento/copyright "$d/copyright"
gzip -9n -c empacotamento/changelog > "$d/changelog.gz"
t="$p/t"; mkdir -p "$t/debian"; printf 'Source: %s\n\nPackage: %s\nArchitecture: any\n' $nome $nome > "$t/debian/control"
printf 'libwlroots 0.20\n' > "$t/debian/shlibs.local" # vai dentro do próprio pacote
libs=$(cd "$t" && dpkg-shlibdeps -O -l"$raiz/$b/lib" "$raiz/$b/bin/umbriel" "$raiz/$b/bin/xdg-desktop-portal-wlr" "$raiz/$b/lib/libwlroots-0.20.so" | sed -n 's/^shlibs:Depends=//p')
rm -r "$t"
[[ $libs == *libinput10* && $libs == *libpipewire* ]] || { echo "não achei as dependências do programa"; exit 1; }
mkdir -p "$p/DEBIAN"
printf '/etc/xdg/xdg-desktop-portal-wlr/%s\n' Gurim umbriel > "$p/DEBIAN/conffiles"
tam=$(find "$p/usr" -type f -printf '%s\n' | awk '{s+=int(($1+1023)/1024)} END{print s}')
sed "s/@SHLIBS@/$libs/; /^Architecture:/a Installed-Size: $tam" empacotamento/control > "$p/DEBIAN/control"
(cd "$p" && find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum | sed '/^\\/{s/^.//; s/\\\\/\\/g}') > "$p/DEBIAN/md5sums"
chmod 644 "$p/DEBIAN/"*; chmod -R u=rwX,go=rX "$p"
find "$p" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group -Zxz --build "$p" "dist/${nome}_${versao}_amd64.deb" >/dev/null
sha256sum "dist/${nome}_${versao}_amd64.deb"
