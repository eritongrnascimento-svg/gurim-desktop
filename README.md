# Gurim Desktop (alfa)

Ambiente de área de trabalho do Gurim OS: une a [Gurim Shell](https://github.com/eritongrnascimento-svg/gurim-shell) (a Ilha) a um compositor próprio, sem usar o KWin.

![Gurim Shell sobre o Umbriel](capturas/1-inicio.webp)

**É uma versão de testes, ainda sem pacote para baixar.** Ela aparece como mais uma opção na tela de entrada, ao lado do Plasma, que continua instalado e igual.

## Como é feito

- **Compositor:** [Umbriel](https://github.com/noctalia-dev/umbriel) 1.1.0, por enquanto sem nenhuma alteração. É ele que desenha as janelas e cuida de mouse, teclado, toque e telas.
- **Barra, dock, GurimPad, central e avisos:** a Gurim Shell, o mesmo pacote que roda no Plasma.
- **Este repositório:** a sessão que liga os dois, a aparência do Gurim, o login por PIN e os scripts que geram os pacotes.

A sessão lê do Plasma as telas, o teclado, o cursor e o papel de parede. Ela não grava nesses arquivos.

Dentro dela nenhum programa do Plasma roda, e os itens que só servem ao Plasma somem do GurimPad. Nada é desinstalado.

Se houver mais de um gerenciador de arquivos instalado, a primeira entrada pergunta qual abre as pastas. A escolha vale só nesta sessão e pode ser refeita em *Gerenciador de arquivos padrão*, no GurimPad.

![Pergunta do gerenciador de arquivos](capturas/5-gerenciador.webp)

![Janelas](capturas/2-janelas.webp)

![GurimPad](capturas/3-gurimpad.webp)

![Visão geral](capturas/4-visao-geral.webp)

As capturas são reais, feitas em máquina virtual.

## O que falta

- Mostrar na dock quais apps estão abertos e minimizar para o ícone.
- Menu do app na barra.
- Brilho, luz noturna e histórico da área de transferência.
- Tela de bloqueio com a aparência do Gurim (hoje é o `swaylock`).
- Página de Configurações própria: até lá, a engrenagem da central ainda abre a do Plasma.
- Os mesmos botões de janela nos apps que desenham a própria barra.
- Testes em placas NVIDIA, AMD e Intel. Até aqui, só máquina virtual, onde acordar da suspensão não pôde ser conferido.

## Atalhos

| Tecla | Ação |
|---|---|
| Super | GurimPad |
| Super + W | Visão geral |
| Super + ← ou → | Metade da tela |
| Super + ↑ ou ↓ | Maximizar ou minimizar |
| Super + L | Bloquear |
| Ctrl + Alt + Delete | Sair da sessão |

Para mudar qualquer ajuste, crie `~/.config/gurim-desktop/umbriel.toml`; ele vale por cima de [`sessao/umbriel.toml`](sessao/umbriel.toml). Se tiver um erro ao entrar, a sessão abre sem ele.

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

No Ubuntu 26.04, com as dependências de compilação do [Umbriel](https://github.com/noctalia-dev/umbriel) e do [wlroots](https://gitlab.freedesktop.org/wlroots/wlroots) instaladas:

```bash
bash empacotar.sh
bash pin/empacotar.sh
```

As versões exatas do Umbriel e do wlroots ficam em [`fontes.sh`](fontes.sh).

## Licença

GPL-3.0 ou posterior. O Umbriel (© Umbriel Authors) e o wlroots (© Drew DeVault, Jari Vetoniemi e colaboradores) são distribuídos sob a licença MIT; os textos estão em [`empacotamento/copyright`](empacotamento/copyright).
