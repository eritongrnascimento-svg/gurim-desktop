#!/usr/bin/python3
"""Gera ajustes.json: a lista única de páginas e ajustes. O painel tira dela os títulos e a busca do GurimPad tira os resultados."""
import json, os
P = """
# id | seção | ícone | nome | explicação | kcm do Plasma que abre esta página
# - id | ícone | título | explicação | palavras para a busca
rede | Conexões | network-wireless | Rede | Wi-Fi, cabo, VPN e compartilhamento. | networkmanagement proxy
- wifi | network-wireless | Wi-Fi | | internet sem fio wireless senha conectar
- redes | network-wireless | Redes por perto | | wifi procurar conectar sinal
- cabo | network-wired | Rede com fio | | ethernet cabo lan ip
- vpn | network-vpn | VPN | | wireguard openvpn
- compartilhar | network-wireless-hotspot | Compartilhar a internet | Cria um Wi-Fi com este PC | hotspot roteador
- aviao | airplane-mode | Modo avião | Desliga Wi-Fi e Bluetooth | radio
- uso | network-transmit-receive | Uso desde que ligou | | dados consumo download upload
- firewall | security-high | Firewall | No Gurim Segurança | proteção portas
bluetooth | Conexões | bluetooth-active | Bluetooth | Fones, controles, teclados e celular. | bluetooth
- bt_ligar | bluetooth-active | Bluetooth | | ligar desligar
- bt_seus | audio-headphones | Seus aparelhos | | fone controle parear conectar
- bt_procurar | system-search | Procurar aparelhos | | parear novo
- bt_nome | computer | Nome visível | | nome computador
- bt_visivel | view-reveal | Visível para outros | Por 3 minutos | descobrir
telas | Dispositivos | video-display | Telas | Resolução, tamanho e posição de cada tela. | kscreen nightlight
- posicao | video-joined-displays | Posição | | arrastar monitor dois segundo
- resolucao | view-fullscreen | Resolução e atualização | | hz hertz 144 4k
- escala | zoom-in | Tamanho dos itens | | escala zoom dpi
- giro | object-rotate-right | Orientação | | girar vertical retrato
- ligada | video-display | Usar esta tela | | desligar monitor
- vrr | power-profile-performance | Atualização variável (VRR) | Menos engasgo em jogos | gsync freesync
- rasgo | applications-games | Resposta imediata em tela cheia | Permite rasgo na imagem | tearing
- hdr | weather-clear | HDR | Só em telas compatíveis | cor brilho
- bits | color-select | Cores de 10 bits | Degradês mais suaves | profundidade
- luz | weather-clear-night | Luz noturna | Cor mais quente à noite | azul amarelo
- luz_temp | temperature | Intensidade da luz noturna | | kelvin quente
som | Dispositivos | audio-volume-high | Som | Saídas, microfones e o volume de cada aplicativo. | pulseaudio
- saida | audio-speakers | Saída | | áudio caixa fone hdmi falante
- volume | audio-volume-high | Volume | | áudio alto baixo
- testar | media-playback-start | Testar som | | teste
- entrada | audio-input-microphone | Entrada | | áudio microfone gravar
- volume_mic | microphone-sensitivity-high | Volume do microfone | | ganho
- apps_som | applications-multimedia | Aplicativos tocando agora | | volume app programa
- placas | audio-card | Placas e canais | | surround 5.1 perfil estéreo
mouse | Dispositivos | input-mouse | Mouse e touchpad | Velocidade, rolagem, ponteiro e gestos. | mouse touchpad cursortheme
- m_vel | power-profile-performance | Velocidade do ponteiro | | sensibilidade dpi
- m_acel | go-up | Aceleração | | mira precisão
- m_rol | view-sort-descending | Velocidade da rolagem | | scroll roda
- m_inv | object-flip-vertical | Inverter a rolagem | | natural
- m_mao | input-mouse | Botão principal | | canhoto esquerdo direito
- p_tam | zoom-in | Tamanho do ponteiro | | cursor seta
- p_esc | view-conceal | Esconder ao digitar | | cursor
- t_lig | input-touchpad | Usar o touchpad | | ligar desligar
- t_toque | input-touchpad | Tocar para clicar | | tap
- t_arr | input-touchpad | Tocar e arrastar | |
- t_nat | object-flip-vertical | Rolagem natural | | inverter
- t_dig | input-keyboard | Desligar ao digitar | | palma
- t_mou | input-mouse | Desligar com mouse ligado | |
- t_dir | input-touchpad | Clique direito | | dois dedos canto
- g_cima | go-up | Três dedos para cima e para baixo | | gesto visão geral
- g_lado | go-next | Três dedos para o lado | | gesto área
teclado | Dispositivos | input-keyboard | Teclado e atalhos | Idioma, repetição e atalhos. | keyboard keys
- idiomas | preferences-desktop-locale | Idiomas do teclado | | layout abnt br us
- espera | appointment-soon | Espera para repetir | | atraso tecla
- repete | media-playlist-repeat | Velocidade da repetição | | tecla
- numlock | input-dialpad | Num Lock ao ligar | | numérico
- atalhos | preferences-desktop-keyboard-shortcuts | Atalhos | | combinação teclas
- novo_atalho | list-add | Novo atalho | Abre um programa ou comando | combinação criar
toque | Dispositivos | input-tablet | Toque e caneta | Tela sensível e mesa digitalizadora. | touchscreen tablet
- toque_lig | input-touchpad | Tela sensível | | touch dedo
- toque_tela | video-display | Tela ligada ao toque | | touch monitor
- caneta | input-tablet | Mesa digitalizadora | | wacom caneta stylus
- caneta_tela | video-display | Área usada pela caneta | | wacom monitor
- caneta_mao | object-flip-horizontal | Canhoto | Gira a mesa | wacom
impressoras | Dispositivos | printer | Impressoras e controles | Impressoras, controles de videogame e câmeras. | printer_manager gamecontroller
- lista_imp | printer | Impressoras | | imprimir fila
- nova_imp | list-add | Nova impressora | Procura na rede e no USB | adicionar instalar
- controles | input-gaming | Controles de videogame | | joystick gamepad xbox
- cameras | camera-web | Câmeras | | webcam
tema | Aparência | preferences-color | Tema e cores | Uma escolha só. Vale para a Ilha, as janelas e os apps. | lookandfeel colors style fonts icons desktoptheme animations
- modo | weather-clear-night | Modo | | tema escuro claro dia noite
- acabamento | view-reveal | Acabamento | Na Ilha, no painel e nos apps do Gurim | vidro translúcido fosco opaco transparência desfoque
- vidro_mostra | view-paged | O vidro mostra | Atrás de cada janela | desfoque blur fundo papel de parede janelas atrás transparência
- destaque | color-select | Cor de destaque | | cor botão neon borda
- ponteiro | input-mouse | Ponteiro do mouse | Passe o mouse para ver o carregamento | cursor seta mouse bico passarinho windows mac tema
- t_letra | preferences-desktop-font | Tamanho das letras | Nos apps do Gurim e GTK | fonte texto
- restaurar | edit-undo | Refazer o tema do Gurim | Se a aparência ficar misturada | restaurar consertar
papel | Aparência | preferences-desktop-wallpaper | Papel de parede | Imagem da área de trabalho, do bloqueio e do login. | wallpaper
- galeria | image-x-generic | Imagens | | fundo foto wallpaper
- slides | folder-open | Slideshow | Adicionar pasta de imagens | apresentação intervalo papel de parede
- outra | folder-open | Escolher outra imagem | | arquivo foto fundo
- login | system-users | Imagem da tela de login | Pede a sua senha | fundo login entrada sddm
janelas | Aparência | focus-windows | Janelas | Como as janelas abrem, encaixam e se movem. | kwinoptions kwinrules kwindecoration kwineffects kwintabbox kwinscreenedges kwin_effects
- organizar | view-grid | Modo Tile | Põe as janelas lado a lado | tradicional mosaico lado organizar
- posicoes | window-new | Posições e grupos | Monte um grupo e abra tudo no lugar | grupos salvar organizar posição layout arrastar juntos
- centro | format-justify-center | Abrir no centro da tela | | centralizar meio janela nova posição automática
- lado | view-dual | Lado dos botões | | fechar minimizar maximizar esquerda direita
- foco | input-mouse | Ativar a janela | | passar mouse clicar foco
- encaixe | view-dual | Encaixar ao arrastar para a borda | | metade snap zonas
- barra | view-grid | Layouts ao arrastar | Solte a janela num lugar da barra do topo | snap barra encaixar grade
- botoes | window-new | Layouts nos botões da janela | Pare o mouse em fechar ou maximizar | snap encaixar minimizar grade
- opaca | view-conceal | Transparência ao arrastar | | opacidade
tile | Aparência | view-grid | Modo Tile | As janelas se arrumam sozinhas, lado a lado. | kwin_tiling
- t_ligar | view-grid | Usar o modo Tile | | ligar desligar tradicional mosaico lado a lado
- t_arranjo | view-dual | Como as janelas se arrumam | | arranjo dividir principal pilha colunas layout
- t_ponteiro | input-mouse | Nova janela do lado do ponteiro | | mouse divisão
- t_manter | view-dual | Manter as divisões como estão | Não rearruma ao fechar uma janela | direção
- t_tamanho | zoom-fit-best | Tamanho da principal | | largura
- t_lado | view-dual | Lado da principal | | esquerda direita meio
- t_coluna | view-dual | Largura da coluna | Nas próximas janelas | tamanho rolar
- t_centro | format-justify-center | Centralizar a janela em uso | | coluna meio
- t_botoes | window-close | Botões da janela | Só na barra do sistema | fechar minimizar maximizar botão
- t_soltas | window-new | Abrir soltas | Calculadora, avisos e vídeo flutuante | flutuante janela solta pip
- vao | view-paged | Vão entre as janelas | | espaço gap
- borda | checkbox-checked | Borda na janela em uso | Na cor de destaque | cor contorno neon
- t_atalhos | input-keyboard | Atalhos no Tile | | teclado setas mover soltar
animacoes | Aparência | media-playback-start | Animações | Como as janelas abrem, fecham e vão para a dock. | kwineffects kwin_animations
- an_abrir | window-new | Ao abrir | | animação janela zoom
- an_fechar | window-close | Ao fechar | | animação janela
- an_minimizar | go-down | Ao minimizar | | animação dock lâmpada mágica gênio
- animar | media-playback-start | Usar animações | | efeitos movimento desligar
- an_ritmo | power-profile-performance | Ritmo | | suave rápido elástico curva
- veloc | appointment-soon | Duração | | rápido lento velocidade
- gelatina | weather-windy | Janela gelatina | Balança ao arrastar | instável efeito wobbly
- ent_anima | media-playback-start | Entrada suave | O passarinho voa até tudo ficar pronto | login iniciar cortina gurim
- ent_som | audio-volume-high | Som ao entrar | Três notas curtas | login iniciar barulho música
areas | Aparência | view-app-grid | Áreas de trabalho | Áreas, visão geral e os ícones que aparecem. | kwin_virtualdesktops
- quantas | view-app-grid | Quantas áreas | Em cada tela | desktops virtuais número
- volta | media-playlist-repeat | Da última voltar à primeira | | circular
- eixo | object-flip-horizontal | Direção | | lado cima
- a_atalhos | input-keyboard | Atalhos das áreas | | trocar mover
- v_botao | view-app-grid | Botão da visão geral | Mostra todas as janelas | overview exposé dock ilha lixeira
- v_alt | input-keyboard | Alt + Tab | | trocar janela overview visão geral
- ic_pessoal | user-home | Pasta pessoal | | ícone área de trabalho mostrar home
- ic_computador | computer | Computador | | ícone área de trabalho mostrar disco sistema
- ic_lixeira | user-trash | Lixeira | | ícone área de trabalho mostrar
- ic_volumes | drive-removable-media | Discos e pendrives | | ícone área de trabalho mostrar volumes usb hd
avisos | Sistema | preferences-system-notifications | Notificações | Quem mostra os avisos é a Ilha. | notifications
- teste | preferences-system-notifications | Mandar um aviso | Para ver como fica | testar
- np_ligado | notifications-disabled | Não perturbe | Os avisos vão só para a lista | silenciar calar silêncio
- np_tempo | chronometer | Só por um tempo | | não perturbe silenciar 1 hora amanhã
- np_agenda | appointment-soon | Todo dia, no horário | | não perturbe silenciar noite programar
- np_de | go-next | Começa | | não perturbe horário
- np_ate | go-previous | Termina | | não perturbe horário
- np_alarme | alarm | Calar também alarmes e chamadas | Só durante o silêncio | não perturbe som
- np_apps | starred | Podem avisar mesmo assim | | não perturbe exceção app liberar prioridade
- av_conteudo | view-reveal | Mostrar o texto dos avisos | Desligado, aparece só o nome do app | privacidade conteúdo
- ilha | preferences-system | Ajustes da Ilha | Onde aparece e sons | central
energia | Sistema | battery | Energia | Perfil, bateria e o que acontece quando você para de usar. | powerdevilprofilesconfig energyinfo
- perfil | power-profile-performance | Perfil | | desempenho economia equilibrado
- bateria | battery | Bateria | | carga porcentagem
- tela_tomada | video-display | Apagar a tela, na tomada | | desligar monitor tempo
- dorme_tomada | weather-clear-night | Suspender, na tomada | | dormir
- tela_bateria | video-display | Apagar a tela, na bateria | | desligar monitor tempo
- dorme_bateria | weather-clear-night | Suspender, na bateria | | dormir
- consumo | utilities-system-monitor | Consumo agora | | watts temperatura placa de vídeo processador gasto
- jogo_auto | applications-games | Modo jogo automático | Dá prioridade ao jogo aberto | gamemode gurim jogos
- jogo_energia | power-profile-performance | Desempenho enquanto joga | Volta ao fechar o jogo | gurim jogos perfil
- jogo_fps | view-statistics | Mostrar FPS nos jogos | Vale na próxima entrada | mangohud quadros
- jogo_mais | input-gaming | Mais opções de jogos | No Gurim Jogos | proton ntfs núcleos
apps | Sistema | application-x-executable | Aplicativos | Apps padrão e início automático. | componentchooser filetypes autostart
- padrao | starred | Abrir sempre com | | navegador email pdf vídeo música foto terminal padrão
- tipo | text-x-generic | Padrão por tipo de arquivo | | extensão jpg pdf mp4 zip abrir com associação
- iniciar | media-playback-start | Abrir ao entrar | | início automático inicialização autostart
- loja | system-software-install | Instalar e remover apps | Na Gurim Store | loja desinstalar
idioma | Sistema | preferences-desktop-locale | Idioma e hora | Idioma, data, hora e fuso. | clock regionandlang
- relogio | preferences-system-time | Agora | | hora data
- ntp | view-refresh | Acertar pela internet | | relógio automático
- fuso | mark-location | Fuso | | horário cidade
- calendario | x-office-calendar | Calendário | | mês dia semana agenda
- clima | weather-few-clouds | Clima | | tempo previsão chuva temperatura cidade
- lingua | preferences-desktop-locale | Idioma do sistema | Vale na próxima entrada | português inglês
contas | Sistema | system-users | Contas | Quem usa este computador e como entra. | users
- foto | avatar-default | Sua foto | | imagem perfil avatar
- senha | dialog-password | Senha | Abre o terminal | mudar trocar
- pin | input-dialpad | PIN | Para entrar e desbloquear | código
- pessoas | system-users | Outras pessoas | | usuário conta família
privacidade | Sistema | system-lock-screen | Bloqueio e privacidade | O que fica guardado e quem pode ver. | screenlocker recentFiles
- bloq_tempo | appointment-soon | Bloquear depois de | | tela tempo sozinho
- bloq_agora | system-lock-screen | Bloquear agora | | trancar
- recentes | document-open-recent | Arquivos recentes | | histórico limpar
- copiados | edit-paste | Histórico de copiados | | área de transferência limpar
- cofre | dialog-password | Senhas guardadas | | carteira cofre
- seguranca | security-high | Proteção do computador | No Gurim Segurança | antivírus firewall
acesso | Sistema | preferences-desktop-accessibility | Acessibilidade | Ajustes para ver, ouvir e usar melhor. | access
- a_letra | preferences-desktop-font | Letras maiores | Nos apps do Gurim e GTK | texto fonte
- a_ponteiro | zoom-in | Ponteiro grande | | cursor mouse
- a_mov | media-playback-pause | Reduzir movimento | Desliga as animações | efeitos
- a_mono | audio-volume-high | Som em mono | | ouvir ouvido
- a_leitor | audio-speakers | Leitor de tela | Lê o que está na tela | orca cego voz
- a_teclado | input-keyboard | Teclado na tela | Por toque ou mouse | virtual digitar onboard acessibilidade
sobre | Sistema | computer | Sobre e drivers | O computador, a placa de vídeo e as atualizações. | about-distro energyinfo
- pc | computer | Este computador | | processador memória disco versão
- agora | utilities-system-monitor | Agora | | uso cpu ram
- driver | temperature | Uso e temperatura | No Gurim-GPU | placa de vídeo nvidia amd intel gpu
- outro_driver | package-x-generic | Outros drivers | Trocar ou voltar, se algo falhar | nvidia versão anterior
- atualizar | software-update-available | Atualizações | Programas e apps do Gurim | update versão instalar verificar
- ponto | document-open-recent | Voltar a um ponto anterior | O sistema como estava antes | backup restaurar snapshot versão
- recuperacao | drive-harddisk | Partição de emergência | Conserta o PC que não liga · beta | gurim recovery recuperação reparo boot
- dados | edit-copy | Copiar dados | Para pedir suporte | processador memória
- relatorio | help-about | Relatório para o suporte | Sem dados pessoais | ajuda problema defeito
- licencas | gurim-logo | Sobre o Gurim OS | O projeto, o código e as licenças | código aberto sobre github site licença
- apoiar | emblem-favorite | Apoiar o projeto | No site do Gurim | doar contribuir ajuda
"""
paginas = []
for linha in P.strip().splitlines():
    if not linha.strip() or linha.startswith("#"):
        continue
    c = [x.strip() for x in linha.lstrip("- ").split("|")]
    if linha.startswith("- "):
        paginas[-1]["itens"][c[0]] = {"icone": c[1], "titulo": c[2], "sub": c[3], "palavras": c[4]}
    else:
        paginas.append({"id": c[0], "secao": c[1], "icone": c[2], "nome": c[3], "sub": c[4], "kcm": ["kcm_" + k for k in c[5].split()], "itens": {}})
ids = [i for p in paginas for i in p["itens"]]
assert len(ids) == len(set(ids)), "id repetido"
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ajustes.json"), "w", encoding="utf-8") as f:
    json.dump(paginas, f, ensure_ascii=False, indent=1)
print(len(paginas), "páginas,", len(ids), "ajustes")
