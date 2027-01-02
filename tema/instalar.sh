#!/bin/bash
# instalar.sh PASTA: os temas Breeze com os menus no formato do Gurim. Só a sessão Gurim Desktop lê essa pasta; o Plasma usa os originais.
set -e
D=$(dirname "$(realpath "$0")")
for t in Breeze Breeze-Dark; do
  for v in 3 4; do
    p="$1/themes/$t/gtk-$v.0"; install -d "$p"
    # O Breeze-Dark só tem o gtk.css. Com "preferir escuro" ligado o GTK procura o gtk-dark.css: apontar para um arquivo que
    # não existe deixava os apps sem tema nenhum. A versão escura dos dois temas é o gtk.css do Breeze-Dark.
    for f in gtk gtk-dark; do
      o=$t; [ $f = gtk ] || o=Breeze-Dark
      { printf '@import url("file:///usr/share/themes/%s/gtk-%s.0/gtk.css");\n' $o $v; printf '@import url("file:///usr/share/gurim/gtk/botoes-janela.css");\n'; cat "$D/menus-$v.css"; } > "$p/$f.css"; chmod 644 "$p/$f.css"
    done
  done
done
