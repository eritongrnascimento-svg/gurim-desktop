// Tela de entrada do Gurim. Só usa o Qt: não depende do Plasma e serve para qualquer sessão.
import QtQuick
import QtQuick.Effects

Rectangle {
    id: tela
    width: 1920; height: 1080
    readonly property real u: Math.max(0.6, Math.min(width / 1920, height / 1080))
    readonly property bool escuro: (config["tema_" + conta] || config.tema) === "escuro"
    readonly property color cTexto: escuro ? "#EDEDED" : "#14213D"
    readonly property color cSuave: escuro ? "#B4B8C4" : "#4A5672"
    readonly property color cCard: escuro ? "#1AFFFFFF" : "#B8FFFFFF"
    readonly property color cLinha: escuro ? "#26FFFFFF" : "#2614213D"
    readonly property color cVidro: escuro ? "#D90D1638" : "#E0F4F1E8"
    readonly property color cDestaque: escuro ? "#F6B800" : "#1F3F8F"
    readonly property color cBotao: "#1F3F8F"
    readonly property string tom: escuro ? "claro" : "escuro"
    // Nos monitores secundários aparece só o papel de parede.
    readonly property bool principal: typeof primaryScreen === "undefined" || primaryScreen
    property int usuario: Math.max(0, userModel.lastIndex)
    property string conta: ""
    property int sessao: Math.max(0, sessionModel.lastIndex)
    property string nomeSessao: ""
    property string nomeConta: ""
    property url fotoConta
    property bool entrando: false
    // Só existe em "gurim-login testar": na entrada de verdade nada fecha esta tela.
    readonly property bool teste: config.teste === "sim"
    Shortcut { sequence: "Escape"; enabled: tela.teste && !menuSessoes.visible && !menuContas.visible; onActivated: tela.Window.window.close() }
    property string aviso: config["falha_" + conta] === "sim" ? "O Gurim Desktop não conseguiu ligar o vídeo desta máquina." : ""
    color: "#0A1430"

    // A abertura continua o voo do carregamento; a saída escurece até a área de trabalho surgir. Quem digita já entra: a senha vale desde o começo.
    readonly property bool anima: config.animacao !== "nao" && GraphicsInfo.api !== GraphicsInfo.Software
    property real noite: anima ? 1 : 0     // 1: tudo escuro, como no fim do carregamento
    property real chegada: anima ? 0 : 1   // o cartão e os botões
    property real saida: 0
    property bool certo: false
    function pronta() { abertura.stop(); noite = 0; chegada = 1 }
    Component.onCompleted: if (anima) abertura.start()
    ParallelAnimation {
        id: abertura
        NumberAnimation { target: tela; property: "noite"; from: 1; to: 0; duration: 950; easing.type: Easing.InOutQuad }
        SequentialAnimation { PauseAnimation { duration: 480 } NumberAnimation { target: tela; property: "chegada"; from: 0; to: 1; duration: 750; easing.type: Easing.OutCubic } }
    }
    SequentialAnimation { id: partida
        // O SDDM fecha esta tela cerca de 170 ms depois da senha certa: mais longo que isso seria cortado.
        NumberAnimation { target: tela; property: "saida"; to: 1; duration: 150; easing.type: Easing.OutQuad } }
    // Se a animação não andar, por qualquer motivo, a tela aparece assim mesmo. E se a sessão não abrir, o cartão volta.
    Timer { interval: 2500; running: true; onTriggered: tela.pronta() }
    Timer { id: volta; interval: 6000; onTriggered: { partida.stop(); tela.saida = 0; tela.certo = false; tela.entrando = false; senha.text = ""; senha.forceActiveFocus() } }

    function entrar() {
        if (entrando) return
        var quem = conta !== "" ? conta : campoConta.text
        if (quem === "") { campoConta.forceActiveFocus(); return }
        entrando = true; aviso = ""; demora.restart()
        sddm.login(quem, senha.text, sessao)
    }
    Connections {
        target: sddm
        function onLoginFailed() { demora.stop(); tela.entrando = false; tela.aviso = "Senha ou PIN incorreto. Tente de novo."; senha.text = ""; senha.forceActiveFocus(); treme.restart() }
        function onLoginSucceeded() { demora.stop(); tela.aviso = ""; tela.certo = true; tela.pronta(); if (tela.anima) partida.restart(); volta.restart() }
    }
    // Se ninguém responder, a tela não pode ficar presa em "Entrando".
    Timer { id: demora; interval: 20000; onTriggered: { tela.entrando = false; tela.aviso = "A entrada demorou demais. Tente de novo." } }

    component Texto: Text { color: tela.cTexto; font.family: "Inter"; font.pixelSize: 15 * tela.u; elide: Text.ElideRight; textFormat: Text.PlainText }
    component Icone: Image {
        property string nome
        property string cor: tela.tom
        source: "icones/" + nome + "-" + cor + ".svg"; width: 20 * tela.u; height: width; sourceSize: Qt.size(width * 2, width * 2)
    }
    component BotaoIcone: Rectangle {
        id: bi
        property string nome
        property string dica
        signal clicado
        width: 44 * tela.u; height: width; radius: 4 * tela.u
        color: area.containsMouse || activeFocus ? tela.cCard : "transparent"
        border.width: activeFocus ? 2 : 0; border.color: tela.cDestaque
        activeFocusOnTab: true
        Accessible.role: Accessible.Button; Accessible.name: dica
        Keys.onReturnPressed: clicado(); Keys.onSpacePressed: clicado()
        Icone { anchors.centerIn: parent; nome: bi.nome }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: bi.clicado() }
        Rectangle {
            visible: area.containsMouse || bi.activeFocus
            anchors.bottom: parent.top; anchors.bottomMargin: 14 * tela.u; anchors.horizontalCenter: parent.horizontalCenter
            width: d.implicitWidth + 20 * tela.u; height: d.implicitHeight + 12 * tela.u; radius: 4 * tela.u; color: "#F00A1430"
            Texto { id: d; anchors.centerIn: parent; text: bi.dica; color: "#FFFFFF"; font.pixelSize: 13 * tela.u }
        }
    }

    Image {
        id: fundo; anchors.fill: parent; fillMode: Image.PreserveAspectCrop; asynchronous: false
        // A imagem escolhida pela pessoa; sem ela, a do theme.conf; em último caso, a que vem com o tema.
        property var opcoes: ["file:///var/lib/gurim-login/fundo.jpg", config.fundo, "fundo.jpg"]
        property int qual: 0
        source: opcoes[qual]; sourceSize.width: tela.width
        onStatusChanged: if (status === Image.Error && qual < 2) Qt.callLater(function() { fundo.qual++ })
        scale: 1 + 0.06 * tela.noite + 0.04 * tela.saida
    }
    // Ao apertar Enter a luz baixa em volta do cartão, e volta se a senha estiver errada.
    Rectangle { anchors.fill: parent; color: "#060C1C"; opacity: tela.entrando && tela.anima ? 0.82 : 0; visible: opacity > 0; Behavior on opacity { NumberAnimation { duration: 160; easing.type: Easing.OutQuad } } }

    Item {
        anchors.fill: parent; visible: tela.principal
        Rectangle { anchors { top: parent.top; left: parent.left; right: parent.right } height: 130 * tela.u
            gradient: Gradient { GradientStop { position: 0; color: "#C00A1430" } GradientStop { position: 1; color: "#000A1430" } } }
        Texto { x: 36 * tela.u; y: 24 * tela.u; text: "Gurim OS"; color: "#FFFFFF"; font.weight: Font.Bold; font.pixelSize: 17 * tela.u }
        Texto {
            id: relogio
            anchors.right: parent.right; anchors.rightMargin: 36 * tela.u; y: 24 * tela.u; color: "#FFFFFF"; font.pixelSize: 17 * tela.u
            function agora() { text = new Date().toLocaleString(Qt.locale("pt_BR"), "ddd d MMM · HH:mm").replace(/\./g, "") }
            Component.onCompleted: agora()
            Timer { interval: 5000; running: true; repeat: true; onTriggered: relogio.agora() }
        }

        component Vidro: Item {
            id: v
            default property alias dentro: miolo.data
            RectangularShadow { anchors.fill: parent; radius: miolo.radius; blur: 60 * tela.u; offset.y: 18 * tela.u; color: "#80000000" }
            Item {
                anchors.fill: parent; visible: GraphicsInfo.api !== GraphicsInfo.Software
                ShaderEffectSource { id: pedaco; anchors.fill: parent; sourceItem: fundo; sourceRect: Qt.rect(v.x, v.y, v.width, v.height); visible: false }
                Rectangle { id: molde; anchors.fill: parent; radius: miolo.radius; visible: false; layer.enabled: true }
                MultiEffect { anchors.fill: parent; source: pedaco; blurEnabled: true; blur: 1; blurMax: 64; autoPaddingEnabled: false; maskEnabled: true; maskSource: molde; maskThresholdMin: 0.5; maskSpreadAtMin: 1 }
            }
            Rectangle { id: miolo; anchors.fill: parent; radius: 14 * tela.u; color: tela.cVidro; border.width: 1; border.color: tela.cLinha }
        }
        // Ícone com palavra, no pé do cartão.
        component Ligacao: Rectangle {
            id: lig
            property string nome
            property string texto
            signal clicado
            width: linhaLig.width + 14 * tela.u; height: 34 * tela.u; radius: 4 * tela.u
            color: areaLig.containsMouse || activeFocus ? tela.cCard : "transparent"; border.width: activeFocus ? 1 : 0; border.color: tela.cDestaque
            activeFocusOnTab: true; Accessible.role: Accessible.Button; Accessible.name: texto
            Keys.onReturnPressed: clicado(); Keys.onSpacePressed: clicado()
            Row {
                id: linhaLig
                anchors.centerIn: parent; spacing: 8 * tela.u
                Icone { nome: lig.nome; width: 18 * tela.u; opacity: .75; anchors.verticalCenter: parent.verticalCenter }
                Texto { width: Math.min(implicitWidth, 170 * tela.u); text: lig.texto; color: tela.cSuave; font.pixelSize: 14 * tela.u; anchors.verticalCenter: parent.verticalCenter }
            }
            MouseArea { id: areaLig; anchors.fill: parent; hoverEnabled: true; onClicked: lig.clicado() }
        }

        Vidro {
            id: cartao
            opacity: tela.chegada * (1 - tela.saida)
            width: Math.max(472 * tela.u, pe.width + 60 * tela.u); height: 424 * tela.u; x: (parent.width - width) / 2; y: (parent.height - height) / 2
            property real desvio: 0
            transform: Translate { x: cartao.desvio; y: (46 * (1 - tela.chegada) - 26 * tela.saida) * tela.u }
            SequentialAnimation { id: treme
                NumberAnimation { target: cartao; property: "desvio"; to: -12; duration: 60 } NumberAnimation { target: cartao; property: "desvio"; to: 12; duration: 90 }
                NumberAnimation { target: cartao; property: "desvio"; to: -6; duration: 80 } NumberAnimation { target: cartao; property: "desvio"; to: 0; duration: 70 } }

            Rectangle {
                id: rosto
                y: 44 * tela.u; anchors.horizontalCenter: parent.horizontalCenter; width: 104 * tela.u; height: width; radius: width / 2; color: "#2B48B5"
                Icone { anchors.centerIn: parent; width: 38 * tela.u; nome: "user-round"; cor: "claro"; visible: foto.status !== Image.Ready }
                Image { id: foto; anchors.fill: parent; source: tela.fotoConta; visible: false; fillMode: Image.PreserveAspectCrop; sourceSize: Qt.size(width * 2, width * 2); layer.enabled: true }
                Rectangle { id: redondo; anchors.fill: parent; radius: width / 2; visible: false; layer.enabled: true }
                MultiEffect { anchors.fill: parent; source: foto; maskEnabled: true; maskSource: redondo; maskThresholdMin: 0.5; maskSpreadAtMin: 1; visible: foto.status === Image.Ready }
                Image {  // gira enquanto confere a senha e fecha o círculo quando ela está certa
                    anchors.centerIn: parent; width: 124 * tela.u; height: width; sourceSize: Qt.size(width * 2, width * 2)
                    source: tela.certo ? "animacao/anel-cheio.svg" : "animacao/anel.svg"
                    opacity: tela.entrando && tela.anima ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 160 } }
                    RotationAnimation on rotation { running: tela.entrando && tela.anima; from: 0; to: 360; duration: 860; loops: Animation.Infinite }
                }
            }
            Texto {
                id: nome
                visible: contas.count > 0; anchors.top: rosto.bottom; anchors.topMargin: 14 * tela.u; anchors.horizontalCenter: parent.horizontalCenter
                width: Math.min(implicitWidth, parent.width - 60 * tela.u); text: tela.nomeConta; font.family: "Archivo SemiCondensed, Archivo, Inter"; font.pixelSize: 30 * tela.u; font.weight: Font.Bold
            }
            Rectangle {  // sem lista de contas: a pessoa digita o nome
                visible: contas.count === 0; anchors.top: rosto.bottom; anchors.topMargin: 10 * tela.u; anchors.horizontalCenter: parent.horizontalCenter; width: 375 * tela.u; height: 42 * tela.u; radius: 4 * tela.u
                color: tela.cCard; border.width: 1; border.color: campoConta.activeFocus ? tela.cDestaque : tela.cLinha
                TextInput { id: campoConta; anchors.fill: parent; anchors.margins: 11 * tela.u; color: tela.cTexto; font.family: "Inter"; font.pixelSize: 15 * tela.u; clip: true; activeFocusOnTab: visible; onAccepted: senha.forceActiveFocus() }
                Texto { anchors.verticalCenter: parent.verticalCenter; x: 12 * tela.u; text: "Nome da conta"; color: tela.cSuave; visible: campoConta.text === "" }
            }
            Rectangle {
                id: campo
                y: 212 * tela.u; anchors.horizontalCenter: parent.horizontalCenter; width: 375 * tela.u; height: 46 * tela.u; radius: 4 * tela.u; color: tela.cCard
                border.width: 1; border.color: senha.activeFocus ? (tela.escuro ? "#8E9BEB" : tela.cDestaque) : tela.cLinha
                TextInput {
                    id: senha
                    anchors { left: parent.left; right: olho.left; verticalCenter: parent.verticalCenter; leftMargin: 12 * tela.u }
                    color: tela.cTexto; selectionColor: tela.cBotao; selectedTextColor: "#FFFFFF"; font.family: "Inter"; font.pixelSize: 16 * tela.u; font.letterSpacing: olho.aberto ? 0 : 3; clip: true; focus: true; activeFocusOnTab: true
                    echoMode: olho.aberto ? TextInput.Normal : TextInput.Password; passwordCharacter: "•"; readOnly: tela.entrando; inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                    Accessible.name: "Senha ou PIN de " + tela.nomeConta
                    onAccepted: tela.entrar(); onTextEdited: { tela.aviso = ""; if (tela.chegada < 1) tela.pronta() }
                    Component.onCompleted: forceActiveFocus()
                }
                Texto { anchors.verticalCenter: parent.verticalCenter; x: 12 * tela.u; text: "Senha ou PIN"; color: tela.cSuave; visible: senha.text === "" }
                BotaoIcone { id: olho; property bool aberto: false; anchors.right: seta.left; anchors.verticalCenter: parent.verticalCenter; width: 34 * tela.u; nome: aberto ? "eye-off" : "eye"; dica: aberto ? "Esconder" : "Mostrar"; onClicado: aberto = !aberto }
                BotaoIcone { id: seta; anchors.right: parent.right; anchors.rightMargin: 4 * tela.u; anchors.verticalCenter: parent.verticalCenter; width: 34 * tela.u; nome: "arrow-right"; dica: "Entrar"; opacity: tela.entrando ? .5 : 1; onClicado: tela.entrar() }
            }
            Row {
                anchors.top: campo.bottom; anchors.topMargin: 18 * tela.u; anchors.horizontalCenter: parent.horizontalCenter; spacing: 8 * tela.u; height: 22 * tela.u
                Icone { visible: linhaAviso.text !== "" && !tela.entrando; nome: "triangle-alert"; width: 18 * tela.u; anchors.verticalCenter: parent.verticalCenter }
                Texto { id: linhaAviso; anchors.verticalCenter: parent.verticalCenter; color: tela.cSuave; font.pixelSize: 14 * tela.u; text: tela.certo ? (h => h < 5 || h > 17 ? "Boa noite!" : h < 12 ? "Bom dia!" : "Boa tarde!")(new Date().getHours()) : tela.entrando ? "Entrando" : tela.aviso !== "" ? tela.aviso : keyboard.capsLock ? "Caps Lock está ligado" : "" }
            }
            Row {
                id: pe
                y: 350 * tela.u; anchors.horizontalCenter: parent.horizontalCenter; spacing: 6 * tela.u
                Ligacao { id: escolha; nome: "monitor"; texto: tela.nomeSessao; onClicado: menuSessoes.abrir(escolha) }
                Ligacao { visible: keyboard.layouts.length > 1; nome: "keyboard"; texto: keyboard.layouts.length ? keyboard.layouts[keyboard.currentLayout].shortName.toUpperCase() : ""; onClicado: keyboard.currentLayout = (keyboard.currentLayout + 1) % keyboard.layouts.length }
                Ligacao { id: pessoas; visible: contas.count > 1; nome: "users"; texto: "Trocar pessoa"; onClicado: menuContas.abrir(pessoas) }
            }
        }

        component Menu: Rectangle {
            id: m
            default property alias itens: lista.data
            property int marcado: 0
            property int total: 0
            signal escolhido(int qual)
            property int foco: 0
            function abrir(de) { var p = de.mapToItem(m.parent, 0, 0); x = Math.max(8, Math.min(p.x + de.width / 2 - width / 2, m.parent.width - width - 8)); y = p.y - height - 8 * tela.u; foco = marcado; visible = true; forceActiveFocus() }
            function fechar() { visible = false; senha.forceActiveFocus() }
            visible: false; z: 5; width: 270 * tela.u; height: Math.min(lista.height + 12 * tela.u, 400 * tela.u); radius: 8 * tela.u; clip: true; color: tela.escuro ? "#141E44" : "#FFFFFF"; border.width: 1; border.color: tela.cLinha
            Keys.onEscapePressed: fechar(); Keys.onReturnPressed: { escolhido(foco); fechar() } Keys.onSpacePressed: { escolhido(foco); fechar() }
            Keys.onUpPressed: foco = Math.max(0, foco - 1); Keys.onDownPressed: foco = Math.min(total - 1, foco + 1)
            Flickable { anchors.fill: parent; anchors.margins: 6 * tela.u; contentHeight: lista.height; Column { id: lista; width: parent.width } }
        }
        component Opcao: Rectangle {
            id: op
            property string texto
            property bool atual
            property bool focada
            signal clicado
            width: parent ? parent.width : 0; height: 40 * tela.u; radius: 4 * tela.u; color: ponta.containsMouse || focada ? (tela.escuro ? "#26FFFFFF" : "#141F3F8F") : "transparent"
            Texto { x: 12 * tela.u; width: parent.width - 50 * tela.u; anchors.verticalCenter: parent.verticalCenter; text: op.texto; font.weight: op.atual ? Font.DemiBold : Font.Normal }
            Icone { visible: op.atual; nome: "check"; width: 18 * tela.u; anchors.right: parent.right; anchors.rightMargin: 12 * tela.u; anchors.verticalCenter: parent.verticalCenter }
            MouseArea { id: ponta; anchors.fill: parent; hoverEnabled: true; onClicked: op.clicado() }
        }

        MouseArea { anchors.fill: parent; z: 4; visible: menuSessoes.visible || menuContas.visible; onClicked: { menuSessoes.visible = false; menuContas.visible = false; senha.forceActiveFocus() } }
        Menu {
            id: menuSessoes
            marcado: tela.sessao; total: sessoes.count; onEscolhido: qual => tela.sessao = qual
            Repeater {
                id: sessoes
                model: sessionModel
                // A Manutenção nunca fica como escolha padrão: depois dela, volta para a sessão estável.
                Component.onCompleted: {
                    var nomes = []
                    for (var i = 0; i < count; i++) nomes.push(itemAt(i) ? String(itemAt(i).file) : "")
                    if (!/gurim-manutencao/.test(nomes[tela.sessao] || "")) return
                    var outra = nomes.findIndex(n => /gurim-desktop\.desktop$/.test(n))
                    if (outra < 0) outra = nomes.findIndex(n => !/gurim-manutencao/.test(n))
                    if (outra >= 0) tela.sessao = outra
                }
                delegate: Opcao {
                    required property int index
                    required property string name
                    required property string file
                    texto: name; atual: tela.sessao === index; focada: menuSessoes.foco === index
                    onAtualChanged: if (atual) tela.nomeSessao = name
                    Component.onCompleted: if (atual) tela.nomeSessao = name
                    onClicado: { menuSessoes.escolhido(index); menuSessoes.fechar() }
                }
            }
        }
        Menu {
            id: menuContas
            marcado: tela.usuario; total: contas.count; onEscolhido: qual => { tela.usuario = qual; senha.text = ""; tela.aviso = "" }
            Repeater {
                id: contas
                model: userModel
                delegate: Opcao {
                    required property int index
                    required property string name
                    required property string realName
                    required property string icon
                    function usar() { tela.conta = name; tela.nomeConta = realName || name; /* a foto genérica do SDDM não conta */ tela.fotoConta = icon.endsWith("/faces/.face.icon") ? "" : icon }
                    texto: realName || name; atual: tela.usuario === index; focada: menuContas.foco === index
                    onAtualChanged: if (atual) usar()
                    Component.onCompleted: if (atual) usar()
                    onClicado: { menuContas.escolhido(index); menuContas.fechar() }
                }
            }
        }

        Rectangle {
            visible: tela.teste; anchors.horizontalCenter: parent.horizontalCenter; y: 20 * tela.u; z: 9; width: textoSair.implicitWidth + 40 * tela.u; height: 44 * tela.u; radius: 4 * tela.u; color: tela.cBotao
            Texto { id: textoSair; anchors.centerIn: parent; text: "Teste: clique aqui ou aperte Esc para sair"; color: "#FFFFFF"; font.weight: Font.DemiBold }
            MouseArea { anchors.fill: parent; onClicked: tela.Window.window.close() }
        }

        Vidro {
            visible: energia.width > 0
            opacity: tela.chegada * (1 - tela.saida)
            transform: Translate { y: (40 * (1 - tela.chegada) + 30 * tela.saida) * tela.u }
            width: energia.width + 24 * tela.u; height: 60 * tela.u; x: parent.width - width - 36 * tela.u; y: parent.height - height - 26 * tela.u
            Row {
                id: energia
                anchors.centerIn: parent; spacing: 8 * tela.u
                BotaoIcone { visible: sddm.canSuspend; nome: "moon"; dica: "Suspender"; onClicado: sddm.suspend() }
                BotaoIcone { visible: sddm.canReboot; nome: "rotate-cw"; dica: "Reiniciar"; onClicado: sddm.reboot() }
                BotaoIcone { visible: sddm.canPowerOff; nome: "power"; dica: "Desligar"; onClicado: sddm.powerOff() }
            }
        }
    }

    // O escuro do carregamento por cima de tudo. Não segura o mouse nem o teclado.
    Rectangle { anchors.fill: parent; z: 20; color: "#060C1C"; opacity: Math.max(tela.noite, tela.saida); visible: opacity > 0 }
    Item {
        z: 21; anchors.fill: parent; visible: tela.principal && tela.noite > 0
        Image { source: "animacao/halo.png"; width: 480 * tela.u; height: width; x: (parent.width - width) / 2; y: (parent.height - height) / 2 - 85 * tela.u; opacity: Math.max(0, tela.noite * 2 - 1) }
        Item {  // as 16 poses estão lado a lado numa imagem só
            readonly property real ida: 1 - tela.noite
            property int pose: 0
            NumberAnimation on pose { from: 0; to: 16; duration: 290; loops: Animation.Infinite; running: tela.noite > 0 }
            width: 259 * tela.u; height: width; clip: true
            x: (parent.width - width) / 2 + 420 * tela.u * ida; y: (parent.height - height) / 2 + (-85 + 82 * ida - 110 * Math.sin(ida * Math.PI)) * tela.u
            scale: 1 + .85 * ida; opacity: Math.min(1, tela.noite * 3)
            Image { source: "animacao/ave.png"; height: parent.height; width: height * 16; x: -(parent.pose % 16) * parent.width; smooth: true }
        }
    }
}
