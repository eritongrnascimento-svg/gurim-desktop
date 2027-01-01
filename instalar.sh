#!/usr/bin/env bash
# Instala o Gurim Desktop (beta) no Gurim OS, direto das versões publicadas no GitHub.
#
#   bash instalar.sh              instala ou atualiza, e liga a tela de login do Gurim
#   bash instalar.sh --sem-login  instala sem trocar a tela de login
#   bash instalar.sh --estado     mostra o que está instalado
#   bash instalar.sh --remover    volta à tela de login de antes e remove tudo
#   bash instalar.sh --de-novo    reinstala por cima, mesmo se já estiver nesta versão
#   Junto de qualquer uma: --sim  não pergunta antes de começar
#
# O Plasma continua instalado e igual. Nada é instalado sem conferir a assinatura oficial do Gurim.
set -euo pipefail
export LC_ALL=C.UTF-8

VERSAO=0.1.0-beta2.11
REPO=https://github.com/eritongrnascimento-svg/gurim-desktop
ORIGEM=$REPO/releases/download/v$VERSAO
DEB=${VERSAO/-/\~}
# O GitHub troca "~" por "." no nome dos arquivos.
ARQUIVOS=("gurim-desktop_${VERSAO/-/.}_amd64.deb" "gurim-login_${VERSAO/-/.}_all.deb" "gurim-pin_${VERSAO/-/.}_all.deb")
PACOTES=(gurim-desktop gurim-login gurim-pin)
CHAVE=BEDC89D70A28B88968CE73AA39DDA0BDBBB64621

diz() { printf '%s\n' "$@"; }
para() { printf '\nParei: %s\n' "$*" >&2; exit 1; }
versao_de() { dpkg-query -W -f '${db:Status-Status} ${Version}' "$1" 2>/dev/null | sed -n 's/^installed //p' || true; }

chave_publica() {
  cat <<'CHAVE'
-----BEGIN PGP PUBLIC KEY BLOCK-----

mDMEaxzB+BYJKwYBBAHaRw8BAQdApjFw6+wK1zUKXEW/F/xLpEaAFHTJ9uAlryAq
rju4Oqa0Ikd1cmltIE9UQSA8Z3VyaW1vc2xpbnV4QGdtYWlsLmNvbT6IlgQTFgoA
PhYhBL7cidcKKLiJaM5zqjndoL27tkYhBQJrHMH4AhsDBQkDwmcABQsJCAcCBhUK
CQgLAgQWAgMBAh4BAheAAAoJEDndoL27tkYh1DIBAOp9esvQ6WQfLcI2HTR4pCRT
B27a67qUis03CKfjb7eMAQCXtoybyEbftIXuQxKtkdMt6Ltlz8Xzxw+geSwDSz70
CA==
=c6xq
-----END PGP PUBLIC KEY BLOCK-----
CHAVE
}

pergunta() {
  [ "$sim" = 1 ] && return 0
  local r=
  { printf '\nContinuar? [S/n] ' && read -r r; } 2>/dev/null < /dev/tty > /dev/tty || para "não consegui perguntar. Rode num terminal ou use --sim."
  case $r in ''|s|S|sim|Sim|SIM) ;; *) diz "Nada foi mudado."; exit 0 ;; esac
}

estado() {
  local p v
  for p in "${PACOTES[@]}"; do v=$(versao_de "$p"); diz "$p: ${v:-não instalado}"; done
  if command -v gurim-login > /dev/null; then gurim-login estado; fi
}

remover() {
  local p tem=() sim_apt
  for p in "${PACOTES[@]}"; do [ -z "$(versao_de "$p")" ] || tem+=("$p"); done
  [ ${#tem[@]} -gt 0 ] || { diz "O Gurim Desktop não está instalado."; exit 0; }
  [ "${XDG_CURRENT_DESKTOP:-}" != Gurim:KDE ] || para "você está dentro do Gurim Desktop. Saia, entre pelo Plasma e rode de novo."
  [ -e /usr/bin/startplasma-wayland ] || para "o Plasma não está instalado. Remover agora deixaria o PC sem área de trabalho."
  sim_apt=$(apt-get -s remove "${tem[@]}" < /dev/null) || para "o apt recusou a remoção."
  while read -r p; do
    case " ${tem[*]} " in *" $p "*) ;; *) para "a remoção levaria junto o pacote $p." ;; esac
  done < <(sed -n 's/^Remv \([^ ]*\).*/\1/p' <<< "$sim_apt")
  diz "Vou remover: ${tem[*]}. Seus arquivos e o Plasma ficam como estão."
  pergunta
  sudo -v || para "sem a senha de administrador não dá para remover."
  if command -v gurim-login > /dev/null; then sudo gurim-login voltar; fi
  sudo env DEBIAN_FRONTEND=noninteractive apt-get remove -y "${tem[@]}" < /dev/null
  diz "" "Pronto. O Gurim Desktop saiu e a tela de login de antes voltou."
}

confere() { # pasta: assinatura oficial primeiro, depois o SHA-256 de cada arquivo
  local d=$1 a s
  chave_publica | gpg --batch --quiet --homedir "$d/gpg" --dearmor > "$d/chave.gpg" 2>/dev/null || para "não consegui ler a chave do Gurim."
  s=$(gpgv --status-fd 1 --keyring "$d/chave.gpg" "$d/SHA256SUMS.asc" "$d/SHA256SUMS" 2>/dev/null) || para "a assinatura não confere. Nada foi instalado."
  grep -Eq "^\[GNUPG:\] VALIDSIG .*\b$CHAVE\$" <<< "$s" || para "a assinatura é de outra chave. Nada foi instalado."
  # A versão também está assinada: ninguém troca a beta nova por uma antiga.
  grep -qxF "# gurim-desktop $VERSAO" "$d/SHA256SUMS" || para "a lista assinada é de outra versão. Nada foi instalado."
  for a in "${ARQUIVOS[@]}"; do
    [ "$(awk -v a="$a" '$2 == a' "$d/SHA256SUMS" | wc -l)" = 1 ] || para "$a não está na lista assinada."
    (cd "$d" && awk -v a="$a" '$2 == a' SHA256SUMS | sha256sum --check --status) || para "$a chegou diferente do original. Nada foi instalado."
  done
}

instalar() {
  local d a p v prev raiz base=()
  d=$(mktemp -d); mkdir -m 700 "$d/gpg"
  # shellcheck disable=SC2064
  trap "rm -rf -- '$d'" EXIT
  diz "Baixando o Gurim Desktop $VERSAO (cerca de 6 MB)..."
  for a in SHA256SUMS SHA256SUMS.asc "${ARQUIVOS[@]}"; do
    curl --proto '=https' --proto-redir '=https' --tlsv1.2 -fsSL --retry 3 --connect-timeout 20 --max-time 600 --max-filesize 100000000 -o "$d/$a" "$ORIGEM/$a" \
      || para "não consegui baixar $a. Confira a internet e tente de novo."
  done
  confere "$d"
  diz "Assinatura oficial e arquivos conferidos."
  for p in "${PACOTES[@]}"; do
    v=$(versao_de "$p")
    if [ -n "$v" ] && dpkg --compare-versions "$v" gt "$DEB"; then para "o $p instalado ($v) é mais novo do que esta beta."; fi
  done
  diz "" "O que vai acontecer:" "  - instalar o Gurim Desktop, a tela de login e o PIN (o PIN só liga se você criar um)"
  [ "$login" = 0 ] || diz "  - ligar a tela de login do Gurim, com o seletor de sessões da Beta 1"
  diz "  - o Plasma continua instalado: você escolhe a sessão ao entrar" "" "É uma versão beta. Guarde uma cópia do que for importante."
  pergunta
  sudo -v || para "sem a senha de administrador não dá para instalar."
  sudo apt-get update < /dev/null || diz "Aviso: um dos repositórios não respondeu. Continuo com a lista que já estava no PC."
  # As cores e a barra vêm destas duas peças. O apt não as atualiza sozinho quando a antiga ainda é aceita, e o painel saía com o tema quebrado.
  for p in gurim-comum ilha; do
    a=$(versao_de "$p"); v=$(apt-cache policy "$p" 2>/dev/null | sed -n '3s/.*: //p')
    if [ -n "$a" ] && [ -n "$v" ] && dpkg --compare-versions "$v" gt "$a"; then base+=("$p"); fi
  done
  [ ${#base[@]} = 0 ] || diz "Também vou atualizar: ${base[*]}."
  # Cópia que só o administrador altera, conferida de novo: nada muda entre a conferência e a instalação.
  raiz=$(sudo mktemp -d /var/tmp/gurim-desktop.XXXXXX)
  # shellcheck disable=SC2064
  trap "rm -rf -- '$d'; sudo rm -rf -- '$raiz'" EXIT
  sudo chmod 755 "$raiz"
  for a in "${ARQUIVOS[@]}"; do
    sudo install -m 644 "$d/$a" "$raiz/$a"
    awk -v a="$a" '$2 == a {print $1}' "$d/SHA256SUMS" | grep -qxF "$(sha256sum "$raiz/$a" | cut -d' ' -f1)" || para "$a mudou depois de conferido. Nada foi instalado."
  done
  prev=$(apt-get -s --no-remove install "${ARQUIVOS[@]/#/$raiz/}" "${base[@]}" < /dev/null 2>&1) || para "$(printf 'o sistema não aceita estes pacotes:\n%s' "$(tail -8 <<< "$prev")")"
  ! grep -q '^Remv ' <<< "$prev" || para "a instalação removeria outros programas."
  sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-remove "${de_novo[@]}" "${ARQUIVOS[@]/#/$raiz/}" "${base[@]}" < /dev/null || para "a instalação não terminou. A tela de login não foi trocada. Para consertar: sudo apt-get -f install"
  for p in "${PACOTES[@]}"; do [ "$(versao_de "$p")" = "$DEB" ] || para "o $p não ficou instalado. A tela de login não foi trocada."; done
  if [ "$login" = 1 ] && [ ! -e /etc/sddm.conf.d/zz-gurim-login.conf ]; then
    sudo gurim-login ativar || para "o Gurim Desktop está instalado, mas a tela de login não ligou. A de antes continua valendo."
  fi
  cat <<FIM

Pronto: Gurim Desktop $VERSAO instalado.

1. Salve o que estiver aberto e reinicie o PC.
2. Na tela de login, escolha a sessão "Gurim Desktop (GDE)" e entre com a sua senha.

Se algo der errado:
  - para usar o Plasma, escolha a sessão dele na tela de login
  - a sessão "Manutenção" volta ao login antigo, abre o terminal ou reinicia
  - se ninguém conseguir entrar pela tela nova, reinicie: a de antes volta sozinha
  - para desfazer só o login: sudo gurim-login voltar
  - para remover tudo: bash instalar.sh --remover

Quer entrar com PIN? Rode: gurim-pin definir
Sumiu algum app do menu ou da dock? Rode: gurim-desktop-reparar
Problemas e sugestões: $REPO/issues
FIM
}

principal() {
  local acao=instalar x
  sim=0 login=1 de_novo=()
  for x in "$@"; do
    case $x in
      --sim) sim=1 ;; --sem-login) login=0 ;;
      --de-novo) de_novo=(--reinstall) ;;
      --estado) acao=estado ;; --remover) acao=remover ;;
      -h|--ajuda|--help) sed -n '2,/^set /{/^#/!d;s/^# \{0,1\}//;p}' "${BASH_SOURCE[0]:-/dev/null}"; exit 0 ;;
      *) para "não conheço a opção $x. Veja: bash instalar.sh --ajuda" ;;
    esac
  done
  [ "$acao" = estado ] && { estado; exit 0; }
  [ "$(id -u)" != 0 ] || para "rode sem sudo. A senha é pedida na hora certa."
  for x in sudo apt-get dpkg-query; do command -v "$x" > /dev/null || para "falta o programa $x."; done
  [ "$acao" = remover ] && { remover; exit 0; }
  grep -qx 'ID=gurim' /etc/os-release || para "esta beta é só para o Gurim OS."
  [ "$(dpkg --print-architecture)" = amd64 ] || para "esta beta é só para PCs de 64 bits (amd64)."
  for x in curl gpg gpgv sha256sum; do command -v "$x" > /dev/null || para "falta o programa $x."; done
  if [ "$login" = 1 ] && [ -e /etc/systemd/system/display-manager.service ] && [ ! -L /etc/systemd/system/display-manager.service ]; then
    para "este PC usa uma unidade de entrada personalizada. Para instalar sem trocar a tela: bash instalar.sh --sem-login"
  fi
  # O tema só vale no SDDM. A gurim-entrada foi um teste da beta 2: o pacote do login a troca de volta pelo SDDM.
  if [ "$login" = 1 ] && [ -L /etc/systemd/system/display-manager.service ]; then
    case $(basename "$(readlink /etc/systemd/system/display-manager.service)") in
      sddm.service|gurim-entrada.service) ;;
      *) para "a tela de login deste PC não é o SDDM. Para instalar sem trocar a tela: bash instalar.sh --sem-login" ;;
    esac
  fi
  [ "$(df --output=avail -k /usr | tail -1)" -gt 500000 ] || para "falta espaço: libere ao menos 500 MB."
  instalar
}

# Última linha: um download cortado no meio não executa nada.
principal "$@"
