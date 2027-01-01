# Gurim Desktop Environment (GDE), beta

Ambiente de área de trabalho do Gurim OS: une a [Gurim Shell](https://github.com/eritongrnascimento-svg/gurim-shell) (a Ilha) a um compositor próprio, sem usar o Plasma nem o KWin.

![Janelas com vidro no Gurim Desktop](capturas/2-janelas.webp)

**É a primeira beta.** Ela aparece como mais uma opção na tela de entrada. O Plasma continua instalado e igual, e você pode voltar a ele quando quiser.

## Instalar

Precisa do Gurim OS 0.5.6, 64 bits. Baixe o instalador, leia se quiser e rode, sem `sudo`:

```bash
curl --proto '=https' -fsSLO https://raw.githubusercontent.com/eritongrnascimento-svg/gurim-desktop/main/instalar.sh
bash instalar.sh
```

O instalador:

1. baixa os três pacotes desta página de [versões](https://github.com/eritongrnascimento-svg/gurim-desktop/releases);
2. confere a assinatura oficial do Gurim e cada arquivo, e para se algo não bater;
3. mostra o que vai fazer e pergunta antes;
4. instala sem remover nenhum programa;
5. liga a tela de login do Gurim, com a sessão **Manutenção** e a volta automática.

Depois, reinicie e escolha **Gurim Desktop (GDE)** na tela de login.

Outras opções: `--sem-login` (não troca a tela de login), `--de-novo` (reinstala por cima), `--estado` e `--remover`.

Para atualizar, use o **Gurim Update**: as versões novas chegam pelo repositório do Gurim. O instalador também atualiza.

## Se algo der errado

- Escolha a sessão do Plasma na tela de login: ela continua lá.
- A sessão **Manutenção** abre, depois da senha, um menu para voltar ao login antigo, abrir o terminal, reiniciar ou desligar.
- Se ninguém conseguir entrar pela tela nova, a de antes volta sozinha ao reiniciar.
- Sumiu algum app do menu ou da dock? Rode `gurim-desktop-reparar`, sem `sudo`. Ele mostra o que achou, pergunta e conserta, sem apagar apps, arquivos ou senhas. Com `--so-olhar`, só mostra. Quem está na beta 2.7 ou anterior roda assim:

  ```bash
  curl --proto '=https' -fsSLO https://raw.githubusercontent.com/eritongrnascimento-svg/gurim-desktop/main/reparar.sh
  bash reparar.sh
  ```

- `sudo gurim-login voltar` desfaz só a tela de login. `bash instalar.sh --remover` tira tudo.

Relate problemas em [Issues](https://github.com/eritongrnascimento-svg/gurim-desktop/issues). Não coloque senhas nem dados pessoais. Falhas de segurança: veja [SECURITY.md](SECURITY.md).

## O que já tem

- Área de trabalho com ícones, atalhos e menu; janelas no modo Tradicional ou Tile.
- Configurações próprias, com busca no GurimPad.
- Vidro, Translúcido e Opaco na Ilha, nas Configurações e nos apps do Gurim. O vidro pode mostrar o papel de parede ou as janelas de trás.
- Animações à escolha, com cinco jeitos de minimizar. Ao ligar o PC, um passarinho voa do carregamento até a tela de login e a área de trabalho. Desligar: `sudo gurim-login carregamento desligar` (ao ligar) e Configurações > Animações (ao entrar).
- Tela de bloqueio e de login com senha ou PIN, pedido de senha, aviso de app travado e pergunta ao conectar outra tela.

![Configurações](capturas/3-configuracoes.webp)

![Animações](capturas/4-animacoes.webp)

![Tela de bloqueio](capturas/5-bloqueio.webp)

![Visão geral, com as áreas no topo e a busca](capturas/6-visao-geral.webp)

As capturas são reais, feitas em ambiente de teste.

## O que falta e o que saber antes

- Foi usada em um PC com NVIDIA. Ainda não foi testada em placas AMD e Intel.
- Faltam lupa, teclado na tela fora do bloqueio e o espelhamento de telas.
- Um programa que já roda na sua conta ainda pode chamar as ferramentas autorizadas (`grim`, `wl-paste`) para ver a tela ou o que foi copiado. Com o Gurim Teclado Virtual instalado, também pode usar o ajudante dele para digitar.
- O Gurim Files já aberto só muda de acabamento quando é aberto de novo.
- Na primeira entrada, uma tela oferece os apps do Gurim que você ainda não tem. Nenhum é obrigatório.
- Gravar a tela pelo Gurim Captura precisa da versão 1.3.2 ou mais nova do app. Compartilhar a tela ou uma janela com outros programas funciona, com 59 imagens diferentes por segundo no OBS a 60 quadros, em uma tela virtual de 60 Hz.

## Como é feito

- **Compositor:** [Umbriel](https://github.com/noctalia-dev/umbriel) 1.1.0 e wlroots 0.20.3, com as mudanças de [`umbriel/gurim.patch`](umbriel/gurim.patch) e [`wlroots/gurim.patch`](wlroots/gurim.patch). Cuida só das janelas; não aparece como interface.
- **Gravar e compartilhar a tela:** [xdg-desktop-portal-wlr](https://github.com/emersion/xdg-desktop-portal-wlr) 0.9.0, sem mudanças. Só esta sessão usa essa cópia.
- **Barra, dock, GurimPad, central e avisos:** a Gurim Shell, o mesmo pacote que roda no Plasma.
- **Este repositório:** a sessão que liga os dois, as Configurações, a área de trabalho, o bloqueio, a tela de login, o PIN e os scripts que geram os pacotes.

A sessão lê do Plasma as telas, o teclado, o cursor e o papel de parede da primeira vez. Os apps do Gurim funcionam com ou sem ela.

## Atalhos

| Tecla | Ação |
|---|---|
| Super | GurimPad |
| Super + W | Visão geral: áreas, busca e todas as janelas |
| Super + Tab | Áreas em sequência |
| Super + I | Configurações |
| Super + ← ou → | Metade da tela |
| Super + ↑ ou ↓ | Maximizar ou minimizar |
| Super + L | Bloquear |
| Super + V | Copiados |
| Print Screen | Capturar a tela |
| Super + Print Screen | Foto do monitor atual |
| Shift + Print Screen | Foto de todas as telas |
| Super + Shift + Print Screen | Foto de uma região |
| Ctrl + Alt + Delete | Tela de sair |

Os atalhos já definidos no Plasma valem por cima destes, lidos a cada entrada.

Para mudar qualquer ajuste, crie `~/.config/gurim-desktop/umbriel.toml`; ele vale por cima de [`sessao/umbriel.toml`](sessao/umbriel.toml). Se tiver um erro ao entrar, a sessão abre sem ele.

## Tela de entrada

O `gurim-login` é um pacote separado, com um tema para o SDDM. Instalar o pacote não troca nada; quem liga a tela é o instalador da beta ou o comando `ativar`:

```bash
gurim-login testar
sudo gurim-login ativar
sudo gurim-login voltar
```

Se ninguém conseguir entrar pela tela nova, a de antes volta sozinha no início seguinte. A sessão **Manutenção**, na escolha de sessão,
abre depois da senha um menu em texto: voltar ao login antigo, terminal, reiniciar e desligar.

## Login por PIN

O `gurim-pin` é um pacote separado e opcional. Com ele, a pessoa entra e desbloqueia a tela com um PIN de 4 a 12 números:

```bash
gurim-pin definir
```

- A senha continua funcionando nos mesmos lugares e é a única aceita pelo `sudo` e pelos pedidos de administrador.
- Cinco erros travam o PIN por 15 minutos. A senha não trava.
- O PIN é guardado como resumo `scrypt`, que só o root lê.
- Instalar não muda nada: o PIN só liga quando é criado. Remover o pacote devolve a entrada como era.
- Quem entra por PIN precisa digitar a senha quando um app pedir as senhas salvas (KWallet ou GNOME Keyring).
- A tela de entrada é a mesma para todas as sessões, então o PIN também vale para entrar no Plasma. O bloqueio de tela do Plasma continua só com a senha.

## Gerar os pacotes

No Ubuntu 26.04, com as dependências de compilação do [Umbriel](https://github.com/noctalia-dev/umbriel), do [wlroots](https://gitlab.freedesktop.org/wlroots/wlroots) e do [xdg-desktop-portal-wlr](https://github.com/emersion/xdg-desktop-portal-wlr) instaladas, e mais o `librsvg2-bin` e o `python3-pil`, que desenham os ponteiros:

```bash
LIMPO=1 bash empacotar.sh
bash login/empacotar.sh
bash pin/empacotar.sh
```

As versões exatas do Umbriel, do wlroots e do portal ficam em [`fontes.sh`](fontes.sh).

## Licença

GPL-3.0 ou posterior. O Umbriel (© Umbriel Authors), o wlroots (© Drew DeVault, Jari Vetoniemi e colaboradores) e o xdg-desktop-portal-wlr (© emersion) são distribuídos sob a licença MIT; os textos estão em [`empacotamento/copyright`](empacotamento/copyright).
