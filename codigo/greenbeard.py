"""
Greenbeard — o pirata que mantém sua bandeira verde hasteada: simulador de presença na barra de menus do Mac.

Fica só no ícone da barra de cima (sem Dock, sem janela). Quando você fica parado
por alguns segundos, mexe o mouse de leve; quando você usa o mouse ou o teclado,
devolve o controle na hora.

Nunca mexe: com a tela bloqueada/apagada/no protetor, fora do horário escolhido,
com bateria baixa, com um app da lista "não mexer" na frente, ou enquanto você
segura um botão do mouse. Instalado por instalar.sh; testado por testes/teste_app.py.
"""

VERSAO = "3.2"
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
)
from Foundation import NSTimer, NSDistributedNotificationCenter, NSMakePoint, NSMakeSize
from PyObjCTools import AppHelper
import Quartz
import objc

ARQUIVO_LOG = Path.home() / "Library/Logs/Greenbeard.log"
ARQUIVO_CONFIG = Path.home() / "Library/Application Support/Greenbeard/config.json"
ARQUIVO_ESTATISTICAS = Path.home() / "Library/Application Support/Greenbeard/estatisticas.json"
ROTULO = "local.greenbeard"
AGENTE = Path.home() / f"Library/LaunchAgents/{ROTULO}.plist"
TEMPOS = [5, 15, 30, 60, 120, 300]   # opções de "começar após X parado"
PADRAO = {"ligado": True, "inatividade": 5, "pediu_permissao": False, "manter_acordado": True, "discreto": False, "halo": True, "intensidade": "", "horario": "sempre", "pausado_ate": 0, "poupar_bateria": True, "cor_halo": "verde", "tamanho_halo": 56, "desligar_em": 0, "apps_excluidos": []}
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
PAUSAS = [(15, "15 minutos"), (30, "30 minutos"), (60, "1 hora"), (120, "2 horas")]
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
            return ("hoje" if d == 0 else nomes[t.tm_wday]) + f" {ini:02d}:00"
    return "?"


def validar_config(cfg):
    """Qualquer valor estranho (arquivo editado à mão, versão antiga) volta ao padrão."""
    limpo = dict(PADRAO)
    for chave, padrao in PADRAO.items():
        valor = cfg.get(chave, padrao)
        if isinstance(padrao, bool):
            limpo[chave] = valor if isinstance(valor, bool) else padrao
        elif isinstance(padrao, int):
            ok = isinstance(valor, (int, float)) and not isinstance(valor, bool) and (valor > 0 or padrao == 0)
            limpo[chave] = int(valor) if ok else padrao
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
            self.dias = dados if isinstance(dados, dict) else {}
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
            rotulo = "Hoje" if d == 0 else "Ontem" if d == 1 else f"{nomes[t.tm_wday]} {t.tm_mday:02d}/{t.tm_mon:02d}"
            saida.append((rotulo, float(dados.get("segundos", 0)), int(dados.get("movimentos", 0))))
        return saida

    def texto(self):
        d = self.hoje()
        return f"Hoje: {formatar_duracao(d.get('segundos', 0))} de presença · {int(d.get('movimentos', 0))} movimentos"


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
        self.pausa = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Pausar por", None, "")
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
        self.ligar_por = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Desligar sozinho daqui a", None, "")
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
        raiz = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Começar após ficar parado", None, "")
        raiz.setImage_(icone("timer", "Tempo"))
        raiz.setSubmenu_(sub)
        ajustes.addItem_(raiz)
        sub_hor = NSMenu.alloc().init()
        self.itens_horario = []
        for chave, (nome, *_resto) in HORARIOS.items():
            it = self.novo_item(sub_hor, nome, "escolherHorario:")
            it.setRepresentedObject_(chave)
            self.itens_horario.append(it)
        raiz_hor = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Funcionar em", None, "")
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
        raiz_halo = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Círculo no cursor", None, "")
        raiz_halo.setImage_(icone("circle.circle", "Círculo"))
        raiz_halo.setSubmenu_(sub_halo)
        ajustes.addItem_(raiz_halo)
        sub_int = NSMenu.alloc().init()
        self.itens_intensidade = []
        for chave, (nome, *_resto) in INTENSIDADES.items():
            it = self.novo_item(sub_int, nome, "escolherIntensidade:")
            it.setRepresentedObject_(chave)
            self.itens_intensidade.append(it)
        raiz_int = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Intensidade do movimento", None, "")
        raiz_int.setImage_(icone("dial.medium", "Intensidade"))
        raiz_int.setSubmenu_(sub_int)
        ajustes.addItem_(raiz_int)
        self.acordado = self.novo_item(ajustes, "Não deixar o Mac dormir enquanto ativo", "alternarAcordado:", "sun.max")
        self.item_bateria = self.novo_item(ajustes, f"Descansar com bateria abaixo de {LIMITE_BATERIA}%", "alternarBateria:", "battery.25")
        self.sub_excluidos = NSMenu.alloc().init()
        self.sub_excluidos.setDelegate_(self)
        raiz_exc = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Não mexer quando estes apps estão na frente", None, "")
        raiz_exc.setImage_(icone("hand.raised", "Apps"))
        raiz_exc.setSubmenu_(self.sub_excluidos)
        ajustes.addItem_(raiz_exc)
        self.menuNeedsUpdate_(self.sub_excluidos)
        ajustes.addItem_(NSMenuItem.separatorItem())
        self.login = self.novo_item(ajustes, "Abrir ao ligar o Mac", "alternarLogin:", "power.circle")
        ajustes.addItem_(NSMenuItem.separatorItem())
        self.novo_item(ajustes, "Ver registro (log)…", "abrirLog:", "doc.text")
        self.novo_item(ajustes, "Abrir pasta de dados…", "abrirPasta:", "folder")
        self.novo_item(ajustes, "Restaurar ajustes padrão", "restaurarPadrao:", "arrow.counterclockwise")
        raiz_ajustes = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Ajustes", None, "")
        raiz_ajustes.setImage_(icone("gearshape", "Ajustes"))
        raiz_ajustes.setSubmenu_(ajustes)
        menu.addItem_(raiz_ajustes)
        menu.addItem_(NSMenuItem.separatorItem())
        sobre = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(f"🏴‍☠️ {NOME} {VERSAO}", None, "")
        sobre.setEnabled_(False)
        menu.addItem_(sobre)
        menu.addItem_(NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(f"Sair do {NOME}", "terminate:", "q"))
        self.item.setMenu_(menu)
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
            simbolo, texto = "cursorarrow.slash", "Desativado"
            cor = NSColor.systemGrayColor()
        elif pausado:
            amanha = time.localtime(r.pausado_ate).tm_yday != time.localtime().tm_yday
            simbolo, texto = "pause.circle", "Pausado até " + ("amanhã " if amanha else "") + time.strftime(
                "%H:%M", time.localtime(r.pausado_ate))
            cor = NSColor.systemGrayColor()
        elif not dentro_do_horario(self.cfg):
            simbolo, texto = "moon.zzz", "Fora do horário — volta " + proximo_inicio(self.cfg)
            cor = NSColor.systemGrayColor()
        elif r.bateria_baixa():
            simbolo, texto = "battery.25", f"Bateria em {r.bateria[1]}% — descansando para poupar"
            cor = NSColor.systemGrayColor()
        elif r.app_excluido:
            simbolo, texto = "hand.raised", f"Parado porque o {r.app_excluido} está na frente"
            cor = NSColor.systemGrayColor()
        elif r.bloqueada:
            simbolo, texto = "lock", "Tela bloqueada, apagada ou no protetor — esperando você"
            cor = NSColor.systemGrayColor()
        elif not permissao:
            simbolo, texto = "exclamationmark.triangle", "Sem permissão de Acessibilidade"
            cor = NSColor.systemOrangeColor()
        elif r.movendo or time.time() - r.ultimo_manual >= espera:
            simbolo, texto = "cursorarrow.motionlines", "Mexendo o mouse por você"
            cor = NSColor.systemGreenColor()  # verde = funcionando
            self.mexendo_agora = True
        else:
            falta = max(0, int(espera - (time.time() - r.ultimo_manual)) + 1)
            simbolo, texto = "cursorarrow", f"Ativo — começa após {falta}s parado"
            cor = None  # cor normal da barra (preto/branco)
        if simbolo != getattr(self, "simbolo", None):
            self.simbolo = simbolo
            if simbolo in ("cursorarrow", "cursorarrow.motionlines"):  # ligado: o próprio Greenbeard
                img = glifo_greenbeard(movendo=simbolo == "cursorarrow.motionlines")
            else:
                img = icone(simbolo, texto)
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
            botao.setContentTintColor_(cor)
            botao.setToolTip_(f"{NOME} — {texto}")
            botao.setAccessibilityLabel_(f"{NOME}: {texto}")  # para o VoiceOver
        if r.ligado and self.cfg["desligar_em"] > time.time():
            texto += " · desliga às " + time.strftime("%H:%M", time.localtime(self.cfg["desligar_em"]))
        estado_menu = (texto, r.ligado, pausado)
        if estado_menu != getattr(self, "ultimo_estado_menu", None):
            self.ultimo_estado_menu = estado_menu
            self.status.setTitle_(texto)
            self.toggle.setTitle_("Desativar" if r.ligado else "Ativar")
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
            subprocess.run(["launchctl", "bootout", f"gui/{uid}/{ROTULO}"], capture_output=True)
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
                    f"{rotulo}: {formatar_duracao(seg)} · {movs} movimentos", None, "")
                it.setEnabled_(False)
                menu.addItem_(it)
            menu.addItem_(NSMenuItem.separatorItem())
            soma = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(f"7 dias: {formatar_duracao(total)}", None, "")
            soma.setEnabled_(False)
            menu.addItem_(soma)
            return
        if menu is not self.sub_excluidos:
            return
        menu.removeAllItems()
        frente = getattr(self, "nome_frente", None)
        if frente and frente not in self.cfg["apps_excluidos"]:
            it = self.novo_item(menu, f"Adicionar “{frente}” (app da frente)", "adicionarExcluido:", "plus.circle")
            it.setRepresentedObject_(frente)
        if self.cfg["apps_excluidos"]:
            menu.addItem_(NSMenuItem.separatorItem())
            for nome in self.cfg["apps_excluidos"]:
                it = self.novo_item(menu, nome, "removerExcluido:")
                it.setRepresentedObject_(nome)
                it.setState_(NSControlStateValueOn)
                it.setToolTip_("Clique para tirar da lista")
        if menu.numberOfItems() == 0:
            vazio = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Abra um app e volte aqui para adicioná-lo", None, "")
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


def ja_esta_rodando():
    """Só uma cópia do Greenbeard por vez (abrir de novo não cria um segundo ícone)."""
    global _trava
    ARQUIVO_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    _trava = open(ARQUIVO_CONFIG.parent / "mouse.lock", "w")
    try:
        fcntl.flock(_trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
        (ARQUIVO_CONFIG.parent / "mouse.pid").write_text(str(os.getpid()))
        return False
    except OSError:
        return True


if __name__ == "__main__":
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
