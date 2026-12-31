# Gurim Safe

Cofre de senhas do Gurim OS. **Versão alfa 1.** Guarda as senhas da pessoa e as dos programas em arquivos KDBX 4, o formato do KeePass, só neste computador.

- **No Gurim Desktop:** responde aos programas no lugar do GNOME Keyring e do KWallet (`org.freedesktop.secrets`, `org.kde.kwalletd6` e portal dos Flatpaks).
- **No Plasma:** os cofres de sempre continuam atendendo.
- **Cofres antigos:** são copiados e conferidos. Os arquivos deles não são apagados nem alterados pelo Safe.
- **Entrada:** `bin/entrada` roda pelo PAM, como peça opcional, e abre o cofre com a senha da conta. Se falhar, a entrada segue normal.

## Gerar o pacote

```bash
bash empacotar.sh
```

O resultado fica em `dist/`. Duas gerações da mesma fonte dão o mesmo arquivo.

## Por onde começar a revisão

| Arquivo | O que faz |
|---|---|
| `safe/cofre.py` | cifra, chave, gravação e cópias |
| `bin/entrada` | peça do PAM, roda como root e troca para a conta da pessoa |
| `safe/servico.py`, `safe/kwallet.py` | respondem aos programas |
| `safe/quem.py` | descobre qual programa está pedindo |
| `safe/trazer.py` | copia e confere os cofres antigos |

Os testes em `testes/` precisam de uma sessão isolada, com D-Bus próprio. Não rode na sua sessão.

## Limites conhecidos

- Um programa que já roda na conta da pessoa pode tentar se passar por outro. O cofre dificulta, mas não impede.
- O PIN não abre o cofre.
- A janela ainda aparece em gravações de tela.
- Falta testar entrada por PIN e com vários usuários.

Licença: GPL-3.0 ou posterior. Ícones: Lucide, ISC.
