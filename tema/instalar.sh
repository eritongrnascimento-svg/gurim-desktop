#!/bin/bash
# instalar.sh PASTA: os temas Breeze com os menus no formato do Gurim. Só a sessão Gurim Desktop lê essa pasta; o Plasma usa os originais.
D=$(dirname "$(realpath "$0")")
for t in Breeze Breeze-Dark; do
  for v in 3 4; do
    p="$1/themes/$t/gtk-$v.0"; install -d "$p"
    for f in gtk gtk-dark; do { printf '@import url("file:///usr/share/themes/%s/gtk-%s.0/%s.css");\n' $t $v $f; printf '@import url("file:///usr/share/gurim/gtk/botoes-janela.css");\n'; cat "$D/menus-$v.css"; } > "$p/$f.css"; chmod 644 "$p/$f.css"; done
  done
done
