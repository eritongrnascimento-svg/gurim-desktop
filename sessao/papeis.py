"""Preferências comuns às duas galerias. A mesa é a única dona do relógio."""
import json
import os
import threading
from gi.repository import GdkPixbuf, Gio, GLib, Gtk, Pango

CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "gurim-desktop")
ARQUIVO = os.path.join(CONF, "apresentacao.json")
INTERVALOS = {30: "30 segundos", 60: "1 minuto", 300: "5 minutos", 900: "15 minutos",
              1800: "30 minutos", 3600: "1 hora"}
FORMATOS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".avif", ".jxl")


def ler():
    try:
        with open(ARQUIVO, encoding="utf-8") as f:
            dados = json.load(f)
        pasta = dados.get("pasta")
        if not isinstance(pasta, str) or not os.path.isabs(pasta) or any(c in pasta for c in "\r\n\t"):
            raise ValueError
        segundos = dados.get("segundos")
        return pasta, segundos if type(segundos) is int and segundos in INTERVALOS else 300, dados.get("ativo") is True
    except (OSError, ValueError, AttributeError):
        return "", 300, False


def salvar(pasta, segundos, ativo):
    os.makedirs(CONF, mode=0o700, exist_ok=True)
    dados = {"pasta": pasta, "segundos": segundos, "ativo": ativo}
    GLib.file_set_contents(ARQUIVO, json.dumps(dados, ensure_ascii=False).encode())


def imagens(pasta):
    try:
        with os.scandir(pasta) as itens:
            return sorted((i.path for i in itens if not i.name.startswith(".")
                           and i.name.lower().endswith(FORMATOS)
                           and not any(c in i.name for c in "\t\n\r")
                           and i.is_file(follow_symlinks=False)), key=str.casefold)
    except OSError:
        return []


def pessoais():
    pasta = ler()[0]
    if pasta:
        return imagens(pasta)
    base = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
    if not base:
        return []
    try:
        with os.scandir(base) as itens:
            pastas = sorted(i.path for i in itens if "wallpaper" in i.name.lower() and i.is_dir())
    except OSError:
        return []
    return [f for p in pastas for f in imagens(p)]


def controles(janela, atualizar):
    """Escolher uma pasta não ativa a apresentação por conta própria."""
    pasta, segundos, ativo = ler()
    caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=8)
    linha = Gtk.Box(spacing=8)
    nome = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=23)
    linha.pack_start(nome, True, True, 0)
    escolher = Gtk.Button(label="Adicionar pasta")
    linha.pack_end(escolher, False, False, 0)
    caixa.add(linha)
    linha = Gtk.Box(spacing=8)
    linha.pack_start(Gtk.Label(label="Slideshow", xalign=0), True, True, 0)
    tempo = Gtk.ComboBoxText()
    for n, texto in INTERVALOS.items():
        tempo.append(str(n), texto)
    tempo.set_active_id(str(segundos))
    ligar = Gtk.Switch(active=ativo, valign=Gtk.Align.CENTER)
    linha.pack_end(ligar, False, False, 0)
    linha.pack_end(tempo, False, False, 0)
    caixa.add(linha)
    aviso = Gtk.Label(xalign=0, wrap=True, max_width_chars=40)
    caixa.add(aviso)
    vivo = [True]
    caixa.connect("destroy", lambda *_: vivo.clear())

    def mostrar():
        nome.set_text(os.path.basename(pasta) or "Pasta de imagens")
        nome.set_tooltip_text(pasta)
        ligar.set_sensitive(bool(pasta))
        tempo.set_sensitive(bool(pasta))

    sincronizando = False

    def sincronizar(*_):
        nonlocal pasta, sincronizando
        if not vivo:
            return
        nova, intervalo, ligado = ler()
        mudou = pasta != nova
        pasta = nova
        mostrar()
        sincronizando = True
        if tempo.get_active_id() != str(intervalo):
            tempo.set_active_id(str(intervalo))
        if ligar.get_active() != ligado:
            ligar.set_active(ligado)
        sincronizando = False
        if mudou and vivo:
            atualizar()

    def mudar(nova, intervalo, ligado):
        nonlocal pasta
        if not vivo or sincronizando or (nova, intervalo, ligado) == ler():
            return
        try:
            salvar(nova, intervalo, ligado)
        except (GLib.Error, OSError) as erro:
            aviso.set_text(str(erro))
            return
        aviso.set_text("")
        if nova != pasta:
            pasta = nova
            mostrar()
            atualizar()

    def selecionar(_):
        d = Gtk.FileChooserNative.new("Adicionar pasta de imagens", janela, Gtk.FileChooserAction.SELECT_FOLDER, "Usar", "Cancelar")
        def resposta(q, r):
            nova = q.get_filename()
            q.destroy()
            if not vivo or r != Gtk.ResponseType.ACCEPT or not nova:
                return
            if any(c in nova for c in "\t\r\n") or not imagens(nova):
                aviso.set_text("Escolha uma pasta com imagens compatíveis.")
                return
            mudar(nova, int(tempo.get_active_id()), ligar.get_active())
        d.connect("response", resposta)
        caixa.escolhedor = d
        d.show()

    mostrar()
    vigia = Gio.File.new_for_path(ARQUIVO).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
    vigia.connect("changed", sincronizar)
    caixa.connect("destroy", lambda *_: vigia.cancel())
    escolher.connect("clicked", selecionar)
    ligar.connect("notify::active", lambda w, _: mudar(pasta, int(tempo.get_active_id()), w.get_active()))
    tempo.connect("changed", lambda w: mudar(pasta, int(w.get_active_id()), ligar.get_active()))
    return caixa


class Apresentacao:
    def __init__(self, mesa):
        self.mesa = mesa
        self.estado = None
        self.relogio = self.vez = 0
        self.vigia = Gio.File.new_for_path(ARQUIVO).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.vigia.connect("changed", lambda *_: self.reler())
        self.reler()

    def reler(self):
        novo = ler()
        if novo == self.estado:
            return
        self.estado = novo
        self.vez += 1
        if self.relogio:
            GLib.source_remove(self.relogio)
            self.relogio = 0
        if novo[2]:
            self.proxima()

    def adiantar(self):
        """Com o slideshow ligado, "próximo" passa a foto agora e recomeça a contagem."""
        if not self.estado[2]:
            return False
        self.vez += 1
        if self.relogio:
            GLib.source_remove(self.relogio)
        self.proxima()
        return True

    def proxima(self):
        self.relogio = 0
        pasta, segundos, _ = self.estado
        vez = self.vez
        atual = self.mesa.papel.escolhas.get("", "")

        def buscar():
            itens = imagens(pasta)
            if atual in itens:
                n = itens.index(atual) + 1
                itens = itens[n:] + itens[:n]
            for caminho in itens:
                if GdkPixbuf.Pixbuf.get_file_info(caminho)[0]:
                    GLib.idle_add(aplicar, caminho)
                    return
            GLib.idle_add(aplicar, "")

        def aplicar(caminho):
            if vez != self.vez or ler() != self.estado:
                return False
            if caminho and caminho != atual:
                try:
                    self.mesa.trocar_papel(caminho, automatico=True)
                except OSError:
                    pass
            self.relogio = GLib.timeout_add_seconds(segundos, self.proxima)
            return False

        threading.Thread(target=buscar, daemon=True).start()
        return False
