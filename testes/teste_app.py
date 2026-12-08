"""
Teste automático do Greenbeard (roda sem mexer no cursor de verdade).
Uso: <python do venv> testes/teste_app.py codigo/greenbeard.py
Sai com código 0 se tudo passou.
"""
import importlib.util
import random
import sys
import tempfile
import time
import traceback
from pathlib import Path

falhas = []


def confere(cond, msg):
    print(("  ok   " if cond else "  FALHA ") + msg)
    if not cond:
        falhas.append(msg)


spec = importlib.util.spec_from_file_location("m", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

# Nada de mexer no Mac de verdade durante o teste
tmp = Path(tempfile.mkdtemp())
m.ARQUIVO_CONFIG = tmp / "config.json"
m.ARQUIVO_LOG = tmp / "Greenbeard.log"
m.AGENTE = tmp / "agente.plist"
m.ARQUIVO_ESTATISTICAS = tmp / "estatisticas.json"
m.ROTULO = "teste.mouse.inexistente"
movs = []
pos = [700.0, 500.0]
m.mover_para = lambda x, y: (movs.append((x, y)), pos.__setitem__(0, x), pos.__setitem__(1, y))
m.posicao_mouse = lambda: (pos[0], pos[1])
m.tem_permissao = lambda: True
m.tela_bloqueada = lambda: False
m.segundos_sem_teclado_ou_clique = lambda: 999
m.Quartz.CGRequestPostEventAccess = lambda: None
for extra in ("botao_pressionado", "tela_dormindo"):
    if hasattr(m, extra):
        setattr(m, extra, lambda: False)

print("Robô")
m.Robo.iniciar_thread = lambda self: setattr(self, "thread", type("T", (), {"is_alive": lambda s: True})())
uniform = random.uniform
m.random.uniform = lambda a, b: uniform(a, b) if b < 5 else 0.01  # sem a pausa longa entre movimentos
for chave_extra in ({}, {"discreto": True}, {"intensidade": "minima"}, {"intensidade": "ampla"}):
    movs.clear()
    pos[:] = [700.0, 500.0]
    cfg = {**m.PADRAO, **chave_extra}
    r = m.Robo(cfg)
    r.ultimo_manual = 0
    r.passo()
    confere(len(movs) >= 8, f"{chave_extra or 'padrão'}: fez um movimento ({len(movs)} passos)")
    tx, ty, tw, th = m.tela_do_cursor(700, 500)
    confere(all(tx + 59 <= x <= tx + tw - 59 and ty + 59 <= y <= ty + th - 59 for x, y in movs), "ficou longe das bordas")
    confere(r.movendo is False, "terminou o movimento")
m.random.uniform = uniform

r = m.Robo(dict(m.PADRAO))
r.ultimo_manual = 0
pos[:] = [900.0, 600.0]
confere(r.usuario_ativo(), "percebe quando você mexe o mouse")
r2 = m.Robo(dict(m.PADRAO))
r2.ultimo_manual = 0
m.segundos_sem_teclado_ou_clique = lambda: 1
confere(r2.usuario_ativo(), "percebe quando você digita/clica")
m.segundos_sem_teclado_ou_clique = lambda: 999

print("Config")
m.ARQUIVO_CONFIG.write_text("{lixo")
cfg = m.carregar_config()
confere(cfg["ligado"] is True and cfg["inatividade"] == 5, "config corrompida volta ao padrão")
m.ARQUIVO_CONFIG.write_text('{"inatividade": "abc", "ligado": "sim"}')
cfg = m.carregar_config()
confere(cfg["inatividade"] == 5 and cfg["ligado"] is True, "config com valor errado é corrigida")
m.ARQUIVO_CONFIG.write_text('[1, 2]')
confere(m.carregar_config()["ligado"] is True, "config que não é dicionário volta ao padrão")

print("Menu e ícone")
from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
from Foundation import NSTimer
from PyObjCTools import AppHelper

m.ARQUIVO_CONFIG.write_text("{}")
resultado = {}


def finalizar():
    import os
    if getattr(d, "caffeinate", None) is not None:
        d.caffeinate.terminate()
    confere("erro" not in resultado, "menu e ícone sem erro" + ("\n" + resultado.get("erro", "") if "erro" in resultado else ""))
    confere(resultado.get("imagem"), "ícone aparece")
    confere(bool(resultado.get("status")), f"linha de status: {resultado.get('status')!r}")
    confere(resultado.get("acoes_ok"), "todos os itens do menu funcionam")
    confere(resultado.get("desligou_sozinho"), "desliga sozinho quando o tempo acaba")
    confere(resultado.get("contagem") in (" 15m", " 16m") and resultado.get("contagem_depois") == "",
            f"contagem da pausa ao lado do ícone ({resultado.get('contagem')!r} → {resultado.get('contagem_depois')!r})")
    sem = resultado.get("semana") or []
    confere(len(sem) == 8 and sem[0].startswith("Hoje") and sem[-1].startswith("7 dias"), f"resumo da semana: {sem[:2]}…{sem[-1:]}")
    confere(resultado.get("protetor"), "não mexe com o protetor de tela ligado")
    confere(resultado.get("excluido_para"), "não mexe com app excluído na frente")
    confere(resultado.get("excluido_lista") == (1, 1, []), f"adiciona e remove app da lista {resultado.get('excluido_lista')}")
    confere("Mexendo" in (resultado.get("mexendo") or ""), f"estado mexendo: {resultado.get('mexendo')!r}")
    confere(resultado.get("halo"), "círculo verde aparece enquanto mexe")
    confere(resultado.get("glifo"), "ícone do Greenbeard verde (pintado) na barra enquanto mexe")
    confere(resultado.get("sem_tinta") and resultado.get("verde_pintado"), "ícone sem tinta no botão; verde pintado na imagem (visível na barra escura)")
    confere(resultado.get("clique"), "clicar no ícone abre o painel (pelo macOS, sem travar)")
    confere(resultado.get("painel") == (30, True, True, 0, True, True, True, True), f"painel: {resultado.get('painel')}")
    confere(resultado.get("desligado"), "desligado: ícone clarinho e template, sem tinta")
    confere(resultado.get("atualizacao") == (True, True, 3), f"procurar atualizações: {resultado.get('atualizacao')}")
    ing = resultado.get("ingles") or ("?", ["?"])
    confere(ing[0] == "en" and not ing[1], f"interface toda em inglês quando escolhido (sobrou: {ing[1][:8]})")
    if "halo_tamanho" in resultado:
        a, b = resultado["halo_tamanho"]
        confere(a == b, f"círculo com o tamanho escolhido ({a} = {b})")
    for nome, func in EXTRAS:
        try:
            func()
        except Exception:
            confere(False, nome + "\n" + traceback.format_exc())
    print("itens:", resultado.get("itens"))
    print("\nRESULTADO:", "TUDO OK" if not falhas else f"{len(falhas)} FALHA(S)", flush=True)
    os._exit(1 if falhas else 0)


EXTRAS = []  # testes extras de cada rodada: (nome, função)


def teste_estatisticas():
    e = m.Estatisticas()
    e.somar(movimentos=3, segundos=125)
    e.salvar()
    e2 = m.Estatisticas()
    confere(e2.hoje()["movimentos"] == 3, "estatísticas salvas e lidas de volta")
    confere("2 min" in e2.texto(), f"texto das estatísticas: {e2.texto()!r}")


EXTRAS.append(("estatísticas", teste_estatisticas))


def teste_seletores():
    """Toda ação de botão/menu do App precisa existir como seletor Objective-C (senão o app trava no clique)."""
    import re
    fonte = Path(sys.argv[1]).read_text()
    acoes = set(re.findall(r'"([A-Za-z]+:)"', fonte)) - {"terminate:"}  # terminate: é do próprio macOS
    faltando = sorted(a for a in acoes if not m.App.instancesRespondToSelector_(a.encode()))
    confere(not faltando, f"todas as {len(acoes)} ações existem para o macOS chamar (faltando: {faltando})")


EXTRAS.append(("seletores", teste_seletores))


def teste_ajudante():
    """Com o ajudante do sistema, atualizar só deixa um pedido na pasta (sem senha) e espera a versão mudar."""
    import tempfile
    pasta = Path(tempfile.mkdtemp())
    plist = pasta / "ajudante.plist"
    plist.write_text("x")
    antigos = (m.PEDIDOS, m.PLIST_AJUDANTE, m.versao_instalada, m.time.sleep, m.subprocess.run)
    chamou_osascript = []
    try:
        m.PEDIDOS, m.PLIST_AJUDANTE = pasta, plist
        m.versao_instalada = lambda: "99.0" if any(pasta.glob("pedido-*")) else m.VERSAO
        m.time.sleep = lambda s: None
        m.subprocess.run = lambda *a, **k: chamou_osascript.append(a)
        ok = m.rodar_atualizador()
        confere(ok and any(pasta.glob("pedido-*")) and not chamou_osascript,
                "atualizar usa o ajudante, sem pedir senha")
    finally:
        m.PEDIDOS, m.PLIST_AJUDANTE, m.versao_instalada, m.time.sleep, m.subprocess.run = antigos


def teste_arquivos_estragados():
    """Config e estatísticas editadas à mão ou corrompidas não derrubam o app."""
    cfg = m.validar_config({"inatividade": float("inf"), "tamanho_halo": 10 ** 9, "desligar_em": float("nan"),
                            "apps_excluidos": "x", "ligado": "sim"})
    confere(cfg["inatividade"] == m.PADRAO["inatividade"] and cfg["tamanho_halo"] == m.PADRAO["tamanho_halo"]
            and cfg["desligar_em"] == 0 and cfg["apps_excluidos"] == [] and cfg["ligado"] is True,
            "config com valores absurdos volta ao padrão")
    import tempfile
    antigo = m.ARQUIVO_ESTATISTICAS
    try:
        f = Path(tempfile.mkdtemp()) / "e.json"
        f.write_text('{"2026-01-01": [1], "2026-01-02": {"movimentos": "abc"}, "2026-01-03": {"movimentos": 3, "segundos": 9}}')
        m.ARQUIVO_ESTATISTICAS = f
        e = m.Estatisticas()
        e.ultimos_dias(7)
        e.somar(1, 1)
        confere(list(e.dias.get("2026-01-03", {}).values()) == [3, 9.0] and "2026-01-01" not in e.dias,
                "estatísticas corrompidas não derrubam o app")
    finally:
        m.ARQUIVO_ESTATISTICAS = antigo


def teste_release():
    """Só aceita atualização com pacote E assinatura do repositório oficial, e versão bem formada."""
    base = f"https://github.com/{m.REPOSITORIO}/releases/download/v9.9/"
    boa = {"tag_name": "v9.9", "html_url": f"https://github.com/{m.REPOSITORIO}/releases/tag/v9.9",
           "assets": [{"name": "greenbeard-9.9.tar.gz", "browser_download_url": base + "greenbeard-9.9.tar.gz"},
                      {"name": "greenbeard-9.9.tar.gz.sig", "browser_download_url": base + "greenbeard-9.9.tar.gz.sig"}]}
    confere((m.ler_release(boa) or {}).get("versao") == "9.9", "aceita release assinada do repositório oficial")
    sem_sig = dict(boa, assets=boa["assets"][:1])
    confere(m.ler_release(sem_sig) is None, "recusa release sem assinatura")
    outro = dict(boa, assets=[dict(a, browser_download_url=a["browser_download_url"].replace(m.REPOSITORIO, "x/y"))
                              for a in boa["assets"]])
    confere(m.ler_release(outro) is None, "recusa pacote de outro repositório")
    confere(m.ler_release(dict(boa, tag_name="v9.9; rm -rf /")) is None, "recusa versão com texto estranho")
    confere(m.ler_release({"lixo": 1}) is None and m.ler_release(None) is None, "resposta quebrada não derruba o app")


EXTRAS.append(("release", teste_release))
EXTRAS.append(("ajudante", teste_ajudante))
EXTRAS.append(("arquivos", teste_arquivos_estragados))


def teste_icones_barra():
    """Os PNGs oficiais da barra carregam como template 18×18 com versão Retina."""
    from pathlib import Path
    m.PASTA_BARRA = Path(__file__).resolve().parent.parent / "icone" / "barra"
    m._cache_glifo.clear()
    for movendo in (False, True):
        img = m.glifo_greenbeard(movendo)
        larguras = sorted(r.pixelsWide() for r in img.representations())
        confere(img.isTemplate() and larguras == [18, 36] and tuple(img.size()) == (18, 18),
                f"ícone da barra {'mexendo' if movendo else 'parado'} vem da arte oficial ({larguras})")


EXTRAS.append(("ícones da barra", teste_icones_barra))


def teste_horario():
    import time as t
    seg_10h = t.mktime((2026, 12, 7, 10, 0, 0, 0, 0, -1))   # segunda 10h
    sab_10h = t.mktime((2026, 12, 5, 10, 0, 0, 0, 0, -1))   # sábado 10h
    seg_19h = t.mktime((2026, 12, 7, 19, 0, 0, 0, 0, -1))
    cfg = {**m.PADRAO, "horario": "uteis_8_18"}
    confere(m.dentro_do_horario(cfg, seg_10h), "dia útil 10h está no horário")
    confere(not m.dentro_do_horario(cfg, sab_10h), "sábado fica fora do horário")
    confere(not m.dentro_do_horario(cfg, seg_19h), "19h fica fora do horário 8h-18h")
    confere(m.proximo_inicio(cfg, sab_10h) == "seg 08:00", f"volta seg 08:00 ({m.proximo_inicio(cfg, sab_10h)})")
    confere(m.dentro_do_horario(m.PADRAO, sab_10h), "'Sempre' funciona no sábado")


EXTRAS.append(("horário", teste_horario))


def teste_bateria():
    na, pct = m.ler_bateria()
    confere(isinstance(pct, int) and 0 <= pct <= 100, f"lê a bateria ({'bateria' if na else 'tomada'}, {pct}%)")
    r = m.Robo(dict(m.PADRAO))
    r.bateria = (True, 15)
    confere(r.bateria_baixa() and not r.pode_mexer(), "bateria 15% fora da tomada: descansa")
    r.bateria = (False, 15)
    confere(not r.bateria_baixa(), "na tomada continua funcionando")


EXTRAS.append(("bateria", teste_bateria))


def teste_nao_viaja():
    """100 movimentos seguidos: o cursor tem que ficar perto de onde começou."""
    import random as rnd
    pos[:] = [700.0, 500.0]
    r = m.Robo(dict(m.PADRAO))
    r.ultimo_manual = 0
    r.ancora = (700.0, 500.0)
    original = m.random.uniform
    m.random.uniform = lambda a, b: original(a, b) if b < 1.6 else 0.0
    m.time.sleep, dormir = (lambda s: None), m.time.sleep
    try:
        mais_longe = 0
        for _ in range(100):
            r.passo()
            mais_longe = max(mais_longe, ((pos[0] - 700) ** 2 + (pos[1] - 500) ** 2) ** 0.5)
    finally:
        m.random.uniform = original
        m.time.sleep = dormir
    confere(mais_longe < 260, f"em 100 movimentos ficou perto de onde começou (máx {mais_longe:.0f}px)")


EXTRAS.append(("não viaja pela tela", teste_nao_viaja))


def teste_bordas():
    """Cursor deixado nos cantos/bordas: o robô nunca leva para fora nem para os cantos."""
    tx, ty, tw, th = m.tela_do_cursor(700, 500)
    original = m.random.uniform
    m.random.uniform = lambda a, b: original(a, b) if b < 1.6 else 0.0
    m.time.sleep, dormir = (lambda s: None), m.time.sleep
    pior = 0
    try:
        for inicio in [(tx + 1, ty + 1), (tx + tw - 1, ty + th - 1), (tx + 1, ty + th / 2), (tx + tw / 2, ty + 2)]:
            for _ in range(20):
                pos[:] = list(inicio)
                r = m.Robo(dict(m.PADRAO, intensidade="ampla"))
                r.ultimo_manual = 0
                r.passo()
                x, y = pos
                dentro = tx + 59 <= x <= tx + tw - 59 and ty + 59 <= y <= ty + th - 59
                pior += 0 if dentro else 1
    finally:
        m.random.uniform = original
        m.time.sleep = dormir
    confere(pior == 0, f"saindo das bordas/cantos o destino fica dentro da área segura ({pior} fora)")


EXTRAS.append(("bordas", teste_bordas))


class Teste(m.App):
    def testar_(self, _):
        try:
            self.atualizar_(None)
            resultado["status"] = self.status.title()
            resultado["imagem"] = self.item.button().image() is not None
            itens = [i for i in self.menu.itemArray()]
            resultado["itens"] = [i.title() for i in itens if not i.isHidden() and i.title()]
            # aciona todos os itens clicáveis do menu (e submenus) duas vezes, para voltar ao estado original
            def todos(menu):
                for i in menu.itemArray():
                    if i.submenu() is not None:
                        yield from todos(i.submenu())
                    elif i.action() and i.target() is self:
                        yield i
            for i in list(todos(self.menu)):
                nome = i.action()
                if nome in ("abrirPermissao:", "abrirLog:", "abrirPasta:", "escolherIdioma:", "procurarAtualizacoes:"):
                    continue
                getattr(self, nome.replace(":", "_"))(i)
                self.atualizar_(None)
                self.seguirCursor_(None)
            resultado["acoes_ok"] = True
            self.menuNeedsUpdate_(self.sub_semana)
            resultado["semana"] = [i.title() for i in self.sub_semana.itemArray() if i.title()]
            self.protetorLigou_(None)
            resultado["protetor"] = self.robo.bloqueada and not self.robo.pode_mexer()
            self.protetorDesligou_(None)
            self.robo.bloqueada = False
            self.robo.ligado = True
            self.definir_pausa(time.time() + 15 * 60)
            resultado["contagem"] = self.item.button().title()
            self.definir_pausa(0)
            resultado["contagem_depois"] = self.item.button().title()
            # lista de apps excluídos
            self.nome_frente = "AppTeste"
            self.menuNeedsUpdate_(self.sub_excluidos)
            add = [i for i in self.sub_excluidos.itemArray() if i.action() == "adicionarExcluido:"]
            add and self.adicionarExcluido_(add[0])
            self.robo.ligado = True
            self.cfg["desligar_em"] = 0
            m.NSWorkspace.sharedWorkspace().frontmostApplication  # existe
            self.robo.app_excluido = "AppTeste"
            resultado["excluido_para"] = not self.robo.pode_mexer()
            rem = [i for i in self.sub_excluidos.itemArray() if i.action() == "removerExcluido:"]
            rem and self.removerExcluido_(rem[0])
            resultado["excluido_lista"] = (len(add), len(rem), list(self.cfg["apps_excluidos"]))
            self.robo.app_excluido = None
            # desligar sozinho: prazo vencido desliga
            self.robo.ligado = True
            self.cfg["desligar_em"] = int(time.time()) - 1
            self.atualizar_(None)
            resultado["desligou_sozinho"] = (self.robo.ligado is False and self.cfg["desligar_em"] == 0)
            # estado "mexendo": ícone verde e círculo
            self.robo.ligado = True
            self.robo.pausado_ate = 0
            self.cfg["halo"] = True
            self.robo.ultimo_manual = 0
            self.atualizar_(None)
            self.seguirCursor_(None)
            resultado["mexendo"] = self.status.title()
            resultado["glifo"] = self.item.button().image() is not None and not self.item.button().image().isTemplate()
            resultado["halo"] = bool(self.halo.isVisible())
            resultado["halo_tamanho"] = (self.halo.frame().size.width, self.cfg["tamanho_halo"])
            # ícone visível no macOS 26: nada de tinta no botão (some na barra escura)
            resultado["sem_tinta"] = self.item.button().contentTintColor() is None
            resultado["verde_pintado"] = not self.item.button().image().isTemplate()
            # clique de verdade no ícone, pelo caminho do macOS (seletor), abre o painel
            from AppKit import NSApplication as _NSApp
            enviado = _NSApp.sharedApplication().sendAction_to_from_("cliqueBarra:", self, self.item.button())
            resultado["clique"] = bool(enviado) and getattr(self, "popover", None) is not None and self.popover.isShown()
            self.p_slider.setIntegerValue_(2)
            self.sliderTempo_(self.p_slider)
            p_tempo = self.cfg["inatividade"]
            self.p_pausa_seg.setSelectedSegment_(0)
            self.pausaPainel_(self.p_pausa_seg)
            p_pausa = self.robo.pausado() and "Pausado" in self.p_pausa_txt.stringValue()
            self.retomar_(None)
            self.p_desligar_seg.setSelectedSegment_(0)
            self.desligarPainel_(self.p_desligar_seg)
            p_desl = self.cfg["desligar_em"] > time.time() and "Desliga às" in self.p_desligar_txt.stringValue()
            self.p_desligar_seg.setSelectedSegment_(4)
            self.desligarPainel_(self.p_desligar_seg)
            self.p_intensidade.setSelectedSegment_(1)
            self.intensidadePainel_(self.p_intensidade)
            p_int = self.cfg["intensidade"] == "leve"
            sw = self.p_chaves["halo"]
            sw.setState_(0)
            self.opcaoPainel_(sw)
            p_halo = self.cfg["halo"] is False
            sw.setState_(1)
            self.opcaoPainel_(sw)
            resultado["painel"] = (p_tempo, p_pausa, p_desl, self.cfg["desligar_em"], p_int, p_halo,
                                   bool(self.p_presenca.stringValue()), self.popover.contentSize().height > 300)
            self.popover.close()
            # desligado: ícone apagado pelo próprio macOS (visível), sem tinta
            self.robo.ligado = False
            self.atualizar_(None)
            img = self.item.button().image()
            resultado["desligado"] = img.isTemplate() and self.item.button().contentTintColor() is None
            # atualizações (sem internet: busca e alerta simulados)
            alertas = []
            self.alerta = lambda titulo, texto, botoes: (alertas.append(titulo), 1)[1]  # escolhe "Depois"
            self.resultado_da_busca({"versao": "99.0", "notas": "", "pacote": "x"}, True)
            nova = self.versao_nova is not None and "99.0" in self.item_atualizar.title()
            self.resultado_da_busca({"versao": m.VERSAO, "notas": "", "pacote": "x"}, True)
            self.resultado_da_busca(None, True)
            resultado["atualizacao"] = (nova, self.versao_nova is None, len(alertas))
            # inglês: monta outro app com idioma "en" e procura texto em português na interface
            m.ARQUIVO_CONFIG.write_text('{"idioma": "en"}')
            outro = Teste.alloc().init()
            outro.applicationDidFinishLaunching_(None)
            outro.robo.ligado = False
            outro.atualizar_(None)
            outro.montar_painel()
            outro.atualizar_painel(True)
            textos = []
            def menus(mn):
                for i in mn.itemArray():
                    textos.append(i.title())
                    if i.submenu() is not None:
                        menus(i.submenu())
            outro.menuNeedsUpdate_(outro.sub_semana)
            menus(outro.menu)
            def vistas(v):
                if hasattr(v, "stringValue") and v.isKindOfClass_(m.NSTextField):
                    textos.append(v.stringValue())
                if v.isKindOfClass_(m.NSSegmentedControl):
                    textos.extend(v.labelForSegment_(i) for i in range(v.segmentCount()))
                if v.isKindOfClass_(m.NSButton):
                    textos.append(v.title())
                for sub in v.subviews():
                    vistas(sub)
            vistas(outro.popover.contentViewController().view())
            import re as _re
            pt = [x for x in textos if x and _re.search(r"[ãõçáéíóúêâ]| de | do | da |Hoje|Ajustes|Pausar|Desligar", x)
                  and "Português" not in x]
            resultado["ingles"] = (m.IDIOMA, pt)
            m.IDIOMA = "pt"
        except Exception:
            resultado["erro"] = traceback.format_exc()
        finalizar()


app = NSApplication.sharedApplication()
app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
d = Teste.alloc().init()
app.setDelegate_(d)
NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(1.5, d, "testar:", None, False)
AppHelper.runEventLoop()
