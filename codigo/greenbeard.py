"""
Greenbeard — o pirata que mantém sua bandeira verde hasteada: simulador de presença na barra de menus do Mac.

Fica só no ícone da barra de cima (sem Dock, sem janela). Quando você fica parado
por alguns segundos, mexe o mouse de leve; quando você usa o mouse ou o teclado,
devolve o controle na hora.

Nunca mexe: com a tela bloqueada/apagada/no protetor, fora do horário escolhido,
com bateria baixa, com um app da lista "não mexer" na frente, ou enquanto você
segura um botão do mouse. Instalado por instalar.sh; testado por testes/teste_app.py.
"""

VERSAO = "4.7"
NOME = "Greenbeard"

import fcntl
import json
import math
import os
import random
import signal
import subprocess
import threading
import time
import traceback
from pathlib import Path

from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSMenu,
    NSMenuItem,
    NSObject,
    NSStatusBar,
    NSVariableStatusItemLength,
    NSWorkspace,
    NSURL,
    NSImage,
    NSCompositingOperationClear,
    NSGraphicsContext,
    NSColor,
    NSWindow,
    NSView,
    NSBezierPath,
    NSBackingStoreBuffered,
    NSWindowStyleMaskBorderless,
    NSScreenSaverWindowLevel,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorStationary,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSMakeRect,
    NSControlStateValueOn,
    NSImageLeft,
    NSFont,
    NSControlStateValueOff,
    NSPopover,
    NSViewController,
    NSStackView,
    NSTextField,
    NSSwitch,
    NSSlider,
    NSSegmentedControl,
    NSButton,
    NSBox,
    NSImageView,
    NSRectFillUsingOperation,
    NSCompositingOperationSourceAtop,
)
from Foundation import NSTimer, NSDistributedNotificationCenter, NSMakePoint, NSMakeSize
from PyObjCTools import AppHelper
import Quartz
import objc

ARQUIVO_LOG = Path.home() / "Library/Logs/Greenbeard.log"
ARQUIVO_CONFIG = Path.home() / "Library/Application Support/Greenbeard/config.json"
ARQUIVO_ESTATISTICAS = Path.home() / "Library/Application Support/Greenbeard/estatisticas.json"
ROTULO = "local.greenbeard"
REPOSITORIO = "jotapefernandes/greenbeard-macos"  # de onde vêm as atualizações (repositório público)
PASTA_SISTEMA = Path("/Library/Application Support/Greenbeard")  # programa protegido (root, só leitura)
ATUALIZADOR = PASTA_SISTEMA / "atualizar.sh"  # baixa, confere a assinatura e instala (como administrador)
PEDIDOS = PASTA_SISTEMA / "pedido"  # o ajudante do sistema atualiza quando aparece um arquivo aqui
PLIST_AJUDANTE = Path("/Library/LaunchDaemons/local.greenbeard.atualizador.plist")
LOG_AJUDANTE = Path("/Library/Logs/Greenbeard-atualizador.log")
CURL = ["/usr/bin/curl", "-q", "--proto", "=https", "--proto-redir", "=https", "--tlsv1.2", "-fsSL",
        "--max-filesize", "1000000", "-A", "Greenbeard-updater"]
AGENTE = Path.home() / f"Library/LaunchAgents/{ROTULO}.plist"
TEMPOS = [5, 15, 30, 60, 120, 300]   # opções de "começar após X parado"
PADRAO = {"ligado": True, "inatividade": 5, "pediu_permissao": False, "manter_acordado": True, "discreto": False, "halo": True, "intensidade": "", "horario": "sempre", "pausado_ate": 0, "poupar_bateria": True, "cor_halo": "verde", "tamanho_halo": 56, "desligar_em": 0, "apps_excluidos": [], "idioma": "auto"}
# intensidade: (alcance em px, duração do movimento em s, pausa entre movimentos em s)
INTENSIDADES = {
    "minima": ("Mínima — quase imperceptível", 4, (0.25, 0.35), (20, 40)),
    "leve": ("Leve", 15, (0.4, 0.7), (4, 8)),
    "normal": ("Normal", 50, (0.5, 1.1), (1.5, 3.0)),
    "ampla": ("Ampla", 120, (0.8, 1.5), (1.5, 3.0)),
}
# horário de funcionamento: (nome, dias da semana 0=seg..6=dom, hora início, hora fim)
HORARIOS = {
    "sempre": ("Sempre", None, 0, 24),
    "uteis_8_18": ("Dias úteis, 8h às 18h", (0, 1, 2, 3, 4), 8, 18),
    "uteis_9_18": ("Dias úteis, 9h às 18h", (0, 1, 2, 3, 4), 9, 18),
    "uteis_8_20": ("Dias úteis, 8h às 20h", (0, 1, 2, 3, 4), 8, 20),
    "todos_8_22": ("Todos os dias, 8h às 22h", (0, 1, 2, 3, 4, 5, 6), 8, 22),
}
# ───────────────── idioma: português ou inglês (automático pelo idioma do Mac) ─────────────────
IDIOMA = "pt"  # definido ao abrir: config "idioma" = auto | pt | en
IDIOMAS = {"auto": "Automático (do sistema)", "pt": "Português", "en": "English"}
EN = {
    # menu
    "Desativar": "Turn off", "Ativar": "Turn on", "Pausar por": "Pause for", "Pausar": "Pause",
    "15 minutos": "15 minutes", "30 minutos": "30 minutes", "1 hora": "1 hour", "2 horas": "2 hours",
    "4 horas": "4 hours", "8 horas": "8 hours", "Até amanhã às 8h": "Until tomorrow at 8 AM", "Sem limite": "No limit",
    "Desligar sozinho daqui a": "Turn off automatically in", "Desligar sozinho": "Turn off automatically",
    "Retomar agora": "Resume now", "Dar permissão de Acessibilidade…": "Grant Accessibility permission…",
    "Começar após ficar parado": "Start after being idle for", "Tempo": "Time", "Funcionar em": "Work during",
    "Horário": "Schedule", "Mostrar círculo enquanto mexe": "Show circle while moving",
    "Pequeno": "Small", "Médio": "Medium", "Grande": "Large", "Verde": "Green", "Azul": "Blue", "Roxo": "Purple",
    "Rosa": "Pink", "Laranja": "Orange", "Amarelo": "Yellow", "Círculo no cursor": "Circle around the cursor",
    "Círculo": "Circle", "Mínima — quase imperceptível": "Minimal — barely noticeable", "Mínima": "Minimal",
    "Leve": "Light", "Normal": "Normal", "Ampla": "Wide", "Intensidade do movimento": "Movement intensity",
    "Intensidade": "Intensity", "Sempre": "Always", "Dias úteis, 8h às 18h": "Weekdays, 8 AM–6 PM",
    "Dias úteis, 9h às 18h": "Weekdays, 9 AM–6 PM", "Dias úteis, 8h às 20h": "Weekdays, 8 AM–8 PM",
    "Todos os dias, 8h às 22h": "Every day, 8 AM–10 PM",
    "Não deixar o Mac dormir enquanto ativo": "Keep the Mac awake while active",
    "Descansar com bateria abaixo de {n}%": "Rest when battery is below {n}%",
    "Não mexer quando estes apps estão na frente": "Don't move when these apps are in front", "Apps": "Apps",
    "Abrir ao ligar o Mac": "Open at login", "Ver registro (log)…": "View log…",
    "Abrir pasta de dados…": "Open data folder…", "Restaurar ajustes padrão": "Restore default settings",
    "Ajustes": "Settings", "Sair do {nome}": "Quit {nome}", "Idioma": "Language",
    "Automático (do sistema)": "Automatic (system)",
    # estados
    "Desativado": "Off", "Pausado até {h}": "Paused until {h}", "Pausado até amanhã {h}": "Paused until tomorrow {h}",
    "Fora do horário — volta {quando}": "Outside working hours — back {quando}",
    "Bateria em {p}% — descansando para poupar": "Battery at {p}% — resting to save power",
    "Parado porque o {app} está na frente": "Stopped because {app} is in front",
    "Tela bloqueada, apagada ou no protetor — esperando você": "Screen locked, off or on screensaver — waiting for you",
    "Sem permissão de Acessibilidade": "No Accessibility permission", "Mexendo o mouse por você": "Moving the mouse for you",
    "Ativo — começa após {n}s parado": "Active — starts after {n}s idle",
    # estatísticas e dias
    "Hoje: {d} de presença · {n} movimentos": "Today: {d} present · {n} moves",
    "{rotulo}: {d} · {n} movimentos": "{rotulo}: {d} · {n} moves", "7 dias: {d}": "7 days: {d}",
    "Hoje": "Today", "Ontem": "Yesterday", "hoje": "today", "seg": "Mon", "ter": "Tue", "qua": "Wed", "qui": "Thu",
    "sex": "Fri", "sáb": "Sat", "dom": "Sun",
    # apps excluídos
    "Adicionar “{app}” (app da frente)": "Add “{app}” (front app)", "Clique para tirar da lista": "Click to remove it",
    "Abra um app e volte aqui para adicioná-lo": "Open an app, then come back here to add it",
    # painel
    "de presença": "present", "movimentos": "moves", "Começar após": "Start after",
    "Mexe depois desse tempo sem você usar o Mac.": "Moves after this long without you using the Mac.",
    "Retomar": "Resume", "Movimento": "Movement", "Não deixar o Mac dormir": "Keep the Mac awake",
    "Descansar com bateria < {n}%": "Rest when battery < {n}%",
    "Últimos 7 dias: {d} · {n} movimentos": "Last 7 days: {d} · {n} moves", "Funcionando": "Running",
    "Desligado": "Off", "Desliga às {h}": "Turns off at {h}", "Sem limite de tempo": "No time limit",
    "Amanhã": "Tomorrow", "Nunca": "Never", "⚠️  Dar permissão de Acessibilidade…": "⚠️  Grant Accessibility permission…",
    # atualizações
    "Procurar atualizações…": "Check for updates…", "Procurar atualizações": "Check for updates",
    "Atualizar para a versão {v}…": "Update to version {v}…",
    "O {nome} está atualizado": "{nome} is up to date", "Você está na versão mais nova ({v}).": "You're on the latest version ({v}).",
    "Nova versão do {nome}: {v}": "New {nome} version: {v}",
    "Você tem a {atual}. Atualizar agora? O {nome} fecha e abre de novo sozinho.":
        "You have {atual}. Update now? {nome} will close and reopen by itself.",
    "Atualizar agora": "Update now", "Depois": "Later", "Ver novidades": "See what's new", "OK": "OK",
    "Não consegui procurar atualizações": "Couldn't check for updates",
    "Confira a internet e tente de novo.": "Check your internet connection and try again.",
    "Confira a internet e tente de novo. Se continuar, reinstale com o comando do site.":
        "Check your internet connection and try again. If it keeps failing, reinstall with the command from the website.",
    "Não consegui baixar a atualização": "Couldn't install the update",
    "O {nome} precisa da senha de administrador para instalar a atualização.":
        "{nome} needs an administrator password to install the update.",
    "O {nome} vai reabrir no novo idioma.": "{nome} will reopen in the new language.",
}


def tr(texto, **campos):
    """Texto na língua escolhida (o português é a chave; sem tradução, fica em português)."""
    saida = EN.get(texto, texto) if IDIOMA == "en" else texto
    return saida.format(**campos) if campos else saida


def idioma_do_sistema():
    from Foundation import NSLocale
    preferidos = NSLocale.preferredLanguages()
    return "pt" if preferidos and str(preferidos[0]).lower().startswith("pt") else "en"


def escolher_idioma(cfg):
    global IDIOMA
    escolha = cfg.get("idioma", "auto")
    IDIOMA = escolha if escolha in ("pt", "en") else idioma_do_sistema()
    return IDIOMA


PAUSAS = [(15, "15 minutos"), (30, "30 minutos"), (60, "1 hora"), (120, "2 horas")]
PAUSAS_PAINEL = [(15, "15m"), (30, "30m"), (60, "1h"), (120, "2h"), (0, "Amanhã")]  # 0 = até amanhã às 8h
DESLIGAR_PAINEL = [(1, "1h"), (2, "2h"), (4, "4h"), (8, "8h"), (0, "Nunca")]
MARGEM = 60             # distância mínima das bordas da tela
HID = Quartz.kCGEventSourceStateHIDSystemState


def log(msg):
    try:
        if ARQUIVO_LOG.exists() and ARQUIVO_LOG.stat().st_size > 1_000_000:  # log nunca passa de ~1 MB
            ARQUIVO_LOG.replace(ARQUIVO_LOG.with_suffix(".log.1"))
        with open(ARQUIVO_LOG, "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def posicao_mouse():
    p = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
    return p.x, p.y


def tela_do_cursor(x, y):
    """Retângulo (coordenadas globais, origem no topo-esquerdo) da tela onde o cursor está."""
    err, ids, n = Quartz.CGGetDisplaysWithPoint((x, y), 1, None, None)
    tela = ids[0] if n else Quartz.CGMainDisplayID()
    b = Quartz.CGDisplayBounds(tela)
    return b.origin.x, b.origin.y, b.size.width, b.size.height


def mover_para(x, y):
    ev = Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventMouseMoved, (x, y), Quartz.kCGMouseButtonLeft)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)


def segundos_sem_teclado_ou_clique():
    """Quanto tempo sem tecla, clique ou rolagem (o robô nunca gera esses eventos)."""
    tipos = (Quartz.kCGEventKeyDown, Quartz.kCGEventFlagsChanged, Quartz.kCGEventLeftMouseDown,
             Quartz.kCGEventRightMouseDown, Quartz.kCGEventOtherMouseDown, Quartz.kCGEventScrollWheel)
    return min(Quartz.CGEventSourceSecondsSinceLastEventType(HID, t) for t in tipos)


def intensidade_atual(cfg):
    nome = cfg.get("intensidade") or ("minima" if cfg.get("discreto") else "normal")
    return nome if nome in INTENSIDADES else "normal"


def dentro_do_horario(cfg, agora=None):
    _, dias, ini, fim = HORARIOS.get(cfg.get("horario"), HORARIOS["sempre"])
    if dias is None:
        return True
    t = time.localtime(agora if agora is not None else time.time())
    return t.tm_wday in dias and ini <= t.tm_hour < fim


def proximo_inicio(cfg, agora=None):
    """Texto de quando o horário de funcionamento volta, ex.: 'seg 08:00'."""
    _, dias, ini, _fim = HORARIOS.get(cfg.get("horario"), HORARIOS["sempre"])
    base = agora if agora is not None else time.time()
    nomes = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
    for d in range(0, 8):
        t = time.localtime(base + d * 86400)
        inicio = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, ini, 0, 0, 0, 0, -1))
        if t.tm_wday in (dias or ()) and inicio > base:
            return (tr("hoje") if d == 0 else tr(nomes[t.tm_wday])) + f" {ini:02d}:00"
    return "?"


LIMITES = {"inatividade": (1, 3600), "tamanho_halo": (16, 400)}  # valores fora disso voltam ao padrão


def validar_config(cfg):
    """Qualquer valor estranho (arquivo editado à mão, versão antiga) volta ao padrão."""
    limpo = dict(PADRAO)
    for chave, padrao in PADRAO.items():
        valor = cfg.get(chave, padrao)
        if isinstance(padrao, bool):
            limpo[chave] = valor if isinstance(valor, bool) else padrao
        elif isinstance(padrao, int):
            ok = (isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)
                  and (valor > 0 or padrao == 0))
            baixo, alto = LIMITES.get(chave, (0, 10 ** 10))
            limpo[chave] = int(valor) if ok and baixo <= valor <= alto else padrao
        elif isinstance(padrao, list):
            limpo[chave] = [str(v) for v in valor if isinstance(v, str)] if isinstance(valor, list) else list(padrao)
        elif isinstance(padrao, str):
            limpo[chave] = valor if isinstance(valor, str) else padrao
        else:
            limpo[chave] = valor
    return limpo


def botao_pressionado():
    """Algum botão do mouse está apertado (você arrastando algo)? Aí o robô nunca mexe."""
    return any(Quartz.CGEventSourceButtonState(HID, b) for b in range(3))


def carregar_config():
    try:
        dados = json.loads(ARQUIVO_CONFIG.read_text())
        return validar_config(dados if isinstance(dados, dict) else {})
    except (OSError, ValueError):
        return dict(PADRAO)


def formatar_duracao(seg):
    seg = int(seg)
    if seg < 60:
        return f"{seg}s"
    h, mnt = divmod(seg // 60, 60)
    return f"{h}h{mnt:02d}" if h else f"{mnt} min"


class Estatisticas:
    """Quanto o Greenbeard trabalhou por dia (guarda só os últimos 30 dias)."""

    def __init__(self):
        try:
            dados = json.loads(ARQUIVO_ESTATISTICAS.read_text())
            self.dias = {}
            for dia, d in (dados.items() if isinstance(dados, dict) else ()):
                if isinstance(dia, str) and isinstance(d, dict):
                    m, sg = d.get("movimentos", 0), d.get("segundos", 0)
                    if all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0
                           for x in (m, sg)):
                        self.dias[dia] = {"movimentos": int(m), "segundos": float(sg)}
        except (OSError, ValueError):
            self.dias = {}
        self.sujo = False

    def hoje(self):
        dia = time.strftime("%Y-%m-%d")
        d = self.dias.setdefault(dia, {"movimentos": 0, "segundos": 0})
        if not isinstance(d, dict):
            d = self.dias[dia] = {"movimentos": 0, "segundos": 0}
        return d

    def somar(self, movimentos=0, segundos=0):
        d = self.hoje()
        d["movimentos"] = int(d.get("movimentos", 0)) + movimentos
        d["segundos"] = float(d.get("segundos", 0)) + segundos
        self.sujo = True

    def salvar(self):
        if not self.sujo:
            return
        for velho in sorted(self.dias)[:-30]:
            del self.dias[velho]
        try:
            tmp = ARQUIVO_ESTATISTICAS.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.dias, indent=1))
            os.replace(tmp, ARQUIVO_ESTATISTICAS)
            self.sujo = False
        except OSError as e:
            log(f"não salvou estatísticas: {e!r}")

    def ultimos_dias(self, n=7):
        """[(rótulo, segundos, movimentos)] dos últimos n dias, de hoje para trás."""
        nomes = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
        saida = []
        for d in range(n):
            t = time.localtime(time.time() - d * 86400)
            dados = self.dias.get(time.strftime("%Y-%m-%d", t), {})
            rotulo = tr("Hoje") if d == 0 else tr("Ontem") if d == 1 else f"{tr(nomes[t.tm_wday])} {t.tm_mday:02d}/{t.tm_mon:02d}"
            saida.append((rotulo, float(dados.get("segundos", 0)), int(dados.get("movimentos", 0))))
        return saida

    def texto(self):
        d = self.hoje()
        return tr("Hoje: {d} de presença · {n} movimentos", d=formatar_duracao(d.get("segundos", 0)),
                  n=int(d.get("movimentos", 0)))


def protegido(func):
    """Erros dentro de menus/timers vão para o log em vez de travar o ícone em silêncio."""
    def envolvido(self, *args):
        try:
            return func(self, *args)
        except Exception:
            agora = time.time()
            if agora - getattr(protegido, "ultimo", 0) > 60:  # no máximo um registro por minuto
                protegido.ultimo = agora
                log(f"erro em {func.__name__}:\n" + traceback.format_exc())
    envolvido.__name__ = func.__name__
    return envolvido


def salvar_config(cfg):
    try:
        ARQUIVO_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        tmp = ARQUIVO_CONFIG.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg, indent=2))
        os.replace(tmp, ARQUIVO_CONFIG)
    except OSError as e:
        log(f"não salvou config: {e!r}")


# ---- glifo próprio da barra de menus (cópia de icone/glifo_barra.py) ----
def _desenhar_glifo(movendo):
    preto = NSColor.blackColor()
    preto.setFill()
    preto.setStroke()
    # barba ondulada com três pontas, pendurada embaixo da setinha
    barba = NSBezierPath.bezierPath()
    barba.moveToPoint_(NSMakePoint(3.0, 6.9))
    barba.curveToPoint_controlPoint1_controlPoint2_(NSMakePoint(4.6, 1.3), NSMakePoint(2.8, 4.6), NSMakePoint(3.4, 2.4))
    barba.curveToPoint_controlPoint1_controlPoint2_(NSMakePoint(6.0, 2.9), NSMakePoint(5.4, 1.6), NSMakePoint(5.8, 2.2))
    barba.curveToPoint_controlPoint1_controlPoint2_(NSMakePoint(7.3, 0.2), NSMakePoint(6.4, 1.6), NSMakePoint(6.9, 0.6))
    barba.curveToPoint_controlPoint1_controlPoint2_(NSMakePoint(8.6, 2.9), NSMakePoint(7.7, 0.6), NSMakePoint(8.2, 1.6))
    barba.curveToPoint_controlPoint1_controlPoint2_(NSMakePoint(10.0, 1.3), NSMakePoint(8.8, 2.2), NSMakePoint(9.2, 1.6))
    barba.curveToPoint_controlPoint1_controlPoint2_(NSMakePoint(11.6, 6.9), NSMakePoint(11.2, 2.4), NSMakePoint(11.8, 4.6))
    # borda de cima em forma de bigode (duas curvinhas)
    barba.curveToPoint_controlPoint1_controlPoint2_(NSMakePoint(7.3, 6.3), NSMakePoint(10.4, 7.9), NSMakePoint(8.4, 7.6))
    barba.curveToPoint_controlPoint1_controlPoint2_(NSMakePoint(3.0, 6.9), NSMakePoint(6.2, 7.6), NSMakePoint(4.2, 7.9))
    barba.closePath()
    barba.fill()
    # setinha do cursor (forma clássica do macOS), ponta no alto à esquerda
    pontos = [(0, 0), (0, 12), (3, 9.2), (5, 13.6), (7, 12.7), (5.1, 8.4), (9, 8.4)]
    seta = NSBezierPath.bezierPath()
    for i, (px, py) in enumerate(pontos):
        ponto = NSMakePoint(3.6 + px * 0.85, 17.6 - py * 0.85)
        (seta.moveToPoint_ if i == 0 else seta.lineToPoint_)(ponto)
    seta.closePath()
    # um contorno "vazio" em volta da setinha separa ela da barba (fica legível em 18 px)
    ctx = NSGraphicsContext.currentContext()
    ctx.saveGraphicsState()
    ctx.setCompositingOperation_(NSCompositingOperationClear)
    seta.setLineWidth_(1.6)
    seta.setLineJoinStyle_(1)
    seta.stroke()
    ctx.restoreGraphicsState()
    seta.fill()
    # bandeirinha pirata com rabo de andorinha
    NSBezierPath.bezierPathWithRect_(NSMakeRect(14.2, 3.0, 1.1, 14.6)).fill()
    bandeira = NSBezierPath.bezierPath()
    bandeira.moveToPoint_(NSMakePoint(15.3, 17.6))
    bandeira.curveToPoint_controlPoint1_controlPoint2_(NSMakePoint(18.0, 17.2), NSMakePoint(16.3, 18.0), NSMakePoint(17.2, 17.3))
    bandeira.lineToPoint_(NSMakePoint(16.7, 15.6))
    bandeira.lineToPoint_(NSMakePoint(18.0, 13.8))
    bandeira.curveToPoint_controlPoint1_controlPoint2_(NSMakePoint(15.3, 14.0), NSMakePoint(17.2, 13.6), NSMakePoint(16.3, 14.2))
    bandeira.closePath()
    bandeira.fill()
    if movendo:  # linhas de movimento atrás da setinha
        for y, x0 in ((15.2, 1.4), (12.6, 0.2), (10.0, 1.4)):
            linha = NSBezierPath.bezierPath()
            linha.moveToPoint_(NSMakePoint(x0, y))
            linha.lineToPoint_(NSMakePoint(3.0, y))
            linha.setLineWidth_(1.3)
            linha.setLineCapStyle_(1)
            linha.stroke()
    return True


PASTA_BARRA = Path(__file__).resolve().parent / "barra"  # ícones da barra, da arte oficial (instalar.sh copia)
_cache_glifo = {}


def glifo_greenbeard(movendo=False):
    """NSImage 18×18 pt, template: a arte oficial (barra/parado.png, barra/mexendo.png, com @2x para Retina).
    Se os PNGs não estiverem lá, desenha a versão em vetor como reserva."""
    if movendo in _cache_glifo:
        return _cache_glifo[movendo]
    nome = "mexendo" if movendo else "parado"
    img = None
    if (PASTA_BARRA / f"{nome}.png").exists():
        img = NSImage.alloc().initWithSize_(NSMakeSize(18, 18))
        for arquivo in (f"{nome}.png", f"{nome}@2x.png"):
            rep = NSImage.alloc().initWithContentsOfFile_(str(PASTA_BARRA / arquivo))
            if rep is not None:
                for r in rep.representations():
                    r.setSize_(NSMakeSize(18, 18))
                    img.addRepresentation_(r)
        if not img.representations():
            img = None
    if img is None:
        img = NSImage.imageWithSize_flipped_drawingHandler_(
            NSMakeSize(18, 18), False, lambda _rect: _desenhar_glifo(movendo))
    img.setTemplate_(True)
    _cache_glifo[movendo] = img
    img.setAccessibilityDescription_("Greenbeard")
    return img


def icone(nome, descricao):
    """Ícone SF Symbol 'template': fica preto/branco igual aos outros da barra (modo claro/escuro)."""
    img = NSImage.imageWithSystemSymbolName_accessibilityDescription_(nome, descricao)
    if img is not None:
        img.setTemplate_(True)
    return img


def tela_bloqueada():
    """Tela bloqueada ou em outra sessão de usuário: não adianta (nem convém) mexer o mouse."""
    d = Quartz.CGSessionCopyCurrentDictionary()
    if d is None:
        return True
    return bool(d.get("CGSSessionScreenIsLocked")) or not d.get("kCGSSessionOnConsoleKey", True)


def tela_dormindo():
    """Tela principal apagada (o Mac deixou dormir): mexer o mouse acordaria a tela, então não mexe."""
    return bool(Quartz.CGDisplayIsAsleep(Quartz.CGMainDisplayID()))


def ler_bateria():
    """(na_bateria, porcentagem) a partir do pmset; (False, 100) se não der para ler (ex.: Mac de mesa)."""
    try:
        saida = subprocess.run(["/usr/bin/pmset", "-g", "batt"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return False, 100
    na_bateria = "Battery Power" in saida
    import re
    achou = re.search(r"(\d+)%", saida)
    return na_bateria, int(achou.group(1)) if achou else 100


LIMITE_BATERIA = 20


def liberar_memoria():
    """Recolhe o lixo do Python e devolve ao macOS a memória que ficou livre (roda a cada poucos minutos)."""
    import ctypes, gc
    gc.collect()
    try:
        ctypes.CDLL("/usr/lib/libSystem.B.dylib").malloc_zone_pressure_relief(None, 0)
    except Exception:
        pass


def versao_numeros(v):
    """'v4.2.1' → (4, 2, 1), para comparar versões."""
    import re
    return tuple(int(n) for n in re.findall(r"\d+", str(v))[:3]) or (0,)


def ler_release(dados):
    """Da resposta do GitHub, só aceita uma versão com pacote E assinatura publicados no repositório oficial."""
    import re
    try:
        versao = str(dados["tag_name"]).lstrip("v")
        if not re.fullmatch(r"\d+(\.\d+){0,2}", versao):
            return None
        base = f"https://github.com/{REPOSITORIO}/"
        nomes = {a.get("name"): str(a.get("browser_download_url", "")) for a in dados.get("assets", [])}
        pacote = nomes.get(f"greenbeard-{versao}.tar.gz", "")
        if not (pacote.startswith(base) and nomes.get(f"greenbeard-{versao}.tar.gz.sig", "").startswith(base)):
            return None
        notas = str(dados.get("html_url", ""))
        return {"versao": versao, "notas": notas if notas.startswith(base) else ""}
    except (KeyError, TypeError, AttributeError):
        return None


def buscar_ultima_versao():
    """Última versão assinada publicada no GitHub: {'versao', 'notas'} ou None (sem internet etc.)."""
    try:
        saida = subprocess.run(CURL + ["-m", "15", "-H", "Accept: application/vnd.github+json",
                                       f"https://api.github.com/repos/{REPOSITORIO}/releases/latest"],
                               capture_output=True, timeout=20).stdout
        return ler_release(json.loads(saida))
    except Exception as e:
        log(f"não consegui procurar atualização: {e!r}")
        return None


def rodar_atualizador():
    """Instala a versão nova. Com o ajudante do sistema (instalado pelo instalar.sh), só deixa um pedido e espera:
    nada de senha. Sem ele (instalação antiga), pede a senha de administrador. True se a versão no disco mudou."""
    if PEDIDOS.is_dir() and os.access(PEDIDOS, os.W_OK) and PLIST_AJUDANTE.exists():
        try:
            (PEDIDOS / f"pedido-{os.getuid()}").write_text("atualizar\n")
        except OSError as e:
            log(f"não consegui pedir a atualização ao ajudante: {e!r}")
        else:
            log("pedido de atualização entregue ao ajudante")
            limite = time.time() + 300
            while time.time() < limite:
                time.sleep(2)
                if versao_instalada() not in ("", VERSAO):
                    time.sleep(3)  # deixa o instalador terminar de copiar o resto
                    return True
            try:
                log("ajudante: " + LOG_AJUDANTE.read_text()[-300:].strip())
            except OSError:
                pass
            return False
    if not ATUALIZADOR.exists():
        return False
    script = ('do shell script "/bin/bash " & quoted form of "' + str(ATUALIZADOR) + '" '
              'with administrator privileges with prompt "' + tr("O {nome} precisa da senha de administrador "
                                                                "para instalar a atualização.", nome=NOME) + '"')
    r = subprocess.run(["/usr/bin/osascript", "-e", script], capture_output=True, text=True)
    log(f"atualizador (código {r.returncode}): " + ((r.stdout or "") + (r.stderr or "")).strip()[-300:])
    # só conta como instalado se a versão no disco mudou mesmo
    return r.returncode == 0 and versao_instalada() not in ("", VERSAO)


def versao_instalada():
    try:
        for linha in (PASTA_SISTEMA / "greenbeard.py").read_text().splitlines():
            if linha.startswith("VERSAO"):
                return linha.split('"')[1]
    except (OSError, IndexError):
        pass
    return ""


def reabrir_depois_de_fechar():
    """Abre o Greenbeard de novo um segundo depois de este processo sair (pelo LaunchAgent, se houver)."""
    uid = os.getuid()
    subprocess.Popen(["/bin/sh", "-c", f"sleep 1.5; launchctl kickstart gui/{uid}/{ROTULO} 2>/dev/null "
                      "|| /usr/bin/open /Applications/Greenbeard.app"], start_new_session=True)


def tem_permissao():
    return bool(Quartz.CGPreflightPostEventAccess())


class Robo:
    def __init__(self, cfg):
        self.cfg = cfg
        self.ligado = cfg["ligado"]
        self.pausado_ate = float(cfg.get("pausado_ate", 0))  # pausa continua valendo se o Mac reiniciar
        self.bloqueada = False
        self.bateria = (False, 100)
        self.ultima_leitura_bateria = 0.0
        self.permissao = tem_permissao()
        self.ultima_checagem = 0.0
        self.movendo = False
        self.movimentos_feitos = 0
        self.protetor_de_tela = False  # protetor de tela ligado: mexer o mouse o desligaria
        self.app_excluido = None  # nome do app da frente que está na lista "não mexer"
        self.ancora = None  # onde o cursor estava quando você saiu: o robô passeia em volta dali
        self.ultimo_manual = time.time()
        self.pos_esperada = posicao_mouse()
        self.iniciar_thread()

    def iniciar_thread(self):
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def usuario_ativo(self):
        """Você mexeu o mouse (cursor fora de onde o robô deixou) ou usou teclado/clique?"""
        x, y = posicao_mouse()
        ex, ey = self.pos_esperada
        if abs(x - ex) > 2 or abs(y - ey) > 2:
            self.pos_esperada = (x, y)
            self.ultimo_manual = time.time()
            self.ancora = None
        if botao_pressionado():
            self.ultimo_manual = time.time()
        sem_teclado = segundos_sem_teclado_ou_clique()
        self.ultimo_manual = max(self.ultimo_manual, time.time() - sem_teclado)
        return time.time() - self.ultimo_manual < self.cfg["inatividade"]

    def bateria_baixa(self):
        na_bateria, pct = self.bateria
        return self.cfg["poupar_bateria"] and na_bateria and pct <= LIMITE_BATERIA

    def pausado(self):
        return time.time() < self.pausado_ate

    def pode_mexer(self):
        return (self.ligado and not self.pausado() and not self.bloqueada and dentro_do_horario(self.cfg)
                and not self.bateria_baixa() and self.permissao and not self.app_excluido)

    def loop(self):
        while True:
            with objc.autorelease_pool():  # libera a memória dos objetos do macOS a cada volta (rodando o dia todo)
                self.volta()
            # desligado/pausado/sem permissão: acorda só a cada 2s (quase zero CPU); ligado: 1x por segundo
            time.sleep(1.0 if self.pode_mexer() else 2.0)

    def volta(self):
        if True:
            try:
                if time.time() - self.ultima_checagem > 1:  # checagens do sistema: 1x por segundo basta
                    self.ultima_checagem = time.time()
                    self.bloqueada = tela_bloqueada() or tela_dormindo() or self.protetor_de_tela
                    self.permissao = tem_permissao()
                if time.time() - self.ultima_leitura_bateria > 60:  # bateria: uma leitura por minuto
                    self.ultima_leitura_bateria = time.time()
                    self.bateria = ler_bateria()
                if self.pode_mexer() and not self.usuario_ativo():  # desligado: nem olha o mouse
                    self.passo()
            except Exception as e:  # nunca deixa o robô morrer
                log(f"erro no loop: {e!r}")
                self.movendo = False

    def passo(self):
        """Um movimento curto e curvo, com velocidade variando como mão de gente."""
        x, y = posicao_mouse()
        tx, ty, tw, th = tela_do_cursor(x, y)
        _, alcance, faixa_duracao, faixa_pausa = INTENSIDADES[intensidade_atual(self.cfg)]
        if self.ancora is None or time.time() - self.ultimo_manual < self.cfg["inatividade"] + 1:
            self.ancora = (x, y)
        dx, dy = random.randint(-alcance, alcance), random.randint(-alcance, alcance)
        # variedade, como uma pessoa: às vezes só um tremidinho, às vezes um movimento maior
        sorteio = random.random()
        if sorteio < 0.15:
            dx, dy = random.randint(-4, 4), random.randint(-4, 4)
        elif sorteio > 0.92:
            dx, dy = int(dx * 1.8), int(dy * 1.8)
        # puxa de volta para perto de onde você deixou o cursor (ele não "viaja" pela tela em horas parado)
        ax, ay = self.ancora
        longe = math.hypot(x - ax, y - ay)
        if longe > alcance * 2:
            dx = int((ax - x) * 0.4 + dx * 0.3)
            dy = int((ay - y) * 0.4 + dy * 0.3)
        if not tx + MARGEM < x + dx < tx + tw - MARGEM:
            dx = -dx
        if not ty + MARGEM < y + dy < ty + th - MARGEM:
            dy = -dy
        # garantia final: o destino fica sempre dentro da tela, longe das bordas e dos cantos
        # (se você deixou o cursor colado na borda, ele volta um pouco para dentro)
        margem_x = min(MARGEM, tw / 4)
        margem_y = min(MARGEM, th / 4)
        dx = max(tx + margem_x, min(tx + tw - margem_x, x + dx)) - x
        dy = max(ty + margem_y, min(ty + th - margem_y, y + dy)) - y
        # ponto de controle desviado para o caminho sair em curva (Bézier quadrática)
        cx = x + dx / 2 + random.uniform(-0.3, 0.3) * dy
        cy = y + dy / 2 + random.uniform(-0.3, 0.3) * dx
        duracao = random.uniform(*faixa_duracao)
        passos = max(8, int(duracao / 0.03))  # ~33 quadros/s: suave e leve
        self.movendo = True
        for i in range(1, passos + 1):
            if self.usuario_ativo() or not self.pode_mexer():
                break
            u = i / passos
            t = u * u * (3 - 2 * u)  # acelera e desacelera suave
            nx = (1 - t) ** 2 * x + 2 * (1 - t) * t * cx + t * t * (x + dx)
            ny = (1 - t) ** 2 * y + 2 * (1 - t) * t * cy + t * t * (y + dy)
            mover_para(nx, ny)
            self.pos_esperada = (nx, ny)
            time.sleep(duracao / passos)
        self.movendo = False
        self.movimentos_feitos += 1
        pausa = random.uniform(*faixa_pausa)
        if random.random() < 0.1:
            pausa *= 3  # de vez em quando "pensa" um pouco mais antes de mexer de novo
        fim = time.time() + pausa
        while time.time() < fim and self.pode_mexer() and not self.usuario_ativo():
            time.sleep(0.1)


TAMANHO_HALO = 56
TAMANHOS_HALO = [(40, "Pequeno"), (56, "Médio"), (80, "Grande")]
CORES_HALO = {
    "verde": ("Verde", "systemGreenColor"),
    "azul": ("Azul", "systemBlueColor"),
    "roxo": ("Roxo", "systemPurpleColor"),
    "rosa": ("Rosa", "systemPinkColor"),
    "laranja": ("Laranja", "systemOrangeColor"),
    "amarelo": ("Amarelo", "systemYellowColor"),
}


def cor_do_halo(cfg):
    _, metodo = CORES_HALO.get(cfg.get("cor_halo"), CORES_HALO["verde"])
    return getattr(NSColor, metodo)()


class VistaHalo(NSView):
    def drawRect_(self, _):
        b = self.bounds()
        cor = getattr(self, "cor", None) or NSColor.systemGreenColor()
        circulo = NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(4, 4, b.size.width - 8, b.size.height - 8))
        cor.colorWithAlphaComponent_(0.30).setFill()
        circulo.fill()
        # contorno fino escuro por fora: o círculo aparece até sobre fundo da mesma cor
        contorno = NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(2.5, 2.5, b.size.width - 5, b.size.height - 5))
        NSColor.blackColor().colorWithAlphaComponent_(0.35).setStroke()
        contorno.setLineWidth_(1)
        contorno.stroke()
        cor.colorWithAlphaComponent_(0.9).setStroke()
        circulo.setLineWidth_(3)
        circulo.stroke()


def criar_halo():
    """Janela transparente que deixa um círculo verde em volta do cursor (cliques passam direto)."""
    w = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        NSMakeRect(0, 0, TAMANHO_HALO, TAMANHO_HALO), NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False)
    w.setOpaque_(False)
    w.setBackgroundColor_(NSColor.clearColor())
    w.setHasShadow_(False)
    w.setIgnoresMouseEvents_(True)
    w.setLevel_(NSScreenSaverWindowLevel)
    w.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorStationary
                             | NSWindowCollectionBehaviorFullScreenAuxiliary | NSWindowCollectionBehaviorIgnoresCycle)
    w.setContentView_(VistaHalo.alloc().initWithFrame_(NSMakeRect(0, 0, TAMANHO_HALO, TAMANHO_HALO)))
    return w


# ───────────────── peças visuais do painel (cartões arredondados, como os widgets do AlDente) ─────────────────
LARGURA_PAINEL = 320


def _texto(texto="", tamanho=13, peso=0.0, cor=None):
    t = NSTextField.labelWithString_(tr(texto))
    t.setFont_(NSFont.systemFontOfSize_weight_(tamanho, peso))
    if cor is not None:
        t.setTextColor_(cor)
    return t


def _simbolo(nome, tamanho=13, cor=None):
    v = NSImageView.alloc().init()
    img = NSImage.imageWithSystemSymbolName_accessibilityDescription_(nome, None)
    if img is not None:
        v.setImage_(img)
    v.setSymbolConfiguration_(_config_simbolo(tamanho))
    if cor is not None:
        v.setContentTintColor_(cor)
    return v


def _config_simbolo(tamanho):
    from AppKit import NSImageSymbolConfiguration
    return NSImageSymbolConfiguration.configurationWithPointSize_weight_(tamanho, 0.0)


def _pilha(views, vertical=True, espaco=8, alinhar=None):
    p = NSStackView.stackViewWithViews_(views)
    p.setOrientation_(1 if vertical else 0)
    p.setSpacing_(espaco)
    if alinhar is not None:
        p.setAlignment_(alinhar)
    elif vertical:
        p.setAlignment_(1)  # leading
    else:
        p.setAlignment_(10)  # centerY
    return p


def _espaco():
    v = NSView.alloc().init()
    v.setContentHuggingPriority_forOrientation_(1, 0)
    return v


def _cartao(titulo, simbolo, corpo):
    """Cartão arredondado com título pequeno em cima (como os widgets do AlDente)."""
    titulo = tr(titulo) if titulo else titulo
    caixa = NSBox.alloc().init()
    caixa.setBoxType_(4)  # custom
    caixa.setBorderWidth_(0)
    caixa.setCornerRadius_(10)
    caixa.setFillColor_(NSColor.labelColor().colorWithAlphaComponent_(0.06))
    caixa.setTitlePosition_(0)
    conteudo = [corpo] if titulo is None else [
        _pilha([_simbolo(simbolo, 11, NSColor.secondaryLabelColor()),
                _texto(titulo.upper(), 10, 0.4, NSColor.secondaryLabelColor())], vertical=False, espaco=5),
        corpo]
    dentro = _pilha(conteudo, espaco=8)
    dentro.setEdgeInsets_((10, 12, 12, 12))
    dentro.setTranslatesAutoresizingMaskIntoConstraints_(False)
    caixa.setContentViewMargins_((0, 0))
    base = caixa.contentView()
    base.addSubview_(dentro)
    for a, b in ((dentro.topAnchor(), base.topAnchor()), (dentro.bottomAnchor(), base.bottomAnchor()),
                 (dentro.leadingAnchor(), base.leadingAnchor()), (dentro.trailingAnchor(), base.trailingAnchor())):
        a.constraintEqualToAnchor_(b).setActive_(True)
    caixa.setTranslatesAutoresizingMaskIntoConstraints_(False)
    caixa.widthAnchor().constraintEqualToConstant_(LARGURA_PAINEL - 24).setActive_(True)
    return caixa


def _largura(view, px):
    view.setTranslatesAutoresizingMaskIntoConstraints_(False)
    view.widthAnchor().constraintEqualToConstant_(px).setActive_(True)
    return view


def pintar(img, cor):
    """Cópia colorida (não-template) do ícone. No macOS 26 a barra some com ícones template tingidos
    (contentTintColor), então a cor vai pintada direto na imagem."""
    tamanho = img.size()

    def desenhar(rect):
        img.drawInRect_(rect)
        cor.set()
        NSRectFillUsingOperation(rect, NSCompositingOperationSourceAtop)
        return True
    pintada = NSImage.imageWithSize_flipped_drawingHandler_(tamanho, False, desenhar)
    pintada.setTemplate_(False)
    pintada.setAccessibilityDescription_(img.accessibilityDescription())
    return pintada


def esmaecer(img, opacidade=0.6):
    """Versão mais clarinha do ícone, ainda 'template' (se adapta à barra clara/escura) e bem visível."""
    def desenhar(rect):
        img.drawInRect_fromRect_operation_fraction_(rect, NSMakeRect(0, 0, 0, 0), 2, opacidade)  # 2 = sourceOver
        return True
    nova = NSImage.imageWithSize_flipped_drawingHandler_(img.size(), False, desenhar)
    nova.setTemplate_(True)
    nova.setAccessibilityDescription_(img.accessibilityDescription())
    return nova


class App(NSObject):
    def applicationDidFinishLaunching_(self, _):
        log(f"{NOME} {VERSAO} iniciado")
        centro = NSWorkspace.sharedWorkspace().notificationCenter()
        for nome in ("NSWorkspaceDidWakeNotification", "NSWorkspaceScreensDidWakeNotification",
                     "NSWorkspaceSessionDidBecomeActiveNotification"):
            centro.addObserver_selector_name_object_(self, "acordou:", nome, None)
        distribuido = NSDistributedNotificationCenter.defaultCenter()
        distribuido.addObserver_selector_name_object_(self, "protetorLigou:", "com.apple.screensaver.didstart", None)
        distribuido.addObserver_selector_name_object_(self, "protetorDesligou:", "com.apple.screensaver.didstop", None)
        self.cfg = carregar_config()
        escolher_idioma(self.cfg)
        self.estatisticas = Estatisticas()
        self.movimentos_contados = 0
        self.ultima_atualizacao = time.time()
        self.robo = Robo(self.cfg)
        self.item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        menu = NSMenu.alloc().init()
        menu.setAutoenablesItems_(False)
        self.status = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("", None, "")
        self.status.setEnabled_(False)
        menu.addItem_(self.status)
        self.linha_estatisticas = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("", None, "")
        self.sub_semana = NSMenu.alloc().init()
        self.sub_semana.setDelegate_(self)
        self.linha_estatisticas.setSubmenu_(self.sub_semana)
        menu.addItem_(self.linha_estatisticas)
        menu.addItem_(NSMenuItem.separatorItem())
        self.toggle = self.novo_item(menu, "Desativar", "alternar:", "power", "d")
        sub_pausa = NSMenu.alloc().init()
        for minutos, nome in PAUSAS:
            self.novo_item(sub_pausa, nome, "pausar:").setTag_(minutos)
        self.pausa = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Pausar por"), None, "")
        self.pausa.setImage_(icone("pause.circle", "Pausar"))
        self.pausa.setSubmenu_(sub_pausa)
        menu.addItem_(self.pausa)
        sub_pausa.addItem_(NSMenuItem.separatorItem())
        self.novo_item(sub_pausa, "Até amanhã às 8h", "pausarAteAmanha:")
        sub_tempo = NSMenu.alloc().init()
        for horas, nome in ((1, "1 hora"), (2, "2 horas"), (4, "4 horas"), (8, "8 horas")):
            self.novo_item(sub_tempo, nome, "ligarPor:").setTag_(horas)
        sub_tempo.addItem_(NSMenuItem.separatorItem())
        self.novo_item(sub_tempo, "Sem limite", "ligarPor:").setTag_(0)
        self.ligar_por = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Desligar sozinho daqui a"), None, "")
        self.ligar_por.setImage_(icone("hourglass", "Desligar sozinho"))
        self.ligar_por.setSubmenu_(sub_tempo)
        menu.addItem_(self.ligar_por)
        self.retomar = self.novo_item(menu, "Retomar agora", "retomar:", "play.circle", "r")
        self.permissao = self.novo_item(menu, "Dar permissão de Acessibilidade…", "abrirPermissao:", "exclamationmark.triangle")
        menu.addItem_(NSMenuItem.separatorItem())
        ajustes = NSMenu.alloc().init()
        sub = NSMenu.alloc().init()
        self.itens_tempo = []
        for seg in TEMPOS:
            it = self.novo_item(sub, f"{seg} s" if seg < 60 else f"{seg // 60} min", "escolherTempo:")
            it.setTag_(seg)
            self.itens_tempo.append(it)
        raiz = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Começar após ficar parado"), None, "")
        raiz.setImage_(icone("timer", "Tempo"))
        raiz.setSubmenu_(sub)
        ajustes.addItem_(raiz)
        sub_hor = NSMenu.alloc().init()
        self.itens_horario = []
        for chave, (nome, *_resto) in HORARIOS.items():
            it = self.novo_item(sub_hor, nome, "escolherHorario:")
            it.setRepresentedObject_(chave)
            self.itens_horario.append(it)
        raiz_hor = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Funcionar em"), None, "")
        raiz_hor.setImage_(icone("calendar", "Horário"))
        raiz_hor.setSubmenu_(sub_hor)
        ajustes.addItem_(raiz_hor)
        sub_halo = NSMenu.alloc().init()
        self.item_halo = self.novo_item(sub_halo, "Mostrar círculo enquanto mexe", "alternarHalo:")
        sub_halo.addItem_(NSMenuItem.separatorItem())
        sub_halo.addItem_(NSMenuItem.separatorItem())
        self.itens_tamanho = []
        for px, nome in TAMANHOS_HALO:
            it = self.novo_item(sub_halo, nome, "escolherTamanho:")
            it.setTag_(px)
            self.itens_tamanho.append(it)
        sub_halo.addItem_(NSMenuItem.separatorItem())
        self.itens_cor = []
        for chave, (nome, _metodo) in CORES_HALO.items():
            it = self.novo_item(sub_halo, nome, "escolherCor:")
            it.setRepresentedObject_(chave)
            self.itens_cor.append(it)
        raiz_halo = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Círculo no cursor"), None, "")
        raiz_halo.setImage_(icone("circle.circle", "Círculo"))
        raiz_halo.setSubmenu_(sub_halo)
        ajustes.addItem_(raiz_halo)
        sub_int = NSMenu.alloc().init()
        self.itens_intensidade = []
        for chave, (nome, *_resto) in INTENSIDADES.items():
            it = self.novo_item(sub_int, nome, "escolherIntensidade:")
            it.setRepresentedObject_(chave)
            self.itens_intensidade.append(it)
        raiz_int = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Intensidade do movimento"), None, "")
        raiz_int.setImage_(icone("dial.medium", "Intensidade"))
        raiz_int.setSubmenu_(sub_int)
        ajustes.addItem_(raiz_int)
        self.acordado = self.novo_item(ajustes, "Não deixar o Mac dormir enquanto ativo", "alternarAcordado:", "sun.max")
        self.item_bateria = self.novo_item(ajustes, tr("Descansar com bateria abaixo de {n}%", n=LIMITE_BATERIA), "alternarBateria:", "battery.25")
        self.sub_excluidos = NSMenu.alloc().init()
        self.sub_excluidos.setDelegate_(self)
        raiz_exc = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Não mexer quando estes apps estão na frente"), None, "")
        raiz_exc.setImage_(icone("hand.raised", "Apps"))
        raiz_exc.setSubmenu_(self.sub_excluidos)
        ajustes.addItem_(raiz_exc)
        self.menuNeedsUpdate_(self.sub_excluidos)
        ajustes.addItem_(NSMenuItem.separatorItem())
        sub_idioma = NSMenu.alloc().init()
        self.itens_idioma = []
        for chave, nome in IDIOMAS.items():
            it = self.novo_item(sub_idioma, nome, "escolherIdioma:")
            it.setRepresentedObject_(chave)
            self.itens_idioma.append(it)
        raiz_idioma = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Idioma") + " / Language", None, "")
        raiz_idioma.setImage_(icone("globe", "Idioma"))
        raiz_idioma.setSubmenu_(sub_idioma)
        ajustes.addItem_(raiz_idioma)
        self.login = self.novo_item(ajustes, "Abrir ao ligar o Mac", "alternarLogin:", "power.circle")
        ajustes.addItem_(NSMenuItem.separatorItem())
        self.novo_item(ajustes, "Ver registro (log)…", "abrirLog:", "doc.text")
        self.novo_item(ajustes, "Abrir pasta de dados…", "abrirPasta:", "folder")
        self.novo_item(ajustes, "Restaurar ajustes padrão", "restaurarPadrao:", "arrow.counterclockwise")
        self.raiz_ajustes = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Ajustes"), None, "")
        self.raiz_ajustes.setImage_(icone("gearshape", "Ajustes"))
        self.raiz_ajustes.setSubmenu_(ajustes)
        menu.addItem_(self.raiz_ajustes)
        menu.addItem_(NSMenuItem.separatorItem())
        sobre = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(f"🏴‍☠️ {NOME} {VERSAO}", None, "")
        sobre.setEnabled_(False)
        menu.addItem_(sobre)
        self.item_atualizar = self.novo_item(menu, "Procurar atualizações…", "procurarAtualizacoes:",
                                             "arrow.triangle.2.circlepath")
        self.versao_nova = None
        menu.addItem_(NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Sair do {nome}", nome=NOME), "terminate:", "q"))
        self.menu = menu
        # clique esquerdo abre o painel; clique direito (ou control-clique) abre este menu completo
        self.item.button().setTarget_(self)
        self.item.button().setAction_("cliqueBarra:")
        self.item.button().sendActionOn_((1 << 2) | (1 << 4))  # soltar botão esquerdo / direito
        if not tem_permissao() and not self.cfg["pediu_permissao"]:
            Quartz.CGRequestPostEventAccess()  # pedido do macOS só na primeira vez
            self.cfg["pediu_permissao"] = True
            salvar_config(self.cfg)
        self.caffeinate = None
        self.halo = criar_halo()
        self.halo.contentView().cor = cor_do_halo(self.cfg)
        self.mexendo_agora = False
        self.timer_halo = None
        self.atualizar_(None)
        t = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(1.0, self, "atualizar:", None, True)
        t.setTolerance_(0.3)  # deixa o macOS agrupar os despertares (economiza CPU/bateria)

    def novo_item(self, menu, titulo, acao, simbolo=None, tecla=""):
        titulo = tr(titulo)
        it = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(titulo, acao, tecla)
        if simbolo:
            img = icone(simbolo, titulo)
            if img is not None:
                it.setImage_(img)
        it.setTarget_(self)
        menu.addItem_(it)
        return it

    @protegido
    def atualizar_(self, _):
        permissao = tem_permissao()
        if permissao != getattr(self, "ultima_permissao", None):
            self.ultima_permissao = permissao
            log("permissão de Acessibilidade: " + ("SIM" if permissao else "NÃO"))
        if self.permissao.isHidden() != permissao:
            self.permissao.setHidden_(permissao)
        r = self.robo
        espera = self.cfg["inatividade"]
        frente = NSWorkspace.sharedWorkspace().frontmostApplication()
        nome_frente = frente.localizedName() if frente is not None else None
        self.nome_frente = nome_frente
        r.app_excluido = nome_frente if nome_frente in self.cfg["apps_excluidos"] else None
        desligar_em = self.cfg["desligar_em"]
        if desligar_em and time.time() >= desligar_em and r.ligado:
            r.ligado = False
            self.cfg["ligado"] = False
            self.cfg["desligar_em"] = 0
            salvar_config(self.cfg)
            log("desligado sozinho (tempo combinado acabou)")
        pausado = r.pausado()
        if getattr(self, "estava_pausado", False) and not pausado:
            log("pausa acabou — voltou a funcionar")
            self.cfg["pausado_ate"] = 0
            salvar_config(self.cfg)
        self.estava_pausado = pausado
        self.mexendo_agora = False
        if not r.thread.is_alive():
            log("robô parou — reiniciando")
            r.iniciar_thread()
        if not r.ligado:
            simbolo, texto = "cursorarrow.slash", tr("Desativado")
            cor = NSColor.systemGrayColor()
        elif pausado:
            amanha = time.localtime(r.pausado_ate).tm_yday != time.localtime().tm_yday
            simbolo, texto = "pause.circle", tr("Pausado até amanhã {h}" if amanha else "Pausado até {h}",
                                                h=time.strftime("%H:%M", time.localtime(r.pausado_ate)))
            cor = NSColor.systemGrayColor()
        elif not dentro_do_horario(self.cfg):
            simbolo, texto = "moon.zzz", tr("Fora do horário — volta {quando}", quando=proximo_inicio(self.cfg))
            cor = NSColor.systemGrayColor()
        elif r.bateria_baixa():
            simbolo, texto = "battery.25", tr("Bateria em {p}% — descansando para poupar", p=r.bateria[1])
            cor = NSColor.systemGrayColor()
        elif r.app_excluido:
            simbolo, texto = "hand.raised", tr("Parado porque o {app} está na frente", app=r.app_excluido)
            cor = NSColor.systemGrayColor()
        elif r.bloqueada:
            simbolo, texto = "lock", tr("Tela bloqueada, apagada ou no protetor — esperando você")
            cor = NSColor.systemGrayColor()
        elif not permissao:
            simbolo, texto = "exclamationmark.triangle", tr("Sem permissão de Acessibilidade")
            cor = NSColor.systemOrangeColor()
        elif r.movendo or time.time() - r.ultimo_manual >= espera:
            simbolo, texto = "cursorarrow.motionlines", tr("Mexendo o mouse por você")
            cor = NSColor.systemGreenColor()  # verde = funcionando
            self.mexendo_agora = True
        else:
            falta = max(0, int(espera - (time.time() - r.ultimo_manual)) + 1)
            simbolo, texto = "cursorarrow", tr("Ativo — começa após {n}s parado", n=falta)
            cor = None  # cor normal da barra (preto/branco)
        self.texto_estado = texto
        cinza = cor is not None and cor.isEqual_(NSColor.systemGrayColor())
        if simbolo != getattr(self, "simbolo", None):
            self.simbolo = simbolo
            if simbolo in ("cursorarrow", "cursorarrow.motionlines"):  # ligado: o próprio Greenbeard
                img = glifo_greenbeard(movendo=simbolo == "cursorarrow.motionlines")
            else:
                img = icone(simbolo, texto)
            if img is not None and cor is not None:
                # verde (mexendo) / laranja (sem permissão): cor pintada na imagem; parado/desligado: mais clarinho
                img = esmaecer(img) if cinza else pintar(img, cor)
            if img is not None:
                self.item.button().setImage_(img)
            else:
                self.item.button().setTitle_("🖱")

        agora = time.time()
        passou = min(agora - self.ultima_atualizacao, 5)  # Mac dormindo não conta
        self.ultima_atualizacao = agora
        novos = r.movimentos_feitos - self.movimentos_contados
        self.movimentos_contados = r.movimentos_feitos
        self.estatisticas.somar(movimentos=novos, segundos=passou if self.mexendo_agora else 0)
        if int(agora) % 60 == 0:
            self.estatisticas.salvar()
        if agora - getattr(self, "ultima_limpeza", 0) > 300:
            self.ultima_limpeza = agora
            liberar_memoria()
        linha = self.estatisticas.texto()
        if linha != self.linha_estatisticas.title():
            self.linha_estatisticas.setTitle_(linha)
        self.ajustar_timer_halo()
        # contagem regressiva pequena ao lado do ícone (pausa ou "desligar sozinho")
        restante = 0
        if r.ligado and pausado:
            restante = r.pausado_ate - time.time()
        elif r.ligado and self.cfg["desligar_em"] > time.time():
            restante = self.cfg["desligar_em"] - time.time()
        if restante > 0:
            h, mnt = divmod(int(restante // 60) + 1, 60)
            rotulo = f" {h}h{mnt:02d}" if h else f" {mnt}m"
        else:
            rotulo = ""
        botao = self.item.button()
        if botao.title() != rotulo:
            botao.setTitle_(rotulo)
            botao.setImagePosition_(NSImageLeft)
            botao.setFont_(NSFont.monospacedDigitSystemFontOfSize_weight_(11, 0))
        # só mexe na barra quando algo mudou (redesenhar a cada segundo gasta CPU à toa)
        if (simbolo, texto) != getattr(self, "ultimo_estado_botao", None):
            self.ultimo_estado_botao = (simbolo, texto)
            botao.setToolTip_(f"{NOME} — {texto}")
            botao.setAccessibilityLabel_(f"{NOME}: {texto}")  # para o VoiceOver
        if r.ligado and self.cfg["desligar_em"] > time.time():
            texto += " · desliga às " + time.strftime("%H:%M", time.localtime(self.cfg["desligar_em"]))
        estado_menu = (texto, r.ligado, pausado)
        if estado_menu != getattr(self, "ultimo_estado_menu", None):
            self.ultimo_estado_menu = estado_menu
            self.status.setTitle_(texto)
            self.toggle.setTitle_(tr("Desativar" if r.ligado else "Ativar"))
            self.pausa.setHidden_(not r.ligado or pausado)
            self.ligar_por.setHidden_(not r.ligado)
            self.retomar.setHidden_(not (r.ligado and pausado))
        self.item_halo.setState_(NSControlStateValueOn if self.cfg["halo"] else NSControlStateValueOff)
        for it in self.itens_tamanho:
            it.setState_(NSControlStateValueOn if it.tag() == self.cfg["tamanho_halo"] else NSControlStateValueOff)
        for it in self.itens_cor:
            it.setState_(NSControlStateValueOn if it.representedObject() == self.cfg["cor_halo"] else NSControlStateValueOff)
        atual = intensidade_atual(self.cfg)
        for it in self.itens_intensidade:
            it.setState_(NSControlStateValueOn if it.representedObject() == atual else NSControlStateValueOff)
        self.acordado.setState_(NSControlStateValueOn if self.cfg["manter_acordado"] else NSControlStateValueOff)
        self.ajustar_caffeinate(r.ligado and not pausado and not r.bloqueada and permissao and not r.bateria_baixa()
                                and dentro_do_horario(self.cfg) and self.cfg["manter_acordado"])
        self.item_bateria.setState_(NSControlStateValueOn if self.cfg["poupar_bateria"] else NSControlStateValueOff)
        for it in self.itens_horario:
            it.setState_(NSControlStateValueOn if it.representedObject() == self.cfg["horario"] else NSControlStateValueOff)
        for it in self.itens_tempo:
            it.setState_(NSControlStateValueOn if it.tag() == espera else NSControlStateValueOff)
        self.login.setState_(NSControlStateValueOn if AGENTE.exists() else NSControlStateValueOff)
        for it in self.itens_idioma:
            it.setState_(NSControlStateValueOn if it.representedObject() == self.cfg["idioma"] else NSControlStateValueOff)
        if self.versao_nova:
            titulo = tr("Atualizar para a versão {v}…", v=self.versao_nova["versao"])
            if self.item_atualizar.title() != titulo:
                self.item_atualizar.setTitle_(titulo)
        # procura atualização sozinha uma vez por dia (só avisa no menu, sem janela)
        if time.time() - getattr(self, "ultima_busca", 0) > 86400:
            self.ultima_busca = time.time()
            threading.Thread(target=self.buscar_em_segundo_plano, args=(False,), daemon=True).start()
        self.atualizar_painel()

    def applicationWillTerminate_(self, _):
        self.estatisticas.salvar()
        log(f"{NOME} fechado")

    @protegido
    def ligarPor_(self, item):
        horas = int(item.tag())
        self.cfg["desligar_em"] = int(time.time() + horas * 3600) if horas else 0
        salvar_config(self.cfg)
        log(f"vai desligar sozinho em {horas} h" if horas else "sem limite de tempo")
        self.atualizar_(None)

    @protegido
    def alternar_(self, _):
        self.robo.ligado = not self.robo.ligado
        self.cfg["ligado"] = self.robo.ligado
        self.cfg["desligar_em"] = 0
        salvar_config(self.cfg)
        log("ativado" if self.robo.ligado else "desativado")
        self.atualizar_(None)

    def ajustar_timer_halo(self):
        """Timer do círculo só roda enquanto o Greenbeard está mexendo (economiza CPU/bateria no resto do tempo)."""
        querer = self.cfg["halo"] and self.mexendo_agora
        if querer and self.timer_halo is None:
            self.timer_halo = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                1 / 30, self, "seguirCursor:", None, True)
        elif not querer and self.timer_halo is not None:
            self.timer_halo.invalidate()
            self.timer_halo = None
            self.seguirCursor_(None)  # esconde o círculo

    @protegido
    def seguirCursor_(self, _):
        """Mostra o círculo verde em volta do cursor só enquanto o Greenbeard está mexendo por você."""
        r = self.robo
        mostrar = (self.cfg["halo"] and self.mexendo_agora and r.ligado
                   and time.time() - r.ultimo_manual >= self.cfg["inatividade"])
        if not mostrar:
            if self.halo.isVisible():
                self.halo.orderOut_(None)
            return
        if not r.movendo and self.halo.isVisible():  # cursor parado entre movimentos: ~8 quadros/s bastam
            self.pulo_halo = (getattr(self, "pulo_halo", 0) + 1) % 4
            if self.pulo_halo:
                return
        x, y = posicao_mouse()
        altura_principal = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID()).size.height
        lado = self.cfg["tamanho_halo"]
        if self.halo.frame().size.width != lado:
            self.halo.setContentSize_((lado, lado))
            self.halo.contentView().setFrame_(NSMakeRect(0, 0, lado, lado))
        self.halo.setFrameOrigin_((x - lado / 2, altura_principal - y - lado / 2))
        self.halo.setAlphaValue_(0.75 + 0.25 * math.sin(time.time() * 3))  # "respira" de leve
        if not self.halo.isVisible():
            self.halo.orderFrontRegardless()

    @protegido
    def escolherTamanho_(self, item):
        self.cfg["tamanho_halo"] = int(item.tag())
        self.cfg["halo"] = True
        salvar_config(self.cfg)
        self.atualizar_(None)

    @protegido
    def escolherCor_(self, item):
        self.cfg["cor_halo"] = str(item.representedObject())
        self.cfg["halo"] = True
        salvar_config(self.cfg)
        self.halo.contentView().cor = cor_do_halo(self.cfg)
        self.halo.contentView().setNeedsDisplay_(True)
        self.atualizar_(None)

    @protegido
    def alternarHalo_(self, _):
        self.cfg["halo"] = not self.cfg["halo"]
        salvar_config(self.cfg)
        self.atualizar_(None)

    @protegido
    def protetorLigou_(self, _):
        self.robo.protetor_de_tela = True
        self.robo.bloqueada = True
        log("protetor de tela ligou — Greenbeard espera")

    @protegido
    def protetorDesligou_(self, _):
        self.robo.protetor_de_tela = False
        self.acordou_(None)

    @protegido
    def acordou_(self, _):
        """Mac acordou / voltou à sessão: dá o tempo normal antes de mexer, em vez de mexer na hora."""
        self.robo.ultimo_manual = time.time()
        self.robo.pos_esperada = posicao_mouse()

    def ajustar_caffeinate(self, querer):
        """Segura o Mac acordado (tela e sistema) só enquanto o Greenbeard está ativo."""
        rodando = self.caffeinate is not None and self.caffeinate.poll() is None
        if querer and not rodando:
            self.caffeinate = subprocess.Popen(["/usr/bin/caffeinate", "-di", "-w", str(os.getpid())])
        elif not querer and rodando:
            self.caffeinate.terminate()
            self.caffeinate = None

    def definir_pausa(self, ate):
        self.robo.pausado_ate = ate
        self.cfg["pausado_ate"] = int(ate)
        salvar_config(self.cfg)
        self.estava_pausado = ate > time.time()
        log("retomado" if not ate else "pausado até " + time.strftime("%d/%m %H:%M", time.localtime(ate)))
        self.atualizar_(None)

    @protegido
    def pausar_(self, item):
        self.definir_pausa(time.time() + int(item.tag()) * 60)

    @protegido
    def pausarAteAmanha_(self, _):
        t = time.localtime(time.time() + 86400)
        self.definir_pausa(time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 8, 0, 0, 0, 0, -1)))

    @protegido
    def retomar_(self, _):
        self.definir_pausa(0)

    @protegido
    def escolherHorario_(self, item):
        self.cfg["horario"] = str(item.representedObject())
        salvar_config(self.cfg)
        log("horário: " + self.cfg["horario"])
        self.atualizar_(None)

    @protegido
    def escolherIntensidade_(self, item):
        self.cfg["intensidade"] = str(item.representedObject())
        salvar_config(self.cfg)
        self.atualizar_(None)

    @protegido
    def alternarBateria_(self, _):
        self.cfg["poupar_bateria"] = not self.cfg["poupar_bateria"]
        salvar_config(self.cfg)
        self.atualizar_(None)

    @protegido
    def alternarAcordado_(self, _):
        self.cfg["manter_acordado"] = not self.cfg["manter_acordado"]
        salvar_config(self.cfg)
        self.atualizar_(None)

    @protegido
    def escolherTempo_(self, item):
        self.cfg["inatividade"] = int(item.tag())
        salvar_config(self.cfg)
        self.atualizar_(None)

    @protegido
    def alternarLogin_(self, _):
        uid = str(os.getuid())
        if AGENTE.exists():
            subprocess.run(["/bin/launchctl", "bootout", f"gui/{uid}/{ROTULO}"], capture_output=True)
            AGENTE.unlink()
            log("não abre mais ao ligar o Mac")
        else:
            app = "/Applications/Greenbeard.app"
            AGENTE.parent.mkdir(parents=True, exist_ok=True)
            AGENTE.write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{ROTULO}</string>
  <key>ProgramArguments</key>
  <array><string>{app}/Contents/MacOS/greenbeard</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ThrottleInterval</key><integer>10</integer>
</dict>
</plist>
''')
            log("vai abrir ao ligar o Mac")
        self.atualizar_(None)

    @protegido
    def menuNeedsUpdate_(self, menu):
        """Monta a lista de apps na hora em que você abre o submenu."""
        if menu is getattr(self, "sub_semana", None):
            menu.removeAllItems()
            total = 0
            for rotulo, seg, movs in self.estatisticas.ultimos_dias():
                total += seg
                it = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                    tr("{rotulo}: {d} · {n} movimentos", rotulo=rotulo, d=formatar_duracao(seg), n=movs), None, "")
                it.setEnabled_(False)
                menu.addItem_(it)
            menu.addItem_(NSMenuItem.separatorItem())
            soma = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("7 dias: {d}", d=formatar_duracao(total)), None, "")
            soma.setEnabled_(False)
            menu.addItem_(soma)
            return
        if menu is not self.sub_excluidos:
            return
        menu.removeAllItems()
        frente = getattr(self, "nome_frente", None)
        if frente and frente not in self.cfg["apps_excluidos"]:
            it = self.novo_item(menu, tr("Adicionar “{app}” (app da frente)", app=frente), "adicionarExcluido:", "plus.circle")
            it.setRepresentedObject_(frente)
        if self.cfg["apps_excluidos"]:
            menu.addItem_(NSMenuItem.separatorItem())
            for nome in self.cfg["apps_excluidos"]:
                it = self.novo_item(menu, nome, "removerExcluido:")
                it.setRepresentedObject_(nome)
                it.setState_(NSControlStateValueOn)
                it.setToolTip_(tr("Clique para tirar da lista"))
        if menu.numberOfItems() == 0:
            vazio = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(tr("Abra um app e volte aqui para adicioná-lo"), None, "")
            vazio.setEnabled_(False)
            menu.addItem_(vazio)

    @protegido
    def adicionarExcluido_(self, item):
        nome = str(item.representedObject())
        if nome not in self.cfg["apps_excluidos"]:
            self.cfg["apps_excluidos"].append(nome)
            salvar_config(self.cfg)
            log(f"não mexe com {nome} na frente")
        self.menuNeedsUpdate_(self.sub_excluidos)
        self.atualizar_(None)

    @protegido
    def removerExcluido_(self, item):
        nome = str(item.representedObject())
        if nome in self.cfg["apps_excluidos"]:
            self.cfg["apps_excluidos"].remove(nome)
            salvar_config(self.cfg)
            log(f"voltou a mexer com {nome} na frente")
        self.menuNeedsUpdate_(self.sub_excluidos)
        self.atualizar_(None)

    @protegido
    def abrirLog_(self, _):
        log("registro aberto pelo menu")
        subprocess.Popen(["/usr/bin/open", "-a", "Console", str(ARQUIVO_LOG)])

    @protegido
    def abrirPasta_(self, _):
        subprocess.Popen(["/usr/bin/open", str(ARQUIVO_CONFIG.parent)])

    @protegido
    def restaurarPadrao_(self, _):
        """Volta os ajustes ao padrão (mantém ligado/desligado e não mexe em 'abrir ao ligar')."""
        ligado = self.cfg["ligado"]
        self.cfg.clear()
        self.cfg.update(PADRAO, ligado=ligado, pediu_permissao=True)
        self.robo.pausado_ate = 0.0
        salvar_config(self.cfg)
        self.halo.contentView().cor = cor_do_halo(self.cfg)
        log("ajustes restaurados ao padrão")
        self.atualizar_(None)

    @protegido
    def abrirPermissao_(self, _):
        Quartz.CGRequestPostEventAccess()
        NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(
            "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"))

    # ───────── painel: a janelinha que abre ao clicar no ícone ─────────
    # (fica dentro do App: o macOS chama os botões por seletor Objective-C, e só métodos da classe viram seletores)
    def montar_painel(self):
        # cabeçalho: logo, nome, estado e a chave grande de liga/desliga
        logo = NSImageView.alloc().init()
        app_instalado = "/Applications/Greenbeard.app"
        logo.setImage_(NSWorkspace.sharedWorkspace().iconForFile_(app_instalado) if os.path.exists(app_instalado)
                       else glifo_greenbeard(False))
        _largura(logo, 30).heightAnchor().constraintEqualToConstant_(30).setActive_(True)
        self.p_estado = _texto("", 11, 0.0, NSColor.secondaryLabelColor())
        self.p_estado.setLineBreakMode_(4)
        _largura(self.p_estado, 190)
        self.p_chave = NSSwitch.alloc().init()
        self.p_chave.setTarget_(self)
        self.p_chave.setAction_("chavePainel:")
        cabecalho = _pilha([logo, _pilha([_texto(NOME, 15, 0.6), self.p_estado], espaco=1), _espaco(), self.p_chave],
                           vertical=False, espaco=10)
        _largura(cabecalho, LARGURA_PAINEL - 28)
        self.p_permissao = NSButton.buttonWithTitle_target_action_(
            tr("⚠️  Dar permissão de Acessibilidade…"), self, "abrirPermissao:")
        self.p_permissao.setContentTintColor_(NSColor.systemOrangeColor())

        # hoje: presença e movimentos em números grandes
        self.p_presenca = _texto("", 22, 0.6, NSColor.systemGreenColor())
        self.p_movimentos = _texto("", 22, 0.6)
        self.p_semana = _texto("", 10, 0.0, NSColor.secondaryLabelColor())

        def numero(valor, nome):
            return _pilha([valor, _texto(nome, 10, 0.0, NSColor.secondaryLabelColor())], espaco=0)
        numeros = _pilha([numero(self.p_presenca, "de presença"), _espaco(), numero(self.p_movimentos, "movimentos")],
                         vertical=False)
        _largura(numeros, LARGURA_PAINEL - 48)
        cartao_hoje = _cartao("Hoje", "chart.bar.fill", _pilha([numeros, self.p_semana], espaco=6))

        # começar após X parado: slider grande
        self.p_slider = NSSlider.sliderWithValue_minValue_maxValue_target_action_(
            0, 0, len(TEMPOS) - 1, self, "sliderTempo:")
        self.p_slider.setNumberOfTickMarks_(len(TEMPOS))
        self.p_slider.setAllowsTickMarkValuesOnly_(True)
        _largura(self.p_slider, LARGURA_PAINEL - 130)
        self.p_valor_tempo = _texto("", 20, 0.6, NSColor.systemGreenColor())
        self.p_valor_tempo.setAlignment_(2)
        _largura(self.p_valor_tempo, 62)
        cartao_tempo = _cartao("Começar após", "timer", _pilha([
            _pilha([self.p_slider, self.p_valor_tempo], vertical=False, espaco=10),
            _texto("Mexe depois desse tempo sem você usar o Mac.", 10, 0.0, NSColor.secondaryLabelColor())], espaco=4))

        # pausar e desligar sozinho: botões segmentados
        def segmentos(rotulos, acao, largura):
            seg = NSSegmentedControl.segmentedControlWithLabels_trackingMode_target_action_(
                [tr(r) for r in rotulos], 0, self, acao)
            seg.setControlSize_(1)
            return _largura(seg, largura)
        self.p_pausa_txt = _texto("", 12, 0.5)
        self.p_pausa_seg = segmentos([n for _m, n in PAUSAS_PAINEL], "pausaPainel:", LARGURA_PAINEL - 124)
        self.p_retomar = NSButton.buttonWithTitle_target_action_(tr("Retomar"), self, "retomar:")
        self.p_retomar.setControlSize_(1)
        linha_pausa = _largura(_pilha([self.p_pausa_seg, _espaco(), self.p_retomar], vertical=False, espaco=6),
                               LARGURA_PAINEL - 48)
        cartao_pausa = _cartao("Pausar", "pause.circle.fill", _pilha([self.p_pausa_txt, linha_pausa], espaco=8))
        self.p_desligar_txt = _texto("", 12, 0.5)
        self.p_desligar_seg = segmentos([n for _h, n in DESLIGAR_PAINEL], "desligarPainel:", LARGURA_PAINEL - 48)
        cartao_desligar = _cartao("Desligar sozinho", "hourglass", _pilha([self.p_desligar_txt, self.p_desligar_seg],
                                                                         espaco=8))

        # movimento: intensidade e opções
        self.p_intensidade = segmentos([INTENSIDADES[k][0].split(" ")[0] for k in INTENSIDADES], "intensidadePainel:",
                                       LARGURA_PAINEL - 48)
        self.p_chaves = {}

        def opcao(chave, simbolo, titulo):
            sw = NSSwitch.alloc().init()
            sw.setControlSize_(1)
            sw.setTarget_(self)
            sw.setAction_("opcaoPainel:")
            sw.setIdentifier_(chave)
            self.p_chaves[chave] = sw
            linha = _pilha([_largura(_simbolo(simbolo, 12, NSColor.secondaryLabelColor()), 18), _texto(titulo, 12),
                            _espaco(), sw], vertical=False, espaco=7)
            return _largura(linha, LARGURA_PAINEL - 48)
        cartao_mov = _cartao("Movimento", "cursorarrow.motionlines", _pilha([
            self.p_intensidade,
            opcao("halo", "circle.circle", "Círculo no cursor"),
            opcao("manter_acordado", "sun.max", "Não deixar o Mac dormir"),
            opcao("poupar_bateria", "battery.25", tr("Descansar com bateria < {n}%", n=LIMITE_BATERIA)),
        ], espaco=7))

        # rodapé
        def botao(simbolo, dica, acao):
            b = NSButton.buttonWithImage_target_action_(
                NSImage.imageWithSystemSymbolName_accessibilityDescription_(simbolo, dica), self, acao)
            b.setBordered_(False)
            b.setToolTip_(tr(dica))
            b.setSymbolConfiguration_(_config_simbolo(14))
            b.setContentTintColor_(NSColor.secondaryLabelColor())
            return b
        rodape = _pilha([_texto(f"🏴‍☠️ {NOME} {VERSAO}", 10, 0.0, NSColor.tertiaryLabelColor()), _espaco(),
                         botao("arrow.triangle.2.circlepath", "Procurar atualizações", "procurarAtualizacoes:"),
                         botao("gearshape", "Ajustes", "menuAjustesPainel:"),
                         botao("power", f"Sair do {NOME}", "terminate:")], vertical=False, espaco=12)
        _largura(rodape, LARGURA_PAINEL - 28)

        tudo = _pilha([cabecalho, self.p_permissao, cartao_hoje, cartao_tempo, cartao_pausa, cartao_desligar,
                       cartao_mov, rodape], espaco=10)
        tudo.setEdgeInsets_((14, 12, 12, 12))
        _largura(tudo, LARGURA_PAINEL)
        controlador = NSViewController.alloc().init()
        controlador.setView_(tudo)
        self.popover = NSPopover.alloc().init()
        self.popover.setBehavior_(1)  # fecha ao clicar fora
        self.popover.setAnimates_(True)
        self.popover.setContentViewController_(controlador)

    def atualizar_painel(self, forcar=False):
        if getattr(self, "popover", None) is None or not (forcar or self.popover.isShown()):
            return
        r = self.robo
        pausado = r.pausado()
        self.p_chave.setState_(NSControlStateValueOn if r.ligado else NSControlStateValueOff)
        self.p_estado.setStringValue_(self.texto_estado)
        self.p_estado.setTextColor_(NSColor.systemGreenColor() if self.mexendo_agora else NSColor.secondaryLabelColor())
        self.p_permissao.setHidden_(bool(r.permissao))
        hoje = self.estatisticas.hoje()
        self.p_presenca.setStringValue_(formatar_duracao(hoje.get("segundos", 0)))
        self.p_movimentos.setStringValue_(str(int(hoje.get("movimentos", 0))))
        semana = self.estatisticas.ultimos_dias(7)
        self.p_semana.setStringValue_(tr("Últimos 7 dias: {d} · {n} movimentos",
                                         d=formatar_duracao(sum(s for _r, s, _m in semana)),
                                         n=sum(mv for _r, _s, mv in semana)))
        espera = self.cfg["inatividade"]
        self.p_slider.setIntegerValue_(min(range(len(TEMPOS)), key=lambda i: abs(TEMPOS[i] - espera)))
        self.p_valor_tempo.setStringValue_(f"{espera} s" if espera < 60 else f"{espera // 60} min")
        if pausado:
            amanha = time.localtime(r.pausado_ate).tm_yday != time.localtime().tm_yday
            self.p_pausa_txt.setStringValue_(tr("Pausado até amanhã {h}" if amanha else "Pausado até {h}",
                                                h=time.strftime("%H:%M", time.localtime(r.pausado_ate))))
        else:
            self.p_pausa_txt.setStringValue_(tr("Funcionando" if r.ligado else "Desligado"))
            self.p_pausa_seg.setSelectedSegment_(-1)
        self.p_pausa_txt.setTextColor_(NSColor.systemOrangeColor() if pausado else NSColor.labelColor())
        self.p_pausa_seg.setEnabled_(r.ligado)
        self.p_retomar.setEnabled_(pausado)
        desligar = self.cfg["desligar_em"]
        if desligar > time.time():
            self.p_desligar_txt.setStringValue_(tr("Desliga às {h}", h=time.strftime("%H:%M", time.localtime(desligar))))
        else:
            self.p_desligar_txt.setStringValue_(tr("Sem limite de tempo"))
            self.p_desligar_seg.setSelectedSegment_(len(DESLIGAR_PAINEL) - 1)
        self.p_desligar_seg.setEnabled_(r.ligado)
        self.p_intensidade.setSelectedSegment_(list(INTENSIDADES).index(intensidade_atual(self.cfg)))
        for chave, sw in self.p_chaves.items():
            sw.setState_(NSControlStateValueOn if self.cfg[chave] else NSControlStateValueOff)
        # o tamanho acompanha o conteúdo (ex.: o aviso de permissão aparece/some)
        tamanho = self.popover.contentViewController().view().fittingSize()
        if tamanho != self.popover.contentSize():
            self.popover.setContentSize_(tamanho)

    @protegido
    def cliqueBarra_(self, _):
        evento = NSApplication.sharedApplication().currentEvent()
        if evento is not None and (evento.type() == 4 or evento.modifierFlags() & (1 << 18)):  # direito / control
            self.mostrar_menu()
            return
        if getattr(self, "popover", None) is None:
            self.montar_painel()
        if self.popover.isShown():
            self.popover.performClose_(None)
            return
        self.atualizar_painel(forcar=True)
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        self.popover.showRelativeToRect_ofView_preferredEdge_(self.item.button().bounds(), self.item.button(), 1)

    def mostrar_menu(self):
        if getattr(self, "popover", None) is not None and self.popover.isShown():
            self.popover.performClose_(None)
        self.item.setMenu_(self.menu)
        self.item.button().performClick_(None)  # abre o menu completo (espera fechar)
        self.item.setMenu_(None)

    @protegido
    def chavePainel_(self, _):
        self.alternar_(None)

    @protegido
    def sliderTempo_(self, slider):
        seg = TEMPOS[int(round(slider.doubleValue()))]
        if seg != self.cfg["inatividade"]:
            self.cfg["inatividade"] = seg
            salvar_config(self.cfg)
            self.atualizar_(None)

    @protegido
    def pausaPainel_(self, seg):
        minutos = PAUSAS_PAINEL[seg.selectedSegment()][0]
        if minutos:
            self.definir_pausa(time.time() + minutos * 60)
        else:
            self.pausarAteAmanha_(None)

    @protegido
    def desligarPainel_(self, seg):
        horas = DESLIGAR_PAINEL[seg.selectedSegment()][0]
        self.cfg["desligar_em"] = int(time.time() + horas * 3600) if horas else 0
        salvar_config(self.cfg)
        log(f"vai desligar sozinho em {horas} h" if horas else "sem limite de tempo")
        self.atualizar_(None)

    @protegido
    def intensidadePainel_(self, seg):
        self.cfg["intensidade"] = list(INTENSIDADES)[seg.selectedSegment()]
        salvar_config(self.cfg)
        self.atualizar_(None)

    @protegido
    def opcaoPainel_(self, sw):
        chave = str(sw.identifier())
        self.cfg[chave] = sw.state() == NSControlStateValueOn
        salvar_config(self.cfg)
        self.atualizar_(None)

    @protegido
    def menuAjustesPainel_(self, botao):
        self.raiz_ajustes.submenu().popUpMenuPositioningItem_atLocation_inView_(
            None, NSMakePoint(0, botao.bounds().size.height + 4), botao)

    # ───────── idioma e atualizações ─────────
    @protegido
    def escolherIdioma_(self, item):
        escolha = str(item.representedObject())
        if escolha == self.cfg["idioma"]:
            return
        antes = IDIOMA
        self.cfg["idioma"] = escolha
        salvar_config(self.cfg)
        log(f"idioma: {escolha}")
        if escolher_idioma(self.cfg) != antes:  # o menu é montado na abertura: reabre já no idioma novo
            reabrir_depois_de_fechar()
            NSApplication.sharedApplication().terminate_(None)
        self.atualizar_(None)

    @protegido
    def procurarAtualizacoes_(self, _):
        if getattr(self, "popover", None) is not None and self.popover.isShown():
            self.popover.performClose_(None)
        threading.Thread(target=self.buscar_em_segundo_plano, args=(True,), daemon=True).start()

    @objc.python_method
    def buscar_em_segundo_plano(self, avisar):
        with objc.autorelease_pool():
            achou = buscar_ultima_versao()
        AppHelper.callAfter(self.resultado_da_busca, achou, avisar)

    @objc.python_method
    def alerta(self, titulo, texto, botoes):
        from AppKit import NSAlert
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        a = NSAlert.alloc().init()
        a.setMessageText_(titulo)
        a.setInformativeText_(texto)
        for b in botoes:
            a.addButtonWithTitle_(b)
        return a.runModal() - 1000  # 0 = primeiro botão

    @objc.python_method
    def resultado_da_busca(self, achou, avisar):
        if achou is None:
            if avisar:
                self.alerta(tr("Não consegui procurar atualizações"), tr("Confira a internet e tente de novo."), [tr("OK")])
            return
        nova = versao_numeros(achou["versao"]) > versao_numeros(VERSAO)
        self.versao_nova = achou if nova else None
        self.atualizar_(None)
        if not avisar:
            return
        if not nova:
            self.alerta(tr("O {nome} está atualizado", nome=NOME),
                        tr("Você está na versão mais nova ({v}).", v=VERSAO), [tr("OK")])
            return
        escolha = self.alerta(tr("Nova versão do {nome}: {v}", nome=NOME, v=achou["versao"]),
                              tr("Você tem a {atual}. Atualizar agora? O {nome} fecha e abre de novo sozinho.",
                                 atual=VERSAO, nome=NOME),
                              [tr("Atualizar agora"), tr("Depois"), tr("Ver novidades")])
        if escolha == 0:
            log(f"atualizando para {achou['versao']}")
            threading.Thread(target=self.baixar_e_instalar, args=(achou,), daemon=True).start()
        elif escolha == 2 and achou["notas"]:
            NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(achou["notas"]))

    @objc.python_method
    def baixar_e_instalar(self, achou):
        with objc.autorelease_pool():
            ok = rodar_atualizador()
        AppHelper.callAfter(self.depois_de_atualizar, ok)

    @objc.python_method
    def depois_de_atualizar(self, ok):
        if ok:  # reabre já na versão nova
            reabrir_depois_de_fechar()
            NSApplication.sharedApplication().terminate_(None)
        else:
            self.alerta(tr("Não consegui baixar a atualização"),
                        tr("Confira a internet e tente de novo. Se continuar, reinstale com o comando do site."),
                        [tr("OK")])


def ja_esta_rodando():
    """Só uma cópia do Greenbeard por vez (abrir de novo não cria um segundo ícone)."""
    global _trava
    ARQUIVO_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(ARQUIVO_CONFIG.parent, 0o700)  # ajustes, estatísticas e PID: só você lê
    _trava = open(ARQUIVO_CONFIG.parent / "mouse.lock", "w")
    try:
        fcntl.flock(_trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
        (ARQUIVO_CONFIG.parent / "mouse.pid").write_text(str(os.getpid()))
        return False
    except OSError:
        return True


if __name__ == "__main__":
    os.umask(0o077)  # tudo o que o Greenbeard cria (registro, ajustes) fica só para você
    if ja_esta_rodando():
        log("já estava rodando; esta cópia saiu")
        raise SystemExit(0)
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    delegate = App.alloc().init()
    app.setDelegate_(delegate)
    signal.signal(signal.SIGTERM, lambda *_: AppHelper.callAfter(app.terminate_, None))
    AppHelper.installMachInterrupt()
    try:
        AppHelper.runEventLoop()
    finally:
        if getattr(delegate, "estatisticas", None) is not None:
            delegate.estatisticas.salvar()
