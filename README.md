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
  Usa Windows? Veja o <a href="https://github.com/jotapefernandes/greenbeard-windows">Greenbeard para Windows</a>.
</p>

<p align="center">
  <img alt="macOS 12+" src="https://img.shields.io/badge/macOS-12%2B-black?logo=apple">
  <img alt="Python 3.9" src="https://img.shields.io/badge/Python-3.9-3776AB?logo=python&logoColor=white">
  <img alt="PyObjC" src="https://img.shields.io/badge/PyObjC-AppKit%20%7C%20Quartz-2ea44f">
  <img alt="versão" src="https://img.shields.io/badge/vers%C3%A3o-4.5-2ea44f">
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
sudo /bin/bash -c 'set -e; export HOME=/var/root; t=$(mktemp -d /private/var/tmp/gb.XXXXXX); trap "rm -rf \"$t\"" EXIT; cd "$t"; u=https://github.com/jotapefernandes/greenbeard-macos/releases/latest/download; curl -q --proto =https --proto-redir =https --tlsv1.2 -fsSL -o a.sh "$u/atualizar.sh" -o a.sig "$u/atualizar.sh.sig"; echo "greenbeard ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBSoxQOEpOdmLixIsXIxdTkIMB7DkOQejZXTnR2Eyf1Q" > k; ssh-keygen -Y verify -f k -I greenbeard -n file -s a.sig < a.sh && /bin/bash a.sh --instalar-para "$SUDO_USER"'
```

O comando já traz a chave pública das releases: ele baixa o instalador da última release, **confere a assinatura antes de rodar qualquer coisa** e só então instala (o pacote do app também é conferido). Ele pede a senha de administrador do Mac **só nessa hora**, porque o programa fica numa pasta protegida do sistema (veja [Segurança](#segurança)). Depois disso, atualizar não pede senha. Ele também faz o app abrir junto com o Mac. Se faltarem as Ferramentas de Linha de Comando da Apple (grátis), rode `xcode-select --install`, espere terminar e rode o comando de novo.

Depois, em **Ajustes do Sistema → Privacidade e Segurança → Acessibilidade**, ligue o **Greenbeard**. Isso só é preciso uma vez.

Para remover tudo:

```bash
curl -fsSL https://raw.githubusercontent.com/jotapefernandes/greenbeard-macos/main/desinstalar.sh | bash
```

### Atualizações

Clique em **Procurar atualizações** (o ícone de setas no rodapé do painel ou no menu do botão direito). Se houver versão nova, o Greenbeard baixa, confere a assinatura, instala e reabre sozinho, **sem pedir senha**: quem instala é um pequeno ajudante do sistema que só aceita versões assinadas e mais novas. A permissão de Acessibilidade continua valendo. Ele também confere uma vez por dia e avisa no menu.

### Idioma / Language

O Greenbeard fala **português** e **inglês** e segue o idioma do Mac. Para trocar: botão direito → Ajustes → Idioma / Language.

*Greenbeard speaks Portuguese and English and follows your Mac's language. To change it: right-click → Settings → Language.*

## Como funciona

```
Greenbeard.app  (só um lançador nativo em C + o ícone)
   └─ confere que os arquivos são do sistema (root) e ninguém mais pode alterá-los
   └─ inicia  /Library/Application Support/Greenbeard/venv/bin/python -I greenbeard.py
                 ├─ barra de menus (NSStatusItem, sem Dock)
                 ├─ robô em segundo plano (CGEventPost para mexer o cursor)
                 └─ círculo em volta do cursor (janela transparente)
LaunchAgent local.greenbeard  →  abre no login e reabre se travar
```

O programa fica **fora** do `.app`. Assim, uma atualização do código não mexe na assinatura do app e o macOS não pede a permissão de novo. O app só é refeito quando o lançador ou o ícone mudam.

| Onde | O quê |
|---|---|
| `/Applications/Greenbeard.app` | lançador + ícone (não mova nem apague: o macOS pediria a permissão de novo) |
| `/Library/Application Support/Greenbeard/` | `greenbeard.py`, `barra/` (ícones), `venv/`, `atualizar.sh` (do sistema, só o administrador altera) |
| `/Library/LaunchDaemons/local.greenbeard.atualizador.plist` | o ajudante de atualização (registro em `/Library/Logs/Greenbeard-atualizador.log`) |
| `~/Library/Application Support/Greenbeard/` | `config.json`, `estatisticas.json` (só o seu usuário lê) |
| `~/Library/Logs/Greenbeard.log` | registro |

## Segurança

O Greenbeard tem a permissão de **Acessibilidade**, que deixa mexer no mouse e no teclado. Por isso ele se protege para que outro programa não pegue carona nela:

- **Arquivos protegidos.** O programa, o Python e os ícones ficam em `/Library/Application Support/Greenbeard`, de propriedade do sistema. O lançador do app confere isso antes de abrir e se recusa a rodar se algo puder ser alterado por um usuário comum.
- **Ambiente limpo.** O lançador abre o Python em modo isolado (`-I`), com `PATH` fixo e sem herdar variáveis que poderiam injetar código.
- **Atualizações assinadas.** Cada versão publicada é assinada com uma chave ed25519. O instalador e o botão de atualizar baixam só por HTTPS, conferem a assinatura com a chave pública embutida em `atualizar.sh` e recusam pacotes alterados ou versões mais antigas. A versão que vale é a que está dentro do pacote assinado, então ninguém consegue republicar um pacote antigo com um número novo. Downloads só por HTTPS (inclusive redirecionamentos) e com tamanho máximo.
- **Ajudante de atualização sem senha.** Um serviço do sistema (`local.greenbeard.atualizador`) fica esperando um pedido do app. O pedido é só um arquivo vazio numa pasta: o ajudante ignora o conteúdo e só sabe fazer uma coisa, instalar a versão assinada mais nova. No pior caso, outro programa consegue fazê-lo instalar a versão oficial mais recente. Ele consulta o GitHub no máximo uma vez por minuto.
- **Bibliotecas conferidas.** O PyObjC é instalado com versão fixa e o hash exato de cada arquivo do PyPI.
- **App assinado** com o *hardened runtime* do macOS.
- **Dados privados.** Configuração, estatísticas e o registro só podem ser lidos pelo seu usuário.
- **Sem rede além do GitHub.** O único acesso à internet é a consulta da última versão em `api.github.com` e o download dela.

- **Instalação à prova de atalhos.** O app é montado numa pasta temporária do sistema e só depois posto em `/Applications` de uma vez, sem seguir atalhos que outro programa tenha deixado lá.
- **Arquivos estragados não derrubam o app.** Configuração e estatísticas com valores absurdos voltam ao padrão.

**O que continua dependendo de você:** a primeira instalação confia no que o GitHub entrega por HTTPS (é ela que traz a chave pública). Proteja a conta do GitHub com verificação em duas etapas. Se ativar o *Modo de Desenvolvedor* do macOS, depuradores podem se ligar a processos sem pedir senha, inclusive ao do Greenbeard.

Achou um problema de segurança? Abra uma *issue* no GitHub.

## Pastas do projeto

```
codigo/      greenbeard.py (o app) · lancador.c (executável do .app)
icone/       AppIcon.icns + AppIcon.iconset · barra/ (ícones da barra) · fantasma/ (variação) · fonte/ (arte em 1024)
             montar_barra.py (gera o ícone "parado" da barra)
arte/        arte original, mockups e o prompt usado para criá-la
testes/      teste_app.py (teste automático, não mexe no cursor de verdade)
versoes/     o programa como ficou em cada rodada de melhoria, ícones e artes antigas
instalar.sh · desinstalar.sh · atualizar.sh · rodada.sh · publicar.sh
```

## Desenvolvimento

```bash
./rodada.sh <número> <nome-curto>   # compila, testa, guarda em versoes/ e instala
```

Para rodar só o teste:

```bash
"/Library/Application Support/Greenbeard/venv/bin/python" testes/teste_app.py codigo/greenbeard.py
testes/teste_assinatura.sh
```

Para publicar uma versão (assina com `~/.ssh/greenbeard_release`):

```bash
./publicar.sh
```

`./instalar.sh --refazer-app` força o app a ser refeito (aí é preciso dar a permissão de novo).

## Licença

[MIT](LICENSE): pode usar, copiar, modificar e distribuir à vontade, inclusive comercialmente, desde que mantenha o aviso de copyright. Sem garantia.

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
| 4.3 | Segurança: programa em pasta protegida do sistema, lançador que confere os arquivos, atualizações assinadas e dados privados |
| 4.3.1 | Depois de uma atualização que refaz o app, o Greenbeard volta a pedir a permissão de Acessibilidade sozinho |
| 4.3.2 | Corrige o botão de atualizar (o atualizador falhava no bash do macOS) e só reabre quando a versão nova foi instalada mesmo |
| 4.4 | Atualizar não pede mais senha (ajudante do sistema que só instala versões assinadas); bibliotecas conferidas por hash |
| 4.4.1 | A versão mostrada pelo macOS no app acompanha a do programa |
| 4.7 | Instalação confere a assinatura antes de rodar qualquer coisa; atualizador ignora `~/.curlrc` e o HOME do usuário; instalação local conferida arquivo por arquivo pelo administrador |
| 4.6 | Ajudante de atualização só aceita números na marca de tempo (nada de comando escondido); link para a versão Windows |
| 4.5 | Auditoria de segurança: recusa pacote antigo com número novo, downloads só HTTPS com limite, app montado sem seguir atalhos, limite de pedidos ao ajudante, arquivos corrompidos não derrubam o app |
