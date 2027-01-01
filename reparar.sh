#!/usr/bin/env bash
# Conserta o Gurim Desktop quando os apps somem do menu e da dock.
#
#   gurim-desktop-reparar             mostra o que achou, pergunta e conserta
#   gurim-desktop-reparar --so-olhar  só mostra e grava o relatório, sem mudar nada
#   Junto do primeiro: --sim    não pergunta antes de começar
#
# Não apaga apps, arquivos nem senhas. O que sai do lugar vai para uma cópia em ~/.local/state/gurim/reparo-DATA.
# O relatório fica em ~/gurim-reparo.txt, sem o nome da sua conta.
set -uo pipefail
export LC_ALL=C.UTF-8
VERSAO=0.1.0-beta2.11
INSTALADOR=https://raw.githubusercontent.com/eritongrnascimento-svg/gurim-desktop/v$VERSAO/instalar.sh
SOMA=be8096e83e22ccd854fc669cab5311fee12ad7cfc41085b4174db316f9181f60
AJUSTE=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/ilha.service.d/60-gurim-pastas-de-apps.conf
RELATORIO=$HOME/gurim-reparo.txt
DADOS=${XDG_DATA_HOME:-$HOME/.local/share}

diz() { printf '%s\n' "$@"; }
para() { printf '\nParei: %s\n' "$*" >&2; exit 1; }
versao_de() { dpkg-query -W -f '${db:Status-Status} ${Version}' "$1" 2>/dev/null | sed -n 's/^installed //p'; }

ver_apps() { # lista os apps que a Ilha enxerga e os que existem no PC, com as mesmas regras dela
  python3 -I - "$DADOS" <<'P'
import os, subprocess, sys
dados = sys.argv[1]
def ambiente():
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                if os.stat("/proc/" + p).st_uid == os.getuid() and open(f"/proc/{p}/comm").read().strip() == "ilha":
                    return dict(x.split("=", 1) for x in open(f"/proc/{p}/environ", errors="replace").read().split("\0") if "=" in x)
            except OSError:
                pass
a = ambiente()
sempre = [dados, dados + "/flatpak/exports/share", "/var/lib/flatpak/exports/share", "/usr/local/share", "/usr/share"]
def ler(pastas):
    visiveis, vistos, ruins, escondidos = {}, set(), [], []
    for p in dict.fromkeys(x.rstrip("/") for x in pastas if x):
        raiz = p + "/applications"
        for d, _, fs in sorted(os.walk(raiz)):
            for f in sorted(fs):
                if not f.endswith(".desktop"):
                    continue
                c = os.path.join(d, f); i = os.path.relpath(c, raiz).replace("/", "-")
                if i in vistos:
                    continue
                vistos.add(i); e = {}; dentro = False
                try:
                    for l in open(c, encoding="utf-8", errors="replace"):
                        l = l.strip()
                        if l.startswith("["):
                            dentro = l == "[Desktop Entry]"
                        elif dentro and "=" in l and not l.startswith("#"):
                            k, v = l.split("=", 1); e.setdefault(k.strip(), v.strip())
                except OSError:
                    ruins.append(c); continue
                if not e.get("Type"):
                    ruins.append(c)
                elif e.get("Type") == "Application":
                    if "true" in (e.get("NoDisplay"), e.get("Hidden")):
                        if p == dados:
                            escondidos.append(i)
                    elif not e.get("OnlyShowIn"):
                        visiveis[i] = e.get("Name", i)
    return visiveis, ruins, escondidos
todos, ruins, escondidos = ler(sempre)
if a is None:
    print("Ilha: não está aberta")
else:
    da_ilha = [dados] + (a.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    vistos, _, _ = ler(da_ilha)
    ocultos = "/usr/share/gurim-desktop/ocultar/applications/"
    faltam = sorted(n for i, n in todos.items() if i not in vistos and not os.path.exists(ocultos + i))
    print("Sessão:", a.get("XDG_CURRENT_DESKTOP", "?"))
    print("Pastas da Ilha:", ":".join(da_ilha))
    print(f"Apps que a Ilha vê: {len(vistos)}")
    print(f"Apps que ela não vê: {len(faltam)}" + ("".join("\n  - " + n for n in faltam[:40])))
print(f"Atalhos estragados: {len(ruins)}" + "".join("\n  - " + c for c in ruins[:20]))
print(f"Atalhos que a própria conta esconde: {len(escondidos)}" + "".join("\n  - " + c for c in escondidos[:40]))
P
}

de_outro_dono() { # arquivos da conta que ficaram com o administrador, por algum comando com sudo
  find "$HOME/.config" "$HOME/.local" -xdev -uid 0 -print0 2>/dev/null
}

olhar() {
  local p
  diz "Data: $(date '+%d/%m/%Y %H:%M')" "Sistema: $(. /etc/os-release; echo "${PRETTY_NAME:-?}")" "Terminal da conta: $(basename "${SHELL:-?}")"
  for p in ilha gurim-comum gurim-icones gurim-desktop gurim-login gurim-pin gurim-safe; do diz "$p: $(v=$(versao_de $p); echo "${v:-não instalado}")"; done
  diz "Pacotes pela metade: $(dpkg --audit 2>/dev/null | grep -c '^ ')"
  for p in ilha gurim-comum gurim-desktop; do [ -z "$(versao_de $p)" ] || dpkg -V $p 2>/dev/null | sed "s/^/Arquivo alterado de $p: /"; done
  diz "Serviço da Ilha: $(systemctl --user is-enabled ilha.service 2>/dev/null), $(systemctl --user is-active ilha.service 2>/dev/null)"
  diz "Repositório de apps do Gurim: $(grep -rqs gurim-apt /etc/apt/sources.list.d && echo configurado || echo AUSENTE)"
  diz "Arquivos da conta em nome do administrador: $(de_outro_dono | tr -dc '\0' | wc -c)"
  ver_apps
}
relatar() { { diz "== $1"; olhar | sed "s#$HOME#~#g; s#\b$(id -un)\b#CONTA#g"; diz ""; } | tee -a "$RELATORIO"; }

# Só para a sessão aberta agora: as próximas já nascem com as pastas certas.
ajustar_ilha() {
  rm -f -- "$AJUSTE" # ajuste da primeira versão deste reparo, que não é mais preciso
  [ "${XDG_CURRENT_DESKTOP:-}" = Gurim:KDE ] || return 0
  local p a
  a=$(systemctl --user show-environment | sed -n 's/^XDG_DATA_DIRS=//p'); a=${a:-/usr/share/gurim-desktop/ocultar:/usr/local/share:/usr/share}
  for p in "$DADOS/flatpak/exports/share" /var/lib/flatpak/exports/share; do case ":$a:" in *":$p:"*|*":$p/:"*) ;; *) a=$a:$p ;; esac; done
  systemctl --user set-environment "XDG_DATA_DIRS=$a"
}

reiniciar_ilha() {
  systemctl --user daemon-reload
  systemctl --user reset-failed ilha.service 2>/dev/null
  if systemctl --user --quiet is-active graphical-session.target; then systemctl --user restart ilha.service && sleep 6; fi
}

consertar() {
  local copia d f p tem=() op=(--sim --de-novo) n=0
  copia=${XDG_STATE_HOME:-$HOME/.local/state}/gurim/reparo-$(date +%Y%m%d-%H%M%S)
  sudo -v || para "sem a senha de administrador não dá para consertar."
  # Antes de tudo: devolve à conta o que ficou com o administrador. -h não segue atalhos.
  de_outro_dono | sudo xargs -0r chown -h "$(id -u):$(id -g)" --
  mkdir -p "$copia" || para "não consegui criar a cópia de segurança."
  for f in ilharc ilhalistasrc gurim-desktop; do [ ! -e "$HOME/.config/$f" ] || cp -a -- "$HOME/.config/$f" "$copia/"; done
  diz "" "1 de 4: terminando instalações que ficaram pela metade"
  sudo env DEBIAN_FRONTEND=noninteractive dpkg --configure -a --force-confold < /dev/null || diz "Aviso: ainda há pacotes pela metade."
  sudo env DEBIAN_FRONTEND=noninteractive apt-get -f install -y --no-remove < /dev/null || diz "Aviso: o apt não conseguiu consertar tudo."
  diz "" "2 de 4: reinstalando a Ilha e a base do Gurim"
  sudo apt-get update < /dev/null || diz "Aviso: um dos repositórios não respondeu."
  for p in ilha gurim-comum gurim-icones; do [ -z "$(versao_de $p)" ] || tem+=("$p"); done
  [ ${#tem[@]} = 0 ] || sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --reinstall --no-remove "${tem[@]}" < /dev/null || diz "Aviso: não deu para reinstalar: ${tem[*]}. Continuo."
  diz "" "3 de 4: reinstalando o Gurim Desktop $VERSAO"
  d=$(mktemp -d)
  # shellcheck disable=SC2064
  trap "rm -rf -- '$d'" EXIT
  curl --proto '=https' --proto-redir '=https' --tlsv1.2 -fsSL --retry 3 --connect-timeout 20 --max-time 120 -o "$d/instalar.sh" "$INSTALADOR" || para "não consegui baixar o instalador. Confira a internet e rode de novo."
  [ "$(sha256sum < "$d/instalar.sh" | cut -d' ' -f1)" = "$SOMA" ] || para "o instalador chegou diferente do original. O Gurim Desktop não foi mexido."
  p=$(versao_de gurim-desktop)
  if [ -n "$p" ] && dpkg --compare-versions "$p" gt "${VERSAO/-/\~}"; then diz "O instalado ($p) é mais novo. Fica como está."; else
    # O instalador oficial confere a assinatura dos pacotes.
    [ -e /etc/sddm.conf.d/zz-gurim-login.conf ] || op+=(--sem-login)
    bash "$d/instalar.sh" "${op[@]}" > "$d/saida" 2>&1 || { tail -15 "$d/saida"; para "o Gurim Desktop não foi reinstalado."; }
    diz "Assinatura conferida e pacotes reinstalados."
  fi
  diz "" "4 de 4: consertando a lista de apps"
  while IFS= read -r -d '' f; do mkdir -p "$copia/atalhos-vazios"; mv -- "$f" "$copia/atalhos-vazios/" && n=$((n+1)); done < <(find "$DADOS/applications" -xdev -name '*.desktop' -type f -empty -print0 2>/dev/null)
  [ $n = 0 ] || diz "$n atalhos vazios foram para a cópia."
  ajustar_ilha || diz "Aviso: a lista só se acerta depois de reiniciar."
  command -v update-desktop-database > /dev/null && update-desktop-database -q "$DADOS/applications" 2>/dev/null
  reiniciar_ilha
  diz "" ; relatar "Depois do reparo"
  diz "Pronto. Salve o que estiver aberto e reinicie o PC." "" \
      "Se ainda faltar algum app, mande o arquivo gurim-reparo.txt, que está na sua Pasta pessoal." \
      "Ele lista nomes de apps e versões. Leia antes de mandar, se quiser." "Cópia das configurações: ${copia/#$HOME/\~}"
}

principal() {
  local x acao=consertar sim=0 r=
  for x in "$@"; do
    case $x in
      --sim) sim=1 ;; --so-olhar) acao=olhar ;;
      -h|--ajuda|--help) sed -n '2,/^set /{/^#/!d;s/^# \{0,1\}//;p}' "${BASH_SOURCE[0]:-/dev/null}"; exit 0 ;;
      *) para "não conheço a opção $x. Veja: gurim-desktop-reparar --ajuda" ;;
    esac
  done
  [ "$(id -u)" != 0 ] || para "rode sem sudo. A senha é pedida na hora certa."
  grep -qx 'ID=gurim' /etc/os-release || para "este reparo é só para o Gurim OS."
  for x in sudo apt-get dpkg-query curl python3 sha256sum; do command -v "$x" > /dev/null || para "falta o programa $x."; done
  : > "$RELATORIO" || para "não consegui gravar o relatório."
  relatar "Antes"
  [ "$acao" = olhar ] && { diz "Nada foi mudado. Relatório: ~/gurim-reparo.txt"; exit 0; }
  diz "Vou reinstalar a Ilha e o Gurim Desktop e consertar a lista de apps." "Seus apps, arquivos e senhas ficam como estão."
  if [ $sim = 0 ]; then
    { printf '\nContinuar? [S/n] ' && read -r r; } 2>/dev/null < /dev/tty > /dev/tty || para "não consegui perguntar. Rode num terminal ou use --sim."
    case $r in ''|s|S|sim|Sim|SIM) ;; *) diz "Nada foi mudado."; exit 0 ;; esac
  fi
  consertar
}

# Última linha: um download cortado no meio não executa nada.
principal "$@"
