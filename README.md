<p align="center">
  <img src="icone/fonte/greenbeard_1024.png" width="180" alt="Ícone do Greenbeard">
</p>

<h1 align="center">Greenbeard</h1>

<p align="center">
  <b>O pirata que mantém sua bandeira verde hasteada.</b><br>
  App de barra de menus para macOS que mexe o mouse de leve quando você fica parado,
  para o seu status continuar <b>ativo</b>.
</p>

<p align="center">
  <img alt="macOS 12+" src="https://img.shields.io/badge/macOS-12%2B-black?logo=apple">
  <img alt="Python 3.9" src="https://img.shields.io/badge/Python-3.9-3776AB?logo=python&logoColor=white">
  <img alt="PyObjC" src="https://img.shields.io/badge/PyObjC-AppKit%20%7C%20Quartz-2ea44f">
  <img alt="versão" src="https://img.shields.io/badge/vers%C3%A3o-4.2-2ea44f">
</p>

---

## O que é

- Fica **só na barra de cima** do Mac: sem Dock, sem janela, sem pop-up.
- **Liga e desliga com um clique** no ícone.
- **Abre sozinho** quando o Mac liga e **volta sozinho** se travar (mas não se você escolher *Sair*).
- Só age quando você está parado, e **para na hora** em que você mexe o mouse, digita, clica ou rola a tela.
- O movimento é curto, curvo e com velocidade variada, como o de uma mão de verdade. O cursor fica perto de onde você o deixou e longe das bordas.
- Leve: cerca de **40 MB** de memória e **~1% de CPU** enquanto mexe.

## O ícone da barra

| Ícone | Quer dizer |
|---|---|
| <img src="icone/barra/parado@2x.png" width="18"> cursor com barba | ligado, esperando você ficar parado (o menu mostra quantos segundos faltam) |
| <img src="icone/barra/mexendo@2x.png" width="18"> **verde**, com risquinhos | mexendo o mouse por você, com um **círculo colorido** em volta do cursor |
| cinza | desligado, pausado, fora do horário, bateria baixa, tela bloqueada ou um app da lista na frente |
| laranja ⚠️ | falta a permissão de Acessibilidade |
| ` 12m` ao lado | quanto falta da pausa (ou para desligar sozinho) |

## O painel

Clique no ícone e abre um painel com cartões (visual inspirado no AlDente). Com o **botão direito**, abre o menu completo.

<p align="center"><img src="docs/painel.png" width="320" alt="Painel do Greenbeard"></p>

- **Cabeçalho**: estado atual e a chave grande de liga/desliga (e o aviso de permissão, se faltar).
- **Hoje**: presença simulada e movimentos do dia, mais o total dos últimos 7 dias.
- **Começar após**: slider de 5 s a 5 min.
- **Pausar**: 15m, 30m, 1h, 2h ou até amanhã às 8h, e o botão Retomar.
- **Desligar sozinho**: depois de 1h, 2h, 4h, 8h ou nunca.
- **Movimento**: intensidade (mínima, leve, normal ou ampla), círculo no cursor, não deixar o Mac dormir e descansar com a bateria baixa.
- **Rodapé**: versão, ajustes e sair.

## O menu (botão direito)

- **Hoje**: presença simulada e movimentos do dia. Passe o mouse para ver os últimos 7 dias.
- **Ativar / Desativar**, **Pausar por** (15 min a 2 h, ou até amanhã às 8h) e **Desligar sozinho daqui a** (1 a 8 h).
- **Ajustes**:
  - começar após ficar parado (5 s a 5 min)
  - funcionar sempre, ou só em dias úteis e horários
  - círculo no cursor: ligar ou desligar, tamanho e cor
  - intensidade do movimento: mínima, leve, normal ou ampla
  - não deixar o Mac dormir enquanto ativo
  - descansar com a bateria abaixo de 20%
  - não mexer quando certos apps estão na frente
  - abrir ao ligar o Mac, ver o registro, abrir a pasta de dados e restaurar o padrão

## Instalar

Abra o **Terminal** e cole:

```bash
curl -fsSL https://raw.githubusercontent.com/jotapefernandes/greenbeard-macos/main/instalar.sh | bash
```

O instalador baixa a última versão e cria o `Greenbeard.app` em Aplicativos. Ele também faz o app abrir junto com o Mac. Se faltarem as Ferramentas de Linha de Comando da Apple (grátis), ele abre a instalação delas: depois é só rodar o comando de novo.

Depois, em **Ajustes do Sistema → Privacidade e Segurança → Acessibilidade**, ligue o **Greenbeard**. Isso só é preciso uma vez.

Para remover tudo:

```bash
curl -fsSL https://raw.githubusercontent.com/jotapefernandes/greenbeard-macos/main/desinstalar.sh | bash
```

### Atualizações

Clique em **Procurar atualizações** (o ícone de setas no rodapé do painel ou no menu do botão direito). Se houver versão nova, o Greenbeard baixa, instala e reabre sozinho, sem pedir a permissão de novo. Ele também confere uma vez por dia e avisa no menu.

### Idioma / Language

O Greenbeard fala **português** e **inglês** e segue o idioma do Mac. Para trocar: botão direito → Ajustes → Idioma / Language.

*Greenbeard speaks Portuguese and English and follows your Mac's language. To change it: right-click → Settings → Language.*

## Como funciona

```
Greenbeard.app  (só um lançador nativo em C + o ícone)
   └─ inicia  ~/Library/Application Support/Greenbeard/venv/bin/python greenbeard.py
                 ├─ barra de menus (NSStatusItem, sem Dock)
                 ├─ robô em segundo plano (CGEventPost para mexer o cursor)
                 └─ círculo em volta do cursor (janela transparente)
LaunchAgent local.greenbeard  →  abre no login e reabre se travar
```

O programa fica **fora** do `.app`. Assim, uma atualização do código não mexe na assinatura do app e o macOS não pede a permissão de novo. O app só é refeito quando o lançador ou o ícone mudam.

| Onde | O quê |
|---|---|
| `/Applications/Greenbeard.app` | lançador + ícone (não mova nem apague: o macOS pediria a permissão de novo) |
| `~/Library/Application Support/Greenbeard/` | `greenbeard.py`, `barra/` (ícones), `config.json`, `estatisticas.json`, `venv/` |
| `~/Library/Logs/Greenbeard.log` | registro |

## Pastas do projeto

```
codigo/      greenbeard.py (o app) · lancador.c (executável do .app)
icone/       AppIcon.icns + AppIcon.iconset · barra/ (ícones da barra) · fantasma/ (variação) · fonte/ (arte em 1024)
             montar_barra.py (gera o ícone "parado" da barra)
arte/        arte original, mockups e o prompt usado para criá-la
testes/      teste_app.py (teste automático, não mexe no cursor de verdade)
instalar.sh · desinstalar.sh · rodada.sh
```

## Desenvolvimento

```bash
./rodada.sh <número> <nome-curto>   # compila, testa, guarda em versoes/ e instala
```

Para rodar só o teste:

```bash
"$HOME/Library/Application Support/Greenbeard/venv/bin/python" testes/teste_app.py codigo/greenbeard.py
```

`./instalar.sh --refazer-app` força o app a ser refeito (aí é preciso dar a permissão de novo).

## Histórico

| Versão | O que mudou |
|---|---|
| 1.x | De `mouse.py` para app de barra de menus, depois 25 rodadas de melhoria: pausa, horários, bateria, estatísticas, círculo no cursor, apps excluídos… |
| 2.x | Reabre sozinho se travar; programa fora do `.app` para não perder a permissão |
| 3.0 | Novo nome: **Greenbeard**, com arte e ícone novos |
| 3.1 | Menos recursos: memória de 68 → 41 MB, CPU de ~2,7% → ~1,3% |
| 3.2 | Ícones oficiais do pacote de arte (app, barra de menus e variação fantasma) |
| 4.0 | Teste de painel com funções de energia no estilo do AlDente (retirado na 4.1) |
| 4.0.1 | Corrige o travamento ao clicar no ícone da barra |
| 4.1 | Volta às funções originais, agora num painel com cartões; ícone visível na barra escura do macOS 26 |
| 4.2 | Português e inglês (automático pelo idioma do Mac), botão de procurar atualizações e instalação com um comando |
