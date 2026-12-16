"""Amazon Music na web (music.amazon.com.br): a prova de que o site não mostra o compositor.

O site abre sem login. A faixa é achada pela busca de músicas, aberta dentro do álbum, e o print é o do
menu de ações da faixa ("..."): na web ele traz "Ver álbum", "Ver artista", "Compartilhar esta música" e
"Reproduzir músicas semelhantes", e não tem item de créditos.

O print tem de mostrar quem canta (pedido do dono, 30/10/2026: sem isso, a defesa pode dizer que não se sabe de
quem é a gravação). No álbum, o cantor fica só no cabeçalho, lá em cima, e some quando a faixa está mais abaixo.
Por isso, antes do print, a faixa é posta para tocar (como na Deezer): a barra do tocador, no pé da página, mostra o
título e o cantor, em qualquer posição do álbum. Sem login, o site toca uma prévia de 30 s, o bastante para o print.
A música tem proteção contra cópia: só toca no Google Chrome (ver `Navegador(toca_musica=True)`). Sem tocar, o print
sai mesmo assim e vira aviso no Resumo.

O aplicativo de desktop da Amazon Music é outra coisa: lá existe o item "Créditos", com os compositores.
Ele não é um site e só funciona com a conta logada, então não é coletado aqui.

Se um dia o menu da web passar a ter item de créditos, a leitura não inventa nada: registra que o item
existe e devolve erro, para alguém olhar, em vez de afirmar que há ou que não há crédito.
"""

import json
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import quote

from cantor.matching import normalizar

from . import captura
from . import disco

SITE = "https://music.amazon.com.br/"
PLATAFORMA = "AMAZON - SITE"
ITEM_DE_CREDITOS = ("credito", "credit")  # como o item apareceria no menu, sem acento
# Itens que provam que o menu aberto é o da faixa (e não outro menu da página).
ITENS_DA_FAIXA = ("ver album", "ver artista", "compartilhar esta musica", "view album", "view artist")

# A página é feita de componentes com árvore própria (shadow DOM): a varredura precisa entrar em cada um.
_TODOS = """() => { const anda = (raiz) => { let saida = []; for (const e of raiz.querySelectorAll('*')) {
  saida.push(e); if (e.shadowRoot) saida = saida.concat(anda(e.shadowRoot)); } return saida; }; return anda(document)"""
_LER_RESULTADOS = _TODOS + """.filter(e => /trackAsin=/.test((e.getAttribute && e.getAttribute('primary-href')) || ''))
  .map(e => ({titulo: e.getAttribute('primary-text') || '', interprete: e.getAttribute('secondary-text') || e.getAttribute('secondary-text-1') || '',
              endereco: e.getAttribute('primary-href') || ''})); }"""
_LER_MENU = _TODOS + """.filter(e => e.tagName.toLowerCase() === 'music-list-item')
  .map(e => e.getAttribute('primary-text') || (e.shadowRoot ? e.shadowRoot.textContent : e.textContent).trim()); }"""
# A página tem dois `music-detail-header`: o primeiro é só a moldura, sem texto; o do álbum é o que tem o cantor.
_LER_ALBUM = """() => { const topo = [...document.querySelectorAll('music-detail-header')].find(e => e.getAttribute('primary-text'));
  return {album: topo ? (topo.getAttribute('headline') || topo.getAttribute('primary-text') || '') : '',
          interprete: topo ? (topo.getAttribute('primary-text') || '') : '',
          detalhe: topo ? (topo.getAttribute('tertiary-text') || topo.getAttribute('secondary-text') || '') : '',
          faixas: [...document.querySelectorAll('music-text-row')].map(l => l.getAttribute('primary-href') || '')}; }"""
# Leva a linha da faixa para o meio da tela (longe da faixa "Ouça Grátis" e do tocador, no pé) e clica no tocar dela.
_TOCAR_A_FAIXA = """(faixa) => { const l = document.querySelector(`music-text-row[primary-href='/tracks/${faixa}']`);
  if (!l) return false; l.scrollIntoView({block: 'center'});
  const b = (l.shadowRoot || l).querySelector('[icon-name="play"]'); if (!b) return false; b.click(); return true; }"""
# A barra do tocador (pé da página): título e cantor da música carregada, o tempo (segundos) e se está tocando.
_TOCADOR = _TODOS.replace("return anda(document)", "const todos = anda(document)") + """;
  const info = todos.find(e => e.id === 'miniNPVTrackInfo');
  const baixo = todos.filter(e => { const b = e.getBoundingClientRect(); return b.height > 0 && b.top > innerHeight - 110; });
  const tempo = baixo.find(e => e.getAttribute && e.getAttribute('aria-valuemax'));
  return {titulo: info ? info.getAttribute('primary-text') || '' : '', cantor: info ? info.getAttribute('secondary-text') || '' : '',
          tempo: tempo ? Number(tempo.getAttribute('aria-valuenow')) : null, duracao: tempo ? Number(tempo.getAttribute('aria-valuemax')) : null,
          tocando: baixo.some(e => e.getAttribute && e.getAttribute('icon-name') === 'pause')}; }"""
ESPERA_PARA_TOCAR = 25  # segundos; a prévia toca 30

# --- o site novo (visto em 16/12/2026) ---------------------------------------------------------------------------
# A Amazon está trocando o site: em parte das aberturas do navegador vem uma versão nova, sem os componentes
# `music-*`. Nela a busca lista as músicas como links "/tracks/<faixa>?do=play" (sem o álbum); a página da faixa tem
# o link do álbum; a página do álbum lista as faixas como botões com o título (aria-label) e o número ("Faixa 9";
# com o mouse por cima, "Reproduzir faixa 9"; tocando, "Pausar faixa 9") e traz no fim a mesma linha "℗© 2001 Selo".
# A versão vem por sessão do navegador. Só a coleta por selo lê a versão nova (`AmazonWeb(layout_novo=True)`); a
# coleta de prints (menu da faixa) ainda não: nela a busca da versão nova não traz candidato.
_SITE_NOVO = "() => !document.querySelector('music-app')"
_LER_RESULTADOS_NOVO = """() => [...document.querySelectorAll('a[href*="/tracks/"]')].map(a => { let r = a;
  for (let i = 0; i < 6 && r.parentElement; i++) { r = r.parentElement; if (r.querySelector('a[href*="/artists/"]')) break; }
  return {titulo: (a.innerText || '').trim(), endereco: a.getAttribute('href') || '',
          interprete: [...r.querySelectorAll('a[href*="/artists/"]')].map(x => (x.innerText || '').trim()).filter(Boolean).join(', ')}; })"""
# O link do álbum na página da faixa (nas duas versões: a antiga guarda os links dentro de componentes).
_ALBUM_DA_FAIXA = _TODOS + """.map(e => e.getAttribute && (e.getAttribute('href') || e.getAttribute('primary-href') || ''))
  .find(h => h && /[/]albums[/][A-Z0-9]+/.test(h)) || ''; }"""
_NUMERO_DA_LINHA = r"""(e) => { const m = (e.getAttribute('aria-label') || '').match(/^(Faixa|Reproduzir faixa|Pausar faixa) (\d+)$/i);
  return m ? Number(m[2]) : 0; }"""
# Cabeçalho ("ÁLBUM", título, artista) e as linhas: [{numero, titulo}].
_LER_ALBUM_NOVO = """() => { const linhas = document.body.innerText.split(String.fromCharCode(10)).map(l => l.trim()).filter(Boolean);
  const i = linhas.findIndex(l => /^álbum$/i.test(l));
  const numero = """ + _NUMERO_DA_LINHA + """;
  const faixas = [...document.querySelectorAll('button[aria-label]')].map(b => {
    const n = [...b.querySelectorAll('[aria-label]')].map(numero).find(x => x);
    return n ? {numero: n, titulo: b.getAttribute('aria-label')} : null; }).filter(Boolean);
  return {album: i >= 0 ? linhas[i + 1] || '' : '', interprete: i >= 0 ? linhas[i + 2] || '' : '', faixas}; }"""
# Marca a linha da faixa N (para o Playwright achá-la) e a leva ao meio da tela.
_MARCAR_A_LINHA_NOVA = """(n) => { const numero = """ + _NUMERO_DA_LINHA + """;
  document.querySelectorAll('[data-quemcanta-linha]').forEach(e => e.removeAttribute('data-quemcanta-linha'));
  const b = [...document.querySelectorAll('button[aria-label]')].find(b => [...b.querySelectorAll('[aria-label]')].some(e => numero(e) === n));
  if (!b) return false; b.setAttribute('data-quemcanta-linha', '1'); b.scrollIntoView({block: 'center'}); return true; }"""
# Tocando: a linha da faixa N mostra "Pausar faixa N", e o tempo do áudio anda.
_TOCADOR_NOVO = """(n) => { const m = [...document.querySelectorAll('audio, video')].find(e => !e.paused) || document.querySelector('audio, video');
  return {tocando: !!document.querySelector('[aria-label="Pausar faixa ' + n + '"]') && !!m && !m.paused,
          tempo: m ? Math.round(m.currentTime * 10) / 10 : null}; }"""


@dataclass
class Candidato:
    album: str   # identificador do álbum
    faixa: str   # identificador da faixa
    titulo: str = ""
    interprete: str = ""

    @property
    def link(self):
        # Achada pela busca do site novo, a faixa vem sem o álbum: abre-se a página dela, que tem o link do álbum.
        return f"{SITE}albums/{self.album}?trackAsin={self.faixa}" if self.album else f"{SITE}tracks/{self.faixa}"


@dataclass
class Leitura:
    faixa: str
    link: str = ""
    coleta: str = "ok"  # "ok", "erro" ou "indisponivel"
    erro: str = ""
    titulo: str = ""
    interprete: str = ""
    album: str = ""
    cantor: str = ""  # o intérprete que o cabeçalho do álbum mostra
    com_o_cantor: bool = False  # o print mostra o tocador com esta música e o cantor; sem isso, é fotografada de novo
    tocador: dict = field(default_factory=dict)  # o que a barra do tocador mostrava quando a música começou a tocar
    menu: list[str] = field(default_factory=list)
    provas: list[str] = field(default_factory=list)
    lido_em: str = ""


def interpretar_resultados(itens) -> list[Candidato]:
    """Os resultados da busca de músicas: [{titulo, interprete, endereco}] -> candidatos, sem repetição."""
    import re

    candidatos, vistos = [], set()
    for item in itens or []:
        endereco = item.get("endereco", "")
        achado = re.search(r"/albums/([A-Z0-9]+)\?trackAsin=([A-Z0-9]+)", endereco)
        album, faixa = (achado[1], achado[2]) if achado else ("", "")
        if not achado and item.get("novo"):  # site novo: "/tracks/<faixa>?do=play", sem o álbum
            achado = re.search(r"/tracks/([A-Z0-9]+)", endereco)
            faixa = achado[1] if achado else ""
        if faixa and faixa not in vistos and (item.get("titulo") or "").strip():
            vistos.add(faixa)
            candidatos.append(Candidato(album, faixa, item["titulo"].strip(), (item.get("interprete") or "").strip()))
    return candidatos


def interpretar_menu(itens) -> str:
    """O que o menu da faixa mostra: "sem_creditos", "com_creditos" ou "invalido" (não é o menu da faixa)."""
    limpos = [normalizar(i) for i in itens or [] if str(i or "").strip()]
    if not any(any(sinal in item for sinal in ITENS_DA_FAIXA) for item in limpos):
        return "invalido"
    return "com_creditos" if any(any(sinal in item for sinal in ITEM_DE_CREDITOS) for item in limpos) else "sem_creditos"


class AmazonWeb:
    """Uso: `AmazonWeb(navegador, pasta)`; `buscar(consulta)` e `ler(candidato, obra)`."""

    def __init__(self, navegador, pasta, so_o_que_ja_foi_lido=False, layout_novo=False):
        self.nav, self.pasta = navegador, Path(pasta)
        self.cache = self.pasta / "leituras"
        self.so_o_que_ja_foi_lido = so_o_que_ja_foi_lido
        self.layout_novo = layout_novo  # lê também a versão nova do site (ver `_SITE_NOVO`)

    def buscar(self, consulta: str) -> list[Candidato]:
        arquivo = self.cache / "_buscas.json"
        guardadas = disco.ler_json(arquivo, {})
        if consulta in guardadas:
            return [Candidato(**c) for c in guardadas[consulta]]
        if self.so_o_que_ja_foi_lido:
            return []
        self.nav.ir(SITE + "search/" + quote(consulta) + "/songs")
        pagina = self.nav.pagina
        try:
            pagina.wait_for_selector("music-horizontal-item, a[href*='/tracks/']", timeout=15000)
            pagina.wait_for_timeout(1200)
        except Exception:  # busca sem resultado, ou a página pediu outra coisa
            self.nav.conferir(pagina.evaluate("document.body.innerText.slice(0, 1500)"))
        itens = pagina.evaluate(_LER_RESULTADOS)
        if self.layout_novo and pagina.evaluate(_SITE_NOVO):
            itens += [{**i, "novo": True} for i in pagina.evaluate(_LER_RESULTADOS_NOVO)]
        candidatos = interpretar_resultados(itens)
        if candidatos:  # busca vazia não fica guardada: pode ter sido a página que não carregou (ou a versão nova do site)
            guardadas[consulta] = [asdict(c) for c in candidatos]
            self.cache.mkdir(parents=True, exist_ok=True)
            disco.gravar_json(arquivo, guardadas)
        return candidatos

    def ler(self, cand: Candidato, obra: str) -> Leitura:
        """Abre a faixa dentro do álbum, abre o menu dela e tira o print. Leitura completa fica guardada."""
        arquivo = self.cache / f"{cand.faixa}.json"
        dados = disco.ler_json(arquivo)
        if isinstance(dados, dict):
            guardada = Leitura(**dados)
            # print sem tela inteira, ou sem a música tocando com o cantor (antes de 30/10/2026), é refeito
            if (captura.serve(self.pasta, guardada.provas) and guardada.com_o_cantor) or self.so_o_que_ja_foi_lido:
                return guardada
        leitura = Leitura(faixa=cand.faixa, link=cand.link, titulo=cand.titulo, interprete=cand.interprete,
                          lido_em=captura.agora().isoformat(timespec="seconds"))
        if self.so_o_que_ja_foi_lido:
            leitura.coleta, leitura.erro = "erro", "faixa ainda não lida: a coleta foi interrompida antes dela"
            return leitura
        from .navegador import Bloqueio

        try:
            self._ler(leitura, cand, obra)
        except (Bloqueio, captura.PaginaTraduzida):
            raise
        except Exception as e:  # timeout, elemento que sumiu: erro técnico, nunca "sem créditos"
            leitura.coleta, leitura.erro = "erro", f"{type(e).__name__}: {str(e).splitlines()[0][:160]}"
        if leitura.coleta == "ok":
            self.cache.mkdir(parents=True, exist_ok=True)
            disco.gravar_json(arquivo, asdict(leitura))
        return leitura

    def _ler(self, leitura: Leitura, cand: Candidato, obra: str):
        pagina = self.nav.pagina
        pagina.keyboard.press("Escape")  # fecha o menu da faixa anterior
        self.nav.ir(cand.link)
        try:
            pagina.wait_for_selector("music-text-row", timeout=25000)
        except Exception:
            self.nav.conferir(pagina.evaluate("document.body.innerText.slice(0, 1500)"))
            leitura.coleta, leitura.erro = "indisponivel", "o álbum não carregou as faixas"
            return
        pagina.wait_for_timeout(1500)
        album = pagina.evaluate(_LER_ALBUM)
        leitura.album, leitura.cantor = album["album"], album["interprete"]
        linha = pagina.locator(f"music-text-row[primary-href='/tracks/{cand.faixa}']")
        if not linha.count():
            leitura.coleta, leitura.erro = "indisponivel", "a faixa não aparece na lista do álbum"
            return
        exibido_na_linha = linha.first.get_attribute("primary-text") or ""
        if normalizar(exibido_na_linha) != normalizar(cand.titulo):
            leitura.coleta, leitura.erro = "erro", f'a linha da faixa mostra "{exibido_na_linha}", e não o título buscado'
            return
        leitura.tocador = self.tocar(cand, exibido_na_linha)
        if not leitura.tocador["tocando"]:
            pagina.keyboard.press("Escape")  # um aviso do site por cima da página não pode sair no print
            pagina.wait_for_timeout(500)
        linha.first.scroll_into_view_if_needed()
        pagina.wait_for_timeout(400)
        itens = None
        for _ in range(2):  # o primeiro clique às vezes pega o botão ainda carregando
            linha.first.hover()
            linha.first.locator("music-button[icon-name='more']").click()
            pagina.wait_for_timeout(1200)
            itens = [i for i in pagina.evaluate(_LER_MENU) if i]
            if interpretar_menu(itens) != "invalido":
                break
            pagina.keyboard.press("Escape")
        leitura.menu = itens or []
        resultado = interpretar_menu(itens)
        if resultado == "invalido":
            leitura.coleta, leitura.erro = "erro", "o menu de ações da faixa não abriu (ou abriu outro menu)"
            return
        if resultado == "com_creditos":
            leitura.coleta = "erro"
            leitura.erro = "o menu da faixa na web tem um item de créditos, que esta versão do app não sabe ler: conferir à mão"
            return
        no_print = pagina.evaluate(_TOCADOR)  # o tocador no instante do print
        leitura.com_o_cantor = bool(leitura.tocador["tocando"] and no_print["cantor"]
                                    and normalizar(no_print["titulo"]) == normalizar(exibido_na_linha))
        exibido = {"titulo": exibido_na_linha, "interprete": cand.interprete, "album": leitura.album, "cantor": leitura.cantor,
                   "itens_do_menu": itens, "tocador": leitura.tocador, "tocador_no_print": no_print,
                   "constatacao": "o menu da faixa na versão web da Amazon Music não tem item de créditos"}
        leitura.provas.append(captura.capturar(pagina, self.pasta, obra, cand.interprete, "amazon-site", exibido, "menu")["captura"])
        pagina.keyboard.press("Escape")

    def abrir_album(self, cand: Candidato) -> dict:
        """Abre o álbum da faixa, nas duas versões do site -> {novo, album, interprete, numero, faixas_do_album,
        link_do_album, motivo}. `numero` 0: a faixa não foi achada na lista do álbum (`motivo` diz por quê)."""
        nav, pagina = self.nav, self.nav.pagina
        album = cand.album
        if not album:  # achada no site novo: a página da faixa tem o link do álbum
            nav.ir(cand.link, pausa=(5, 8))
            try:
                pagina.wait_for_selector("a[href*='/albums/'], [primary-href*='/albums/']", state="attached", timeout=25000)
            except Exception:
                nav.conferir(pagina.evaluate("document.body.innerText.slice(0, 1500)"))
                raise RuntimeError("a página da música não mostrou o álbum")
            nav.conferir(pagina.evaluate("document.body.innerText.slice(0, 1500)"))
            achado = re.search(r"/albums/([A-Z0-9]+)", pagina.evaluate(_ALBUM_DA_FAIXA) or "")
            if not achado:
                raise RuntimeError("a página da música não mostrou o álbum")
            album = achado[1]
        link_do_album = f"{SITE}albums/{album}"
        nav.ir(f"{link_do_album}?trackAsin={cand.faixa}", pausa=(5, 8))
        try:
            pagina.wait_for_selector("music-text-row, [aria-label^='Faixa ']", state="attached", timeout=25000)
        except Exception:
            nav.conferir(pagina.evaluate("document.body.innerText.slice(0, 1500)"))
            raise RuntimeError("o álbum não carregou as faixas")
        pagina.wait_for_timeout(2000)
        nav.conferir(pagina.evaluate("document.body.innerText.slice(0, 1500)"))
        if not pagina.evaluate(_SITE_NOVO):
            lido = pagina.evaluate(_LER_ALBUM)
            faixas = lido["faixas"]
            numero = faixas.index(f"/tracks/{cand.faixa}") + 1 if f"/tracks/{cand.faixa}" in faixas else 0
            return {"novo": False, "album": lido["album"], "interprete": lido["interprete"], "numero": numero,
                    "faixas_do_album": len(faixas), "link_do_album": link_do_album,
                    "motivo": "" if numero else "a faixa não aparece na lista do álbum"}
        lido = pagina.evaluate(_LER_ALBUM_NOVO)
        # O site novo não põe o código da faixa nas linhas: a faixa é a linha com o mesmo título, e só vale se for uma.
        iguais = [l["numero"] for l in lido["faixas"] if normalizar(l["titulo"]) == normalizar(cand.titulo)]
        motivo = "" if len(iguais) == 1 else ("a faixa não aparece na lista do álbum" if not iguais
                                              else f"o álbum tem {len(iguais)} faixas com este título")
        return {"novo": True, "album": lido["album"], "interprete": lido["interprete"], "numero": iguais[0] if len(iguais) == 1 else 0,
                "faixas_do_album": len(lido["faixas"]), "link_do_album": link_do_album, "motivo": motivo}

    def linha_da_faixa(self, cand: Candidato, numero: int, novo: bool):
        """A linha da faixa na página do álbum (um locator do Playwright)."""
        pagina = self.nav.pagina
        if not novo:
            return pagina.locator(f"music-text-row[primary-href='/tracks/{cand.faixa}']").first
        pagina.evaluate(_MARCAR_A_LINHA_NOVA, numero)
        return pagina.locator("[data-quemcanta-linha]").first

    def tocar_no_site_novo(self, numero: int, titulo: str) -> dict:
        """Como `tocar`, na versão nova do site: põe o mouse na linha da faixa, clica no "Reproduzir faixa N" e espera
        a linha mostrar "Pausar faixa N" com o tempo do áudio andando."""
        if not getattr(self.nav, "chrome", False):
            return {"tocando": False, "motivo": "o Google Chrome não está instalado neste computador: só nele a música do site toca"}
        pagina = self.nav.pagina
        if not pagina.evaluate(_MARCAR_A_LINHA_NOVA, numero):
            return {"tocando": False, "motivo": "a linha da faixa não foi achada no álbum"}
        try:
            pagina.locator("[data-quemcanta-linha]").first.hover()
            pagina.wait_for_timeout(600)
            pagina.locator(f'[aria-label="Reproduzir faixa {numero}"]').first.click(timeout=5000)
        except Exception:
            return {"tocando": False, "motivo": "a linha da faixa não mostrou o botão de tocar"}
        limite, antes = time.monotonic() + ESPERA_PARA_TOCAR, None
        while True:
            pagina.wait_for_timeout(1500)
            agora = pagina.evaluate(_TOCADOR_NOVO, numero)
            if agora["tocando"] and antes is not None and agora["tempo"] not in (None, antes):
                return {**agora, "titulo": titulo, "tocando": True}
            antes = agora["tempo"] if agora["tocando"] else None
            if time.monotonic() >= limite:
                return {**agora, "titulo": titulo, "tocando": False, "esperado": titulo,
                        "motivo": f"a música não começou a tocar em {ESPERA_PARA_TOCAR} s"}

    def tocar(self, cand: Candidato, titulo: str) -> dict:
        """Clica no tocar da faixa e espera a barra do tocador mostrar ESTA música tocando, com o tempo andando.
        Devolve o que o tocador mostrava; sem tocar no tempo (ou sem o Google Chrome), "tocando" é False."""
        if not getattr(self.nav, "chrome", False):
            return {"tocando": False, "motivo": "o Google Chrome não está instalado neste computador: só nele a música do site toca"}
        pagina = self.nav.pagina
        if not pagina.evaluate(_TOCAR_A_FAIXA, cand.faixa):
            return {"tocando": False, "motivo": "a linha da faixa não mostrou o botão de tocar"}
        limite, antes = time.monotonic() + ESPERA_PARA_TOCAR, None
        while True:
            pagina.wait_for_timeout(1500)
            agora = pagina.evaluate(_TOCADOR)
            certa = bool(titulo) and normalizar(agora["titulo"]) == normalizar(titulo)
            if certa and agora["tocando"] and antes and agora["tempo"] not in (None, 0, antes["tempo"]):
                return {**agora, "tocando": True}
            antes = agora if certa else None
            if time.monotonic() >= limite:  # ">=": o relógio do Windows anda de ~15 ms em ~15 ms (com espera 0, ">" daria mais uma volta)
                return {**agora, "tocando": False, "esperado": titulo,
                        "motivo": f"a música não começou a tocar em {ESPERA_PARA_TOCAR} s"}
