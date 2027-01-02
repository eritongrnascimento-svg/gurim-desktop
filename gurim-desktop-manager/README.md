# Desktop Manager

Instala, liga, desliga e escolhe entre o Gurim Desktop e o KDE Plasma. **Versão alfa 3.**

- **Desligar:** a área some da tela de entrada e continua instalada. O arquivo do pacote não muda: vai uma cópia com `Hidden=true` para `/usr/local/share`.
- **Sempre há uma entrada:** o programa nega desligar ou desinstalar a única área que funciona. Ao ligar o PC, `gurim-desktop-manager.service` confere isso de novo.
- **Desinstalar:** simula antes e para se outro programa fosse sair junto.
- **Desinstalar:** tira a área de trabalho inteira, com as peças que só ela usava. Se ela estiver aberta, sai quando o PC ligar de novo. Nunca desinstala as duas.
- **Plasma X11:** só aparece na tela de entrada quando o Plasma é o escolhido.
- **Remover o Desktop Manager:** as duas áreas voltam a aparecer.

`gurim-desktop-manager --primeiro` abre a escolha do primeiro uso. `--apps` abre só os apps do Gurim.

## Gerar o pacote

```bash
bash empacotar.sh
```

O resultado fica em `dist/`. Duas gerações da mesma fonte dão o mesmo arquivo.

## Por onde começar a revisão

| Arquivo | O que faz |
|---|---|
| `aplicar` | a única parte que roda como administrador, pelo pkexec |
| `gestor/ambientes.py` | a regra das sessões |
| `gestor/apps.py` | os únicos nomes de app que chegam ao apt |
| `testes/regras.py` | quebra a regra de propósito, numa pasta temporária |

`testes/tela.py` precisa de uma sessão isolada. Não rode na sua sessão.

## Limites conhecidos

- Falta testar queda de energia no meio de uma instalação.
- A entrada automática, sem senha, só foi testada com arquivos simulados.

Licença: GPL-3.0 ou posterior. Ícones: Lucide, ISC.
