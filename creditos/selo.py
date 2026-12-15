"""Coleta por selo: as músicas de um artista que as plataformas creditam a um selo (gravadora).

Pedido do escritório em 15/12/2026, para a ação contra uma gravadora que pôs o repertório de um artista nas
plataformas: levantar, música por música, onde a plataforma mostra o selo ("(C) 2000 Selo", "℗ 2000 Selo",
"Fontes: Selo"), com o print de cada uma, e montar a planilha (o relatório de fonogramas), o quadro de álbuns da
petição, a lista e as provas de cada plataforma.

Não usa o relatório do ECAD: entram o nome do artista, o nome do selo e, se houver, a discografia que o cliente
informou (só para conferir).

Onde cada plataforma mostra o selo, e o print que prova (o mesmo padrão das outras coletas, uma prova por música):
- Deezer: no rodapé da página do álbum ("(C)" e "(P)"); a página e o painel de créditos da música não mostram. O
  print é a página do álbum com a música tocando (o tocador, embaixo, mostra a música e o artista) e o rodapé à
  vista, contornado. Logado na conta, como os outros prints da Deezer. A Deezer é também a lista-mestra: dá o ISRC,
  o UPC, o ano e a posição de cada faixa, pela página do álbum.
- Apple Music: no rodapé do álbum ("℗ 2000 Selo"). O print é a página do álbum aberta na música (a Apple a destaca),
  com a prévia dela tocando e o rodapé contornado. A loja dos Estados Unidos também é consultada: há álbum que só
  existe lá.
- Spotify: na janela "Créditos" de cada música, seção "Fontes". O print é a janela, como na coleta de prints.

Regras de sempre: o selo só é afirmado com a tela lida (o print tem de mostrar o selo); erro, bloqueio ou dúvida
viram "verificar manualmente"; ao ser bloqueado, a fila daquela plataforma para e o que foi lido fica.
"""

import io
import json
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

from cantor.matching import nomes_parecidos, normalizar

from . import captura, disco

DO_SELO = "do selo"
OUTRO_TITULAR = "outro titular"
VERIFICAR = "verificar manualmente"

DEEZER, APPLE, SPOTIFY = "DEEZER", "APPLE MUSIC", "SPOTIFY"
PLATAFORMAS = {"deezer": DEEZER, "apple": APPLE, "spotify": SPOTIFY}
ORDEM = [DEEZER, APPLE, SPOTIFY]  # a da numeração das provas (a mesma da petição: Dz, Ap, Sp)
SIGLAS = {DEEZER: "Dz", APPLE: "Ap", SPOTIFY: "Sp"}
NOMES = {DEEZER: "Deezer", APPLE: "Apple Music", SPOTIFY: "Spotify"}
PASTAS = {DEEZER: "deezer", APPLE: "apple-music", SPOTIFY: "spotify"}

BUSCAS_POR_TITULO = 100  # faixas olhadas na busca "artista + título" da Deezer (acha as coletâneas)
RODADAS_DE_BUSCA = 3  # a busca por título é repetida com os títulos que as coletâneas novas trouxerem
SPOTIFY_POR_TITULO = 4  # versões abertas no Spotify por título (álbum original, coletâneas, ao vivo)
LOJAS_DA_APPLE = ("br", "us")
ITUNES = "https://itunes.apple.com/"


class Parada(Exception):
    """A fila de uma plataforma parou (bloqueio, página traduzida, falta de login): o motivo vai para os avisos."""


@dataclass
class Pedido:
    artista: str
    selos: list[str]
    registrante: str = ""  # o código do registrante no ISRC (as 5 primeiras letras, "BRXYZ"), opcional
    discografia: list[dict] = field(default_factory=list)  # [{"titulo", "anos": [int]}], informada pelo cliente


@dataclass
class Fonograma:
    """Uma música do artista em uma plataforma (uma gravação: um link)."""
    plataforma: str
    titulo: str
    interprete: str = ""
    album: str = ""
    artista_do_album: str = ""
    ano: str = ""
    numero: int = 0
    disco: int = 1
    faixas_do_album: int = 0
    upc: str = ""
    isrc: str = ""
    credito: str = ""  # o que a plataforma exibe como titular: "(C) 2000 Selo / (P) 2000 Selo", "Fontes: ..."
    situacao: str = VERIFICAR
    motivo: str = ""
    link: str = ""
    link_do_album: str = ""
    loja: str = ""  # Apple Music: "br" ou "us"
    provas: list[str] = field(default_factory=list)
    prova: int = 0  # o número da prova (global, na ordem Deezer, Apple, Spotify); 0 = sem print

    @property
    def sigla(self) -> str:
        return f"{SIGLAS[self.plataforma]} {self.prova:02d}" if self.prova else ""

    @property
    def coletanea(self) -> bool:
        return bool(self.artista_do_album) and not do_artista(self.artista_do_album, self.interprete)


@dataclass
class Coleta:
    pedido: Pedido
    fonogramas: list[Fonograma] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    paradas: dict = field(default_factory=dict)  # plataforma -> motivo
    feitas: list[str] = field(default_factory=list)  # plataformas que terminaram


# --- regras ------------------------------------------------------------------

def dividir_selos(texto: str) -> list[str]:
    """"Selo; Selo Discos, Selo RS" -> ["Selo", "Selo Discos", "Selo RS"]"""
    return [s.strip() for s in re.split(r"[;\n]", str(texto or "")) if s.strip()]


def contem_selo(texto: str, selos) -> bool:
    """O texto exibido traz um dos nomes do selo, como palavra inteira ("(C) 1997 SELO" sim; "SELOS" não)."""
    limpo = f" {normalizar(texto)} "
    return any(f" {normalizar(s)} " in limpo for s in selos if normalizar(s))


def isrc_do_registrante(isrc: str, registrante: str) -> bool:
    codigo = re.sub(r"[^A-Z0-9]", "", str(registrante or "").upper())
    return bool(codigo) and re.sub(r"[^A-Z0-9]", "", str(isrc or "").upper()).startswith(codigo)


def do_artista(exibido: str, artista: str) -> bool:
    """O intérprete exibido é o artista (ou um dos artistas, em "Artista e Fulano", "Artista feat. Fulano")."""
    from .classificador import mesmo_artista, partes_do_interprete

    return any(mesmo_artista(parte, artista) for parte in partes_do_interprete(exibido)) or mesmo_artista(exibido, artista)


def situacao_pelo_credito(credito: str, pedido: Pedido) -> tuple[str, str]:
    if contem_selo(credito, pedido.selos):
        return DO_SELO, ""
    if normalizar(credito):
        return OUTRO_TITULAR, ""
    return VERIFICAR, "a plataforma não mostra titular para esta música"


def titulo_base(titulo: str) -> str:
    from .classificador import _titulo_base

    return _titulo_base(titulo)


def ano_de(data: str) -> str:
    achado = re.search(r"(19|20)\d\d", str(data or ""))
    return achado.group(0) if achado else ""


def ler_discografia(conteudo: bytes) -> list[dict]:
    """A discografia informada pelo cliente (Word): uma linha por disco, com o ano entre parênteses
    ("* Título do Disco (1998)", "Ao Vivo (gravado em Tal Lugar, 2001)", "Outro (2005 / 2006)").
    Linha sem ano não é disco (título da lista, observação)."""
    from docx import Document

    itens = []
    for paragrafo in Document(io.BytesIO(conteudo)).paragraphs:
        linha = paragrafo.text.strip().lstrip("*•-– ").strip()
        anos = [int(a) for a in re.findall(r"\b(19\d\d|20\d\d)\b", linha)]
        if not linha or not anos:
            continue
        titulo = re.sub(r"\s*\([^)]*\)\s*", " ", linha)
        titulo = re.sub(r"\b(CD|DVD)\b\.?", "", titulo).strip(" .-")
        itens.append({"titulo": titulo, "anos": anos, "linha": linha})
    return itens


def parecidos(a: str, b: str) -> bool:
    a, b = normalizar(a), normalizar(b)
    return bool(a and b) and (a == b or a in b or b in a or SequenceMatcher(None, a, b).ratio() >= 0.8)


def conferir_discografia(pedido: Pedido, fonogramas) -> list[str]:
    """O que vale a petição saber: disco informado que nenhuma plataforma mostrou com o selo, e álbum com o selo que
    não está na discografia informada (coletânea, relançamento). A ligação é pelo título; só o ano igual vira "talvez"."""
    if not pedido.discografia:
        return []
    albuns = {}
    for f in fonogramas:
        if f.situacao == DO_SELO:
            albuns.setdefault(normalizar(f.album), {"album": f.album, "ano": f.ano, "plataformas": set()})["plataformas"].add(NOMES[f.plataforma])
    avisos, ligados = [], set()
    for disco_ in pedido.discografia:
        iguais = [a for k, a in albuns.items() if parecidos(disco_["titulo"], a["album"])]
        if iguais:
            ligados.update(normalizar(a["album"]) for a in iguais)
            continue
        do_ano = [a["album"] for a in albuns.values() if a["ano"] and int(a["ano"]) in disco_["anos"]]
        avisos.append(f'Discografia: "{disco_["linha"]}" não aparece com o selo em nenhuma plataforma'
                      + (f' pelo título; do mesmo ano, com o selo: {", ".join(sorted(set(do_ano)))} (conferir se é o mesmo disco)' if do_ano else ""))
    for k, a in sorted(albuns.items(), key=lambda kv: (kv[1]["ano"], kv[0])):
        if k not in ligados:
            avisos.append(f'Álbum com o selo fora da discografia informada: "{a["album"]}" ({a["ano"] or "sem ano"}; '
                          f'{", ".join(sorted(a["plataformas"]))})')
    return avisos


# --- Deezer: a lista-mestra ------------------------------------------------------

def descobrir_na_deezer(deezer, pedido: Pedido, avisar, series_extras=()) -> tuple[list, list[str]]:
    """Os álbuns da Deezer com música do artista: a discografia do artista, a busca pelo nome dele e a busca
    "artista + título" de cada música achada, e depois as coletâneas (ver abaixo). `series_extras`: nomes de séries
    de coletânea achadas em outra plataforma, procuradas também aqui. Devolve ([Album lido], avisos)."""
    avisos, ids, lidos = [], {}, {}
    try:
        artistas = deezer.artistas(pedido.artista)
    except Exception as e:
        raise Parada(f"a Deezer não respondeu à busca do artista ({e})") from e
    if not artistas:
        avisos.append(f'a Deezer não tem artista com o nome "{pedido.artista}"')
    for artista in artistas:
        avisar(f"Deezer: discografia de {artista['nome']}")
        try:
            for album_id in deezer.albuns_do_artista(artista["id"]):
                ids.setdefault(album_id, "discografia")
        except Exception as e:
            avisos.append(f"não foi possível listar a discografia de {artista['nome']} na Deezer: {e}")

    def da_busca(consulta, maximo):
        try:
            return [f for f in deezer.buscar_faixas(consulta, maximo=maximo) if do_artista(f["interprete"], pedido.artista)]
        except Exception as e:
            avisos.append(f'busca "{consulta}" na Deezer falhou: {e}')
            return []

    avisar(f"Deezer: busca por {pedido.artista}")
    for faixa in da_busca(pedido.artista, 1000):
        ids.setdefault(faixa["album_id"], "busca pelo artista")
    buscados = set()
    for rodada in range(RODADAS_DE_BUSCA):
        novos = [i for i in ids if i not in lidos]
        for n, album_id in enumerate(novos, start=1):
            avisar(f"Deezer: lendo álbum {len(lidos) + 1}/{len(ids)}")
            lidos[album_id] = deezer.album(album_id)
        titulos = {titulo_base(f.titulo): f.titulo for a in lidos.values() if not a.erro for f in a.faixas
                   if do_artista(f.interprete, pedido.artista)}
        pendentes = [t for b, t in titulos.items() if b not in buscados]
        if not pendentes:
            break
        for n, titulo in enumerate(pendentes, start=1):
            buscados.add(titulo_base(titulo))
            avisar(f"Deezer: busca por título {n}/{len(pendentes)}")
            for faixa in da_busca(f"{pedido.artista} {titulo}", BUSCAS_POR_TITULO):
                if titulo_base(faixa["titulo"]) == titulo_base(titulo):
                    ids.setdefault(faixa["album_id"], f"busca por título ({titulo})")
        if all(i in lidos for i in ids):
            break
    for album_id in [i for i in ids if i not in lidos]:
        avisar(f"Deezer: lendo álbum {len(lidos) + 1}/{len(ids)}")
        lidos[album_id] = deezer.album(album_id)
    # As coletâneas, por dois caminhos, repetidos enquanto acharem álbum novo:
    # 1. cada gravação do artista com o selo (ou com o ISRC do registrante) é procurada nos outros álbuns em que
    #    aparece: a busca da Deezer quase nunca devolve a faixa da coletânea, e a página da música lista todos;
    # 2. cada coletânea achada é uma série ("Série Tal, Vol. 12"): os outros volumes são procurados pelo nome dela.
    procuradas, series = set(), set()
    for rodada in range(RODADAS_DE_BUSCA + 2):
        do_selo = [(a, f) for a in lidos.values() if not a.erro for f in a.faixas if do_artista(f.interprete, pedido.artista)
                   and (contem_selo(f"{a.copyright} {a.produtor}", pedido.selos) or isrc_do_registrante(f.isrc, pedido.registrante))]
        gravacoes = [f for _, f in do_selo if (f.isrc or f.id) not in procuradas]
        gravacoes = list({f.isrc or f.id: f for f in gravacoes}.values())
        for n, faixa in enumerate(gravacoes, start=1):
            procuradas.add(faixa.isrc or faixa.id)
            avisar(f"Deezer: procurando coletâneas {n}/{len(gravacoes)}")
            try:
                for album_id in deezer.albuns_da_gravacao(faixa.id):
                    ids.setdefault(album_id, f"mesma gravação de {faixa.titulo}")
            except Exception as e:
                avisos.append(f'Deezer: não foi possível ver em que outros álbuns está "{faixa.titulo}" ({e})')
        novas_series = ({serie(a.titulo) for a, _ in do_selo if not do_artista(a.artista, pedido.artista)}
                        | {serie(n) for n in series_extras}) - series - {""}
        for n, nome in enumerate(sorted(novas_series), start=1):
            series.add(nome)
            avisar(f"Deezer: procurando volumes {n}/{len(novas_series)}")
            try:
                for album in deezer.buscar_albuns(nome):
                    if serie(album["titulo"]) == nome:
                        ids.setdefault(album["id"], f"outro volume de {nome}")
            except Exception as e:
                avisos.append(f'Deezer: a busca dos volumes de "{nome}" falhou ({e})')
        novos = [i for i in ids if i not in lidos]
        if not novos:
            break
        for n, album_id in enumerate(novos, start=1):
            avisar(f"Deezer: lendo coletânea {n}/{len(novos)}")
            lidos[album_id] = deezer.album(album_id)
    # Endereço antigo que a Deezer redireciona para outro álbum já lido: é o mesmo álbum, não um erro de leitura.
    for album_id, album in list(lidos.items()):
        outro = re.search(r"devolveu o álbum (\d+)", album.erro or "")
        if outro and outro.group(1) in lidos:
            del lidos[album_id]
    return list(lidos.values()), avisos


def serie(titulo: str) -> str:
    """O nome da série de uma coletânea, sem o volume: "Série Tal, Vol. 12" e "Série Tal - Vol. 3" -> "serie tal"."""
    return normalizar(re.split(r"[,\-–]?\s*\b(?:vol(?:ume)?\.?|v\.)\s*\w+", str(titulo or ""), maxsplit=1, flags=re.I)[0])


def fonogramas_da_deezer(albuns, pedido: Pedido) -> tuple[list[Fonograma], list[str]]:
    from .deezer import PAGINA_DO_ALBUM

    fonogramas, avisos, vistos = [], [], set()
    for album in albuns:
        if album.erro:
            avisos.append(f"Deezer: o álbum {PAGINA_DO_ALBUM.format(album.id)} não pôde ser lido ({album.erro}); confira à mão")
            continue
        credito = " / ".join(x for x in (album.copyright, album.produtor) if x)
        situacao, motivo = situacao_pelo_credito(credito, pedido)
        for faixa in album.faixas:
            if faixa.link in vistos or not do_artista(faixa.interprete, pedido.artista):
                continue
            vistos.add(faixa.link)
            f = Fonograma(DEEZER, faixa.titulo, faixa.interprete, album.titulo, album.artista, ano_de(album.lancamento),
                          faixa.numero, faixa.disco, album.faixas_declaradas, album.upc, faixa.isrc, credito, situacao, motivo,
                          faixa.link, PAGINA_DO_ALBUM.format(album.id))
            if situacao != DO_SELO and isrc_do_registrante(faixa.isrc, pedido.registrante):
                f.motivo = "o ISRC é do registrante do selo, mas a página não mostra o selo"
            fonogramas.append(f)
        if album.aviso:
            avisos.append(f'Deezer: álbum "{album.titulo}": {album.aviso}')
    return fonogramas, avisos


# --- Apple Music (API do iTunes) ------------------------------------------------

class Itunes:
    """A API pública do iTunes: álbuns (com a linha de copyright) e as músicas de cada um. Guarda o que leu."""

    def __init__(self, cache, intervalo=3.0, sessao=None):
        import requests

        self.cache = Path(cache)
        self.intervalo, self.sessao = intervalo, sessao or requests.Session()
        self._ultima = 0.0
        self.guardado = disco.ler_json(self.cache / "_itunes.json", {})

    def _get(self, caminho, parametros):
        chave = caminho + "?" + "&".join(f"{k}={v}" for k, v in sorted(parametros.items()))
        if chave in self.guardado:
            return self.guardado[chave]
        erro = ""
        for tentativa in range(4):
            falta = self.intervalo * (1 + tentativa * 2) - (time.monotonic() - self._ultima)
            if falta > 0:
                time.sleep(falta)
            self._ultima = time.monotonic()
            try:
                resposta = self.sessao.get(ITUNES + caminho, params=parametros, timeout=30)
            except Exception as e:
                erro = type(e).__name__
                continue
            if resposta.status_code in (403, 429, 500, 502, 503):
                erro = f"HTTP {resposta.status_code}"
                continue
            resposta.raise_for_status()
            dados = resposta.json().get("results", [])
            self.guardado[chave] = dados
            disco.gravar_json(self.cache / "_itunes.json", self.guardado)
            return dados
        raise RuntimeError(f"a API do iTunes não respondeu ({erro})")

    def albuns(self, termo, loja):
        return [r for r in self._get("search", {"term": termo, "entity": "album", "country": loja, "limit": 200})
                if r.get("wrapperType") == "collection"]

    def musicas(self, termo, loja):
        return [r for r in self._get("search", {"term": termo, "entity": "song", "country": loja, "limit": 50})
                if r.get("wrapperType") == "track"]

    def album(self, colecao, loja) -> tuple[dict | None, list[dict]]:
        """(o álbum, com a linha de copyright, e as músicas dele): uma consulta só."""
        resultados = self._get("lookup", {"id": colecao, "entity": "song", "country": loja})
        album = next((r for r in resultados if r.get("wrapperType") == "collection"), None)
        return album, [r for r in resultados if r.get("wrapperType") == "track"]


def fonogramas_da_apple(itunes, pedido: Pedido, titulos, avisar) -> tuple[list[Fonograma], list[str]]:
    """Os álbuns do artista nas lojas do Brasil e dos Estados Unidos e, para cada título que a Deezer achou, a busca
    da música (acha as coletâneas). Álbum que existe nas duas lojas vale o do Brasil."""
    avisos, colecoes = [], {}  # id -> (dados do álbum, loja)
    for loja in LOJAS_DA_APPLE:
        avisar(f"Apple Music: buscando álbuns ({loja.upper()})")
        try:
            for a in itunes.albuns(pedido.artista, loja):
                if do_artista(a.get("artistName", ""), pedido.artista):
                    colecoes.setdefault(a["collectionId"], (a, loja))
        except Exception as e:
            avisos.append(f"Apple Music: a busca de álbuns na loja {loja.upper()} falhou ({e})")
    titulos = list(dict.fromkeys(titulos))
    for n, titulo in enumerate(titulos, start=1):
        avisar(f"Apple Music: buscando {n}/{len(titulos)}")
        try:
            for m in itunes.musicas(f"{pedido.artista} {titulo}", "br"):
                if do_artista(m.get("artistName", ""), pedido.artista) and titulo_base(m.get("trackName")) == titulo_base(titulo):
                    colecoes.setdefault(m["collectionId"], ({**m, "wrapperType": "collection"}, "br"))
        except Exception as e:
            avisos.append(f'Apple Music: a busca de "{titulo}" falhou ({e})')
    fonogramas, vistos, titulos_br = [], set(), {}
    ordem = sorted(colecoes.items(), key=lambda kv: LOJAS_DA_APPLE.index(kv[1][1]))
    for n, (colecao, (album, loja)) in enumerate(ordem, start=1):
        avisar(f"Apple Music: lendo álbum {n}/{len(ordem)}")
        try:
            dados, faixas = itunes.album(colecao, loja)
        except Exception as e:
            avisos.append(f'Apple Music: o álbum "{album.get("collectionName")}" ({loja.upper()}) não pôde ser lido ({e}); confira à mão')
            continue
        dados = dados or album
        chave_do_album = (normalizar(dados.get("collectionName")), ano_de(dados.get("releaseDate")))
        if loja != "br" and chave_do_album in titulos_br:
            continue  # o mesmo álbum já veio da loja do Brasil
        titulos_br.setdefault(chave_do_album, loja)
        credito = dados.get("copyright") or ""
        situacao, motivo = situacao_pelo_credito(credito, pedido)
        for faixa in faixas:
            link = re.sub(r"[?&]uo=\d+", "", faixa.get("trackViewUrl", ""))
            if not link or link in vistos or not do_artista(faixa.get("artistName", ""), pedido.artista):
                continue
            vistos.add(link)
            fonogramas.append(Fonograma(
                APPLE, faixa.get("trackName", ""), faixa.get("artistName", ""), dados.get("collectionName", ""),
                dados.get("artistName", ""), ano_de(dados.get("releaseDate")), int(faixa.get("trackNumber") or 0),
                int(faixa.get("discNumber") or 1), int(dados.get("trackCount") or 0), "", "", credito, situacao, motivo,
                link, re.sub(r"[?&]uo=\d+", "", dados.get("collectionViewUrl", "")), loja))
    return fonogramas, avisos


# --- Spotify ---------------------------------------------------------------------

def fonogramas_do_spotify(spotify, pedido: Pedido, titulos, avisar, fonogramas=None) -> list[Fonograma]:
    """Para cada título que a Deezer achou: busca "título artista" e abre a janela de créditos das versões do artista
    (até SPOTIFY_POR_TITULO). A leitura do Spotify já tira o print da janela. `fonogramas`: a lista em que cada
    leitura entra assim que termina (se a coleta parar no meio, o que foi lido fica nela)."""
    from .pipeline import _consulta_enxuta

    fonogramas, vistos = ([] if fonogramas is None else fonogramas), set()
    titulos = list(dict.fromkeys(titulos))
    fila = []
    for n, titulo in enumerate(titulos, start=1):
        avisar(f"Spotify: buscando {n}/{len(titulos)}")
        consulta = f"{titulo} {pedido.artista}"
        achados = []
        for q in dict.fromkeys((consulta, _consulta_enxuta(consulta))):
            achados += spotify.buscar(q)
        abertos = 0
        for cand in achados:
            if cand.faixa in vistos or titulo_base(cand.titulo) != titulo_base(titulo) or not do_artista(cand.interprete, pedido.artista):
                continue
            vistos.add(cand.faixa)
            if abertos < SPOTIFY_POR_TITULO:
                abertos += 1
                fila.append((cand, titulo))
    for n, (cand, titulo) in enumerate(fila, start=1):
        avisar(f"Spotify: lendo faixa {n}/{len(fila)}")
        leitura = spotify.ler(cand, titulo)
        f = Fonograma(SPOTIFY, leitura.titulo or cand.titulo, cand.interprete, cand.album, link=leitura.link)
        if leitura.coleta != "ok":
            f.situacao, f.motivo = VERIFICAR, leitura.erro or "a janela de créditos não pôde ser lida"
        else:
            f.credito = f"Fontes: {leitura.fornecedor}" if leitura.fornecedor else ""
            f.situacao, f.motivo = situacao_pelo_credito(leitura.fornecedor, pedido)
            f.provas = list(leitura.provas)
        fonogramas.append(f)
    return fonogramas


# --- prints ----------------------------------------------------------------------

_CONTORNAR = """(e) => { e.style.outline = '3px solid #d00000'; e.style.outlineOffset = '2px'; }"""


def _prints_guardados(pasta) -> dict:
    return disco.ler_json(Path(pasta) / "_prints_do_selo.json", {})


def _guardar_print(pasta, link, provas, indisponivel=False):
    guardados = _prints_guardados(pasta)
    guardados[link] = provas
    if indisponivel:
        guardados[f"indisponivel:{link}"] = True
    else:
        guardados.pop(f"indisponivel:{link}", None)
    disco.gravar_json(Path(pasta) / "_prints_do_selo.json", guardados)


INDISPONIVEL = ("a plataforma mostra a música no álbum do selo, mas sem o botão de tocar (\"não disponível no seu país\" "
                "ou fora do catálogo): ver o print e decidir se entra")


def _tocar_e_esperar(navegador, ler_o_tocador, titulo, espera=90) -> dict:
    """Espera o tocador mostrar ESTA música tocando, com o tempo andando. Sem isso no prazo, devolve tocando=False:
    o print sai mesmo assim (a prova do selo não depende da música tocar), com o aviso."""
    pagina, limite, antes = navegador.pagina, time.monotonic() + espera, None
    while True:
        pagina.wait_for_timeout(1500)
        agora = pagina.evaluate(ler_o_tocador)
        certa = titulo_base(agora.get("titulo")) == titulo_base(titulo)
        if certa and agora.get("tocando") and antes and agora.get("tempo") not in ("", "00:00", "0:00", antes.get("tempo")):
            return {**agora, "tocando": True}
        antes = agora if certa else None
        if time.monotonic() > limite:
            return {**agora, "tocando": False, "esperado": titulo}


_TOCADOR_DA_DEEZER = """() => {
  const texto = (id) => document.querySelector(`[data-testid="${id}"]`)?.textContent.trim() || '';
  return {titulo: texto('item_title'), artista: texto('item_subtitle'), tempo: texto('elapsed_time'),
          tocando: !!document.querySelector('[data-testid="play_button_pause"]')};
}"""


def print_na_deezer(navegador, f: Fonograma, pasta, pedido: Pedido) -> list[str]:
    """A página do álbum com a música tocando e o rodapé "(C)/(P)" contornado. Devolve o nome do print."""
    pagina = navegador.pagina
    navegador.ir(f.link_do_album, pausa=(4, 7))
    pagina.wait_for_selector('[role="row"]', timeout=30000)
    pagina.wait_for_timeout(2500)
    navegador.clicar_se_houver('[data-testid="gdpr-btn-refuse-all"]')
    navegador.conferir(pagina.evaluate("document.body.innerText.slice(0, 1500)"))
    # A lista é redesenhada ao rolar (só as linhas à vista existem): a linha é achada pelo número que a página mostra
    # ("18. Título"), e não pela posição, que muda a cada rolagem.
    linha = pagina.locator('[role="row"]').filter(
        has=pagina.locator('[data-testid="title"]', has_text=re.compile(rf"^\s*{f.numero}\.\s")))
    for _ in range(15):  # a lista carrega aos poucos: rola até a linha da música aparecer
        if linha.count():
            break
        pagina.mouse.wheel(0, 500)
        pagina.wait_for_timeout(700)
    if not linha.count():
        raise RuntimeError(f"a linha {f.numero} não apareceu na página do álbum")
    linha = linha.first
    if titulo_base(f.titulo).split()[0] not in normalizar(linha.inner_text()):
        raise RuntimeError(f'a linha {f.numero} do álbum não é "{f.titulo}"')
    linha.scroll_into_view_if_needed()
    pagina.wait_for_timeout(500)
    linha.hover()
    pagina.wait_for_timeout(500)
    tocar = linha.locator('button[aria-label^="Tocar"], button[aria-label^="Play"]')
    if tocar.count():
        tocar.first.click()
        tocador = _tocar_e_esperar(navegador, _TOCADOR_DA_DEEZER, f.titulo)
        # Sem login, a Deezer cobre a página com "Quer ouvir a faixa completa?" (a prévia continua tocando)
        navegador.clicar_se_houver('.chakra-modal__close-btn')
    else:  # a música está na página do álbum, mas a Deezer não oferece tocá-la (visto em 15/12/2026)
        tocador = {"tocando": False, "indisponivel": True}
        pagina.mouse.move(5, 5)  # tira o balão "não está disponível", que cobriria o rodapé
    rodape = pagina.locator(".catalog-legal-notice").first
    rodape.scroll_into_view_if_needed()
    pagina.wait_for_timeout(500)
    na_tela = rodape.inner_text().strip()
    if not contem_selo(na_tela, pedido.selos):
        raise RuntimeError(f'o rodapé do álbum mostra "{na_tela}", sem o selo')
    rodape.evaluate(_CONTORNAR)
    linha.evaluate(_CONTORNAR)
    exibido = {"titulo": f.titulo, "interprete": f.interprete, "album": f.album, "credito_na_tela": na_tela, "tocador": tocador,
               "constatacao": f'rodapé da página do álbum: "{na_tela}"; o tocador mostra a música'}
    return [captura.capturar(pagina, pasta, f.titulo, f.interprete, "deezer", exibido, "selo")["captura"]], tocador


# O tocador da Apple não mostra o tempo sem login: "tocando" é a barra animada do tocador (classe "playing") com o
# botão de pausa à vista (visto em 15/12/2026).
_TOCADOR_DA_APPLE = """() => {
  const lcd = document.querySelector('[data-testid="player-lcd"]');
  const texto = lcd ? lcd.innerText.split(String.fromCharCode(10)).map(l => l.trim()).filter(Boolean) : [];
  const barras = document.querySelector('[data-testid="playback-bars"]');
  const pausa = document.querySelector('.playback-play__pause');
  const visivel = pausa && pausa.getBoundingClientRect().width > 0 && getComputedStyle(pausa).display !== 'none';
  return {titulo: texto[0] || '', artista: texto[1] || '', tempo: String(Date.now()),
          tocando: !!(barras && barras.classList.contains('playing') && visivel)};
}"""


def print_na_apple(navegador, f: Fonograma, pasta, pedido: Pedido):
    """A página do álbum aberta na música, com a prévia dela tocando e o rodapé "℗" contornado."""
    pagina = navegador.pagina
    navegador.ir(f.link, pausa=(4, 7))
    pagina.wait_for_selector('[data-testid="track-list-item"]', timeout=30000)
    pagina.wait_for_timeout(2500)
    navegador.conferir(pagina.evaluate("document.body.innerText.slice(0, 1500)"))
    linhas = pagina.locator('[data-testid="track-list-item"]')
    linha = None
    for i in range(linhas.count()):
        candidata = linhas.nth(i)
        numero = candidata.locator('[data-testid="track-number"]').first
        rotulo = normalizar(candidata.get_attribute("aria-label") or "")
        if (numero.count() and numero.inner_text().strip() == str(f.numero)) or rotulo == normalizar(f.titulo):
            if normalizar(f.titulo) == rotulo or titulo_base(f.titulo) == titulo_base(rotulo):
                linha = candidata
                break
    if linha is None:
        raise RuntimeError(f'a música "{f.titulo}" não apareceu na página do álbum')
    linha.scroll_into_view_if_needed()
    linha.hover()
    pagina.wait_for_timeout(400)
    linha.locator('[data-testid="play-button"]').first.click()
    tocador = _tocar_e_esperar(navegador, _TOCADOR_DA_APPLE, f.titulo, espera=40)
    rodape = pagina.locator('[data-testid="tracklist-footer-description"]').first
    rodape.scroll_into_view_if_needed()
    pagina.wait_for_timeout(500)
    na_tela = rodape.inner_text().strip()
    if not contem_selo(na_tela, pedido.selos):
        raise RuntimeError(f'o rodapé do álbum mostra "{na_tela}", sem o selo')
    rodape.evaluate(_CONTORNAR)
    linha.evaluate(_CONTORNAR)
    exibido = {"titulo": f.titulo, "interprete": f.interprete, "album": f.album, "loja": f.loja, "credito_na_tela": na_tela,
               "tocador": tocador, "constatacao": f'rodapé da página do álbum: "{na_tela}"; a música destacada e tocando'}
    return [captura.capturar(pagina, pasta, f.titulo, f.interprete, "apple-music", exibido, "selo")["captura"]], tocador


def tirar_prints(fonogramas, navegador, pasta, pedido: Pedido, fotografar, avisar, nome, coleta: Coleta) -> None:
    """Um print por música do selo ainda sem print. Bloqueio, página traduzida, falta de login ou perfil em uso
    param a fila da plataforma; outro erro tira só aquela música (ela fica "verificar manualmente")."""
    from .deezer import SemLogin
    from .navegador import Bloqueio, PerfilEmUso

    guardados = _prints_guardados(pasta)
    fila = []
    for f in fonogramas:
        if f.situacao != DO_SELO:
            continue
        if guardados.get(f.link) and captura.serve(pasta, guardados[f.link]):
            f.provas = list(guardados[f.link])
            if guardados.get(f"indisponivel:{f.link}"):
                f.situacao, f.motivo = VERIFICAR, INDISPONIVEL
        else:
            fila.append(f)
    for n, f in enumerate(fila, start=1):
        avisar(f"{nome}: print {n}/{len(fila)}")
        try:
            f.provas, tocador = fotografar(navegador, f, pasta, pedido)
            _guardar_print(pasta, f.link, f.provas, bool(tocador.get("indisponivel")))
            if tocador.get("indisponivel"):
                # Nunca afirmar sem ter visto: a música está no álbum do selo, mas não toca aqui. Não vira prova sozinha.
                f.situacao, f.motivo = VERIFICAR, INDISPONIVEL
            elif not tocador.get("tocando"):
                coleta.avisos.append(f'{nome}: "{f.titulo}" ({f.album}): a música não começou a tocar a tempo; o print saiu com o tocador parado')
        except (Bloqueio, captura.PaginaTraduzida, SemLogin, PerfilEmUso) as e:
            coleta.paradas[f.plataforma] = f"{type(e).__name__}: {e}"
            coleta.avisos.append(f"{nome}: os prints pararam em \"{f.titulo}\" ({e}); as músicas restantes ficam sem print")
            return
        except Exception as e:
            f.situacao, f.motivo = VERIFICAR, f"o print não pôde ser tirado ({type(e).__name__}: {str(e).splitlines()[0][:120]})"


# --- o fluxo --------------------------------------------------------------------

def numerar(fonogramas) -> None:
    """Numera as provas na ordem da petição: Deezer, Apple Music, Spotify; em cada uma, os álbuns do artista por ano,
    depois as coletâneas, e as músicas na ordem do álbum."""
    n = 0
    for f in fonogramas:
        f.prova = 0
    for f in sorted([f for f in fonogramas if f.situacao == DO_SELO and f.provas], key=chave_de_ordem):
        n += 1
        f.prova = n


def chave_de_ordem(f: Fonograma):
    return (ORDEM.index(f.plataforma), f.coletanea, f.ano or "9999", normalizar(f.album), f.loja, f.disco, f.numero or 999, normalizar(f.titulo))


def estimar_minutos(plataformas) -> int:
    """Uma ordem de grandeza, para um artista com ~15 álbuns e ~150 músicas."""
    minutos = {"deezer": 25, "apple": 25, "spotify": 60}
    return sum(minutos.get(p, 0) for p in plataformas)


def executar(pedido: Pedido, pasta, plataformas=("deezer", "apple", "spotify"), ao_avancar=None, mostrar_navegador=True,
             tela_inteira=False, exigir_login_na_deezer=True) -> Coleta:
    """Do artista e do selo às músicas de cada plataforma, com os prints. `pasta`: a pasta do caso.

    Parada no meio (o botão de parar ou um erro): a exceção sai com `coletas_parciais`, a coleta como estava."""
    from .navegador import Navegador

    pasta = Path(pasta)
    avisar = ao_avancar or (lambda texto: None)
    coleta = Coleta(pedido)
    captura.TELA_INTEIRA, antes = bool(tela_inteira), captura.TELA_INTEIRA
    try:
        _executar(coleta, pasta, set(plataformas), avisar, mostrar_navegador or tela_inteira, exigir_login_na_deezer)
    except BaseException as e:
        coleta.avisos.append("A coleta parou antes do fim: este resultado é PARCIAL.")
        numerar(coleta.fonogramas)
        try:
            e.coletas_parciais = coleta
        except (AttributeError, TypeError):
            pass
        raise
    finally:
        captura.TELA_INTEIRA = antes
    return coleta


def _executar(coleta, pasta, pedidas, avisar, mostrar_navegador, exigir_login_na_deezer):
    from .deezer import Deezer, conferir_login
    from .navegador import Navegador
    from .pipeline import perfil_da_deezer

    pedido = coleta.pedido
    deezer = Deezer(cache=pasta / "deezer" / "leituras")
    albuns, avisos = descobrir_na_deezer(deezer, pedido, avisar)
    da_deezer, mais = fonogramas_da_deezer(albuns, pedido)
    coleta.avisos += avisos + mais
    # O que as outras plataformas procuram: cada título que a Deezer mostra com o selo, uma vez (a API do iTunes aceita
    # poucas consultas por minuto, e o Spotify abre uma página por versão).
    titulos = list({titulo_base(f.titulo): f.titulo for f in sorted(da_deezer, key=chave_de_ordem) if f.situacao == DO_SELO}.values())
    if not da_deezer:
        coleta.avisos.append("A Deezer não trouxe nenhuma música do artista: as outras plataformas não têm por onde buscar.")
    if "deezer" in pedidas:
        coleta.fonogramas += da_deezer
    if "apple" in pedidas and titulos:
        da_apple, avisos = fonogramas_da_apple(Itunes(pasta / "apple-music" / "leituras"), pedido, titulos, avisar)
        coleta.fonogramas += da_apple
        coleta.avisos += avisos
        # As séries de coletânea que a Apple achou e a Deezer não: procuradas na Deezer pelo nome (o que já foi lido
        # está guardado, e a segunda passada só lê o que for novo).
        series_da_apple = {f.album for f in da_apple if f.coletanea and f.situacao == DO_SELO}
        if "deezer" in pedidas and {serie(n) for n in series_da_apple} - {serie(f.album) for f in da_deezer}:
            albuns, avisos = descobrir_na_deezer(deezer, pedido, avisar, series_da_apple)
            novos, _ = fonogramas_da_deezer(albuns, pedido)
            coleta.fonogramas = [f for f in coleta.fonogramas if f.plataforma != DEEZER] + novos
            da_deezer = novos
    com_tela = ("spotify" in pedidas and titulos) or ("apple" in pedidas and any(f.plataforma == APPLE for f in coleta.fonogramas))
    if com_tela:
        with Navegador(visivel=True, ao_avancar=avisar, escondido=not mostrar_navegador) as nav:
            if "spotify" in pedidas and titulos:
                from .navegador import Bloqueio
                from .spotify import Spotify

                try:
                    fonogramas_do_spotify(Spotify(nav, pasta / "spotify"), pedido, titulos, avisar, coleta.fonogramas)
                    coleta.feitas.append(SPOTIFY)
                except (Bloqueio, captura.PaginaTraduzida) as e:
                    coleta.paradas[SPOTIFY] = str(e)
                    coleta.avisos.append(f"Spotify: a coleta parou ({e}); o que foi lido até ali fica")
            if "apple" in pedidas:
                tirar_prints([f for f in coleta.fonogramas if f.plataforma == APPLE], nav, pasta / "apple-music", pedido,
                             print_na_apple, avisar, "Apple Music", coleta)
                coleta.feitas.append(APPLE)
    if "deezer" in pedidas and any(f.situacao == DO_SELO for f in da_deezer):
        with Navegador(visivel=True, ao_avancar=avisar, escondido=not mostrar_navegador,
                       perfil=perfil_da_deezer(pasta) if exigir_login_na_deezer else None) as nav_da_deezer:
            def fotografar(nav, f, pasta_, pedido_):
                if exigir_login_na_deezer:
                    conferir_login(nav)
                return print_na_deezer(nav, f, pasta_, pedido_)
            tirar_prints(da_deezer, nav_da_deezer, pasta / "deezer", pedido, fotografar, avisar, "Deezer", coleta)
        coleta.feitas.append(DEEZER)
    numerar(coleta.fonogramas)
    coleta.avisos += conferir_discografia(pedido, coleta.fonogramas)
    sem_print = [f for f in coleta.fonogramas if f.situacao == DO_SELO and not f.provas]
    if sem_print:
        coleta.avisos.append(f"{len(sem_print)} músicas com o selo ficaram sem print (ver a aba Gravações): não entram nas provas "
                             "nem no quadro; rode de novo para tentar só elas")


# --- saídas ----------------------------------------------------------------------

def faixas_por_numero(numeros) -> str:
    """[1, 2, 3, 7, 9, 10] -> "01–03, 07, 09–10" (as provas de um álbum costumam ser seguidas)."""
    numeros, partes = sorted(set(numeros)), []
    for n in numeros:
        if partes and n == partes[-1][1] + 1:
            partes[-1][1] = n
        else:
            partes.append([n, n])
    return ", ".join(f"{a:02d}" if a == b else f"{a:02d}–{b:02d}" for a, b in partes)


def albuns_do_quadro(fonogramas) -> tuple[list[dict], list[dict]]:
    """(álbuns do artista, coletâneas): uma linha por álbum com o selo e print, juntando as plataformas pelo título.
    Ano, faixas e UPC vêm da Deezer, quando ela tem o álbum; senão, da Apple Music."""
    grupos = {}
    for f in sorted([f for f in fonogramas if f.situacao == DO_SELO and f.prova], key=chave_de_ordem):
        chave = normalizar(f.album)
        g = grupos.setdefault(chave, {"album": f.album, "ano": "", "faixas": 0, "upc": "", "coletanea": f.coletanea,
                                      "provas": {}, "lojas": set(), "musicas": set()})
        g["provas"].setdefault(f.plataforma, []).append(f.prova)
        g["musicas"].add(titulo_base(f.titulo))
        if f.plataforma == APPLE:
            g["lojas"].add(f.loja)
        if f.plataforma == DEEZER or not g["ano"]:
            g["ano"] = g["ano"] if g["ano"] and f.plataforma != DEEZER else (f.ano or g["ano"])
            g["faixas"] = f.faixas_do_album or g["faixas"]
            g["upc"] = f.upc or g["upc"]
            g["album"] = f.album if f.plataforma == DEEZER else g["album"]
    linhas = []
    for g in grupos.values():
        provas = " · ".join(f"{SIGLAS[p]} {faixas_por_numero(g['provas'][p])}" for p in ORDEM if p in g["provas"])
        if g["lojas"] == {"us"}:
            provas += " (Apple: loja dos Estados Unidos)"
        linhas.append({**g, "provas_texto": provas, "musicas": len(g["musicas"])})
    linhas.sort(key=lambda g: (g["ano"] or "9999", normalizar(g["album"])))
    return [g for g in linhas if not g["coletanea"]], [g for g in linhas if g["coletanea"]]


def _celula(celula, texto, negrito=False, cabecalho=False, largura=None):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt

    propriedades = celula._tc.get_or_add_tcPr()
    if largura:
        w = OxmlElement("w:tcW")
        w.set(qn("w:w"), str(largura))
        w.set(qn("w:type"), "dxa")
        propriedades.append(w)
    fundo = OxmlElement("w:shd")
    fundo.set(qn("w:val"), "clear")
    fundo.set(qn("w:color"), "auto")
    fundo.set(qn("w:fill"), "0070C0" if cabecalho else "FFFFFF")
    propriedades.append(fundo)
    margens = OxmlElement("w:tcMar")
    for lado, valor in (("top", 90), ("left", 110), ("bottom", 90), ("right", 110)):
        m = OxmlElement(f"w:{lado}")
        m.set(qn("w:w"), str(valor))
        m.set(qn("w:type"), "dxa")
        margens.append(m)
    propriedades.append(margens)
    if cabecalho:
        alinhamento = OxmlElement("w:vAlign")
        alinhamento.set(qn("w:val"), "center")
        propriedades.append(alinhamento)
    paragrafo = celula.paragraphs[0]
    paragrafo.paragraph_format.line_spacing = 1.15
    paragrafo.paragraph_format.space_after = Pt(0)
    if cabecalho:
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        paragrafo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    trecho = paragrafo.add_run(str(texto))
    fonte = "Bookman Old Style" if cabecalho else "Verdana"
    trecho.font.name, trecho.font.size, trecho.bold = fonte, Pt(8.5), negrito or cabecalho
    trecho._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), fonte)
    from docx.shared import RGBColor
    trecho.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if cabecalho else RGBColor(0, 0, 0)


LARGURAS_DO_QUADRO = (3133, 832, 734, 1711, 2890)  # dxa: o quadro da petição (9300 no total)
CABECALHO_DO_QUADRO = ("Álbum", "Ano exibido", "Faixas", "UPC", "Provas")


def tabela_do_quadro(doc, linhas, titulo_do_total="álbuns"):
    """O quadro no formato da petição do escritório: cabeçalho azul em Bookman branco, corpo em Verdana 8,5, o álbum
    em negrito, bordas cinza, o cabeçalho repetido em cada página e a linha de total no fim."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tabela = doc.add_table(rows=1, cols=len(CABECALHO_DO_QUADRO))
    propriedades = tabela._tbl.tblPr
    largura = OxmlElement("w:tblW")
    largura.set(qn("w:w"), str(sum(LARGURAS_DO_QUADRO)))
    largura.set(qn("w:type"), "dxa")
    bordas = OxmlElement("w:tblBorders")
    for lado, cor in (("top", "A6A6A6"), ("left", "A6A6A6"), ("bottom", "A6A6A6"), ("right", "A6A6A6"),
                      ("insideH", "BFBFBF"), ("insideV", "BFBFBF")):
        borda = OxmlElement(f"w:{lado}")
        for chave, valor in (("val", "single"), ("sz", "4"), ("space", "0"), ("color", cor)):
            borda.set(qn(f"w:{chave}"), valor)
        bordas.append(borda)
    for filho in list(propriedades):  # o Word exige a ordem: tblStyle, tblW, ..., tblBorders, ..., tblLook
        if filho.tag in (qn("w:tblW"), qn("w:tblBorders")):
            propriedades.remove(filho)
    estilo = propriedades.find(qn("w:tblStyle"))
    (estilo.addnext if estilo is not None else (lambda e: propriedades.insert(0, e)))(largura)
    largura.addnext(bordas)
    grade = tabela._tbl.tblGrid
    for coluna, valor in zip(grade.findall(qn("w:gridCol")), LARGURAS_DO_QUADRO):
        coluna.set(qn("w:w"), str(valor))
    cabecalho = tabela.rows[0]
    repetir = OxmlElement("w:tblHeader")
    cabecalho._tr.get_or_add_trPr().append(repetir)
    for celula, texto, w in zip(cabecalho.cells, CABECALHO_DO_QUADRO, LARGURAS_DO_QUADRO):
        _celula(celula, texto, cabecalho=True, largura=w)
    for g in linhas:
        valores = (g["album"], g["ano"], g["faixas"] or "", g["upc"], g["provas_texto"])
        for i, (celula, texto, w) in enumerate(zip(tabela.add_row().cells, valores, LARGURAS_DO_QUADRO)):
            _celula(celula, texto, negrito=i == 0, largura=w)
    provas = sum(len(n) for g in linhas for n in g["provas"].values())
    plataformas = len({p for g in linhas for p in g["provas"]})
    total = (f"Total: {len(linhas)} {titulo_do_total}", "", str(sum(g["faixas"] or 0 for g in linhas)), "",
             f"{provas} provas em {plataformas} plataforma{'s' if plataformas != 1 else ''}")
    for i, (celula, texto, w) in enumerate(zip(tabela.add_row().cells, total, LARGURAS_DO_QUADRO)):
        _celula(celula, texto, negrito=i == 0, largura=w)
    return tabela


def docx_do_quadro(coleta: Coleta) -> bytes:
    from docx import Document
    from docx.shared import Cm

    albuns, coletaneas = albuns_do_quadro(coleta.fonogramas)
    doc = Document()
    secao = doc.sections[0]
    secao.page_width, secao.page_height = Cm(21.0), Cm(29.7)
    secao.left_margin, secao.right_margin, secao.top_margin, secao.bottom_margin = Cm(2.5), Cm(2.0), Cm(1.6), Cm(1.8)
    doc.add_paragraph(f"Álbuns de {coleta.pedido.artista} com o selo {', '.join(coleta.pedido.selos)} nas plataformas "
                      f"(levantamento de {datetime.now():%d/%m/%Y}). Provas: Dz = Deezer, Ap = Apple Music, Sp = Spotify.")
    tabela_do_quadro(doc, albuns)
    if coletaneas:
        doc.add_paragraph("")
        doc.add_paragraph("Coletâneas do selo com músicas do artista:")
        tabela_do_quadro(doc, coletaneas, "coletâneas")
    saida = io.BytesIO()
    doc.save(saida)
    return saida.getvalue()


def itens_da_lista(coleta: Coleta, plataforma: str) -> list[dict]:
    return [{"n": f.prova, "obra": f.titulo, "interprete": f.interprete, "link": f.link, "provas": f.provas, "fonograma": f}
            for f in sorted(coleta.fonogramas, key=lambda f: f.prova) if f.plataforma == plataforma and f.prova]


def docx_da_lista(coleta: Coleta, plataforma: str) -> bytes:
    """A lista da petição da plataforma, no formato de sempre ("N-Música: TÍTULO", intérprete, link), com o número da
    prova e o álbum. O número é o da prova, o mesmo do quadro."""
    from docx import Document

    from .provas import tabela_da_lista

    itens = itens_da_lista(coleta, plataforma)
    nome, selos = NOMES[plataforma], ", ".join(coleta.pedido.selos)
    doc = Document()
    doc.add_heading(f"Músicas com o selo {selos} - {nome}", level=1)
    doc.add_paragraph(f"Há {len(itens)} fonogramas de {coleta.pedido.artista} disponibilizados na plataforma ({nome}) com "
                      f"o crédito do selo {selos}. São eles:")
    for item in itens:
        item["interprete"] = f"{item['interprete']} (álbum: {item['fonograma'].album})"
    tabela_da_lista(doc, itens)
    saida = io.BytesIO()
    doc.save(saida)
    return saida.getvalue()


def _paginas(coleta: Coleta, plataforma: str, pasta, avisos: list) -> list[Path]:
    from .provas import registro_da_captura

    arquivos = []
    for item in itens_da_lista(coleta, plataforma):
        registros = [r for r in (registro_da_captura(pasta, p) for p in item["provas"]) if r]
        if not registros:
            avisos.append(f"{SIGLAS[plataforma]} {item['n']:02d} ({item['obra']}): sem captura de tela")
            continue
        registro = registros[0]
        if not registro["integra"]:
            avisos.append(f"{SIGLAS[plataforma]} {item['n']:02d} ({item['obra']}): a imagem foi alterada depois da captura (hash não confere)")
            continue
        arquivos.append(Path(pasta) / registro["arquivos"][registro["imagem"]])
    return arquivos


def pdf_e_docx_das_provas(coleta: Coleta, plataforma: str, pasta) -> tuple[bytes, bytes, list[str]]:
    """Só o print, um por página, na ordem da numeração (como as outras provas do app)."""
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.enum.text import WD_BREAK
    from docx.shared import Cm
    from PIL import Image as Imagem
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import cm
    from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate
    from reportlab.lib.styles import getSampleStyleSheet

    avisos = []
    arquivos = _paginas(coleta, plataforma, pasta, avisos)
    nome = NOMES[plataforma]
    largura, altura = landscape(A4)
    pdf = io.BytesIO()
    modelo = SimpleDocTemplate(pdf, pagesize=(largura, altura), leftMargin=1.2 * cm, rightMargin=1.2 * cm, topMargin=1.2 * cm,
                               bottomMargin=1.2 * cm, title=f"Provas - {nome}")
    fluxo = []
    for arquivo in arquivos:
        imagem = Image(str(arquivo))
        escala = min((largura - 2.4 * cm) / imagem.imageWidth, (altura - 2.6 * cm) / imagem.imageHeight)
        imagem.drawWidth, imagem.drawHeight = imagem.imageWidth * escala, imagem.imageHeight * escala
        fluxo += ([PageBreak()] if fluxo else []) + [imagem]
    modelo.build(fluxo or [Paragraph(f"Provas - {nome}: nenhum print disponível.", getSampleStyleSheet()["BodyText"])])
    doc = Document()
    secao = doc.sections[0]
    secao.orientation = WD_ORIENT.LANDSCAPE
    secao.page_width, secao.page_height = Cm(29.7), Cm(21.0)
    for lado in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(secao, lado, Cm(1.2))
    for i, arquivo in enumerate(arquivos):
        if i:
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        with Imagem.open(arquivo) as imagem:
            w, h = imagem.size
        escala = min(27.3 / w, 18.0 / h)
        doc.add_paragraph().add_run().add_picture(str(arquivo), width=Cm(w * escala))
    if not arquivos:
        doc.add_paragraph(f"Provas - {nome}: nenhum print disponível.")
    word = io.BytesIO()
    doc.save(word)
    return pdf.getvalue(), word.getvalue(), avisos


COLUNAS_DAS_GRAVACOES = ("Prova", "Plataforma", "Situação", "Música", "Intérprete", "Álbum", "Artista do álbum", "Ano", "Faixa",
                         "Faixas do álbum", "ISRC", "UPC", "Crédito exibido", "Loja", "Link", "Link do álbum", "Observação", "Print")


def planilha(coleta: Coleta) -> bytes:
    """O relatório de fonogramas: uma linha por música (com a prova de cada plataforma), as gravações de cada
    plataforma, o quadro de álbuns, os avisos e o resumo."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    cabecalho, corpo = Font(name="Bookman Old Style", bold=True, color="FFFFFF", size=10.5), Font(name="Verdana", size=9.5)
    azul = PatternFill("solid", fgColor="1B3A6B")
    cores = {DO_SELO: "FDE9D9", OUTRO_TITULAR: "FFFFFF", VERIFICAR: "FFF2CC"}

    def escrever(ws, titulos, linhas, larguras, cor_da_linha=None):
        ws.append(list(titulos))
        for celula in ws[1]:
            celula.font, celula.fill, celula.alignment = cabecalho, azul, Alignment(vertical="center", wrap_text=True)
        for linha in linhas:
            ws.append(list(linha))
            cor = cor_da_linha(linha) if cor_da_linha else None
            for celula in ws[ws.max_row]:
                celula.font = corpo
                if cor:
                    celula.fill = PatternFill("solid", fgColor=cor)
        for i, w in enumerate(larguras, start=1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

    livro = Workbook()
    ws = livro.active
    ws.title = "Fonogramas"
    por_musica = {}
    for f in sorted(coleta.fonogramas, key=chave_de_ordem):
        if f.situacao != DO_SELO:
            continue
        m = por_musica.setdefault((titulo_base(f.titulo), normalizar(f.album)), {"f": f, "provas": {}, "isrc": "", "upc": ""})
        if f.prova:
            m["provas"].setdefault(f.plataforma, []).append(f.sigla)
        m["isrc"] = m["isrc"] or f.isrc
        m["upc"] = m["upc"] or f.upc
    linhas = []
    for n, m in enumerate(por_musica.values(), start=1):
        f = m["f"]
        linhas.append((n, f.titulo, f.interprete, f.album, f.ano, f.numero or "", m["isrc"], m["upc"], f.credito,
                       *("; ".join(m["provas"].get(p, [])) or "-" for p in ORDEM)))
    escrever(ws, ("Nº", "Música", "Intérprete", "Álbum", "Ano", "Faixa", "ISRC", "UPC", "Crédito exibido", *(NOMES[p] for p in ORDEM)),
             linhas, (6, 34, 24, 34, 7, 7, 16, 16, 28, 14, 14, 14))

    ws = livro.create_sheet("Gravações")
    gravacoes = [(f.sigla, NOMES[f.plataforma], f.situacao, f.titulo, f.interprete, f.album, f.artista_do_album, f.ano, f.numero or "",
                  f.faixas_do_album or "", f.isrc, f.upc, f.credito, f.loja.upper(), f.link, f.link_do_album, f.motivo,
                  "; ".join(f.provas)) for f in sorted(coleta.fonogramas, key=chave_de_ordem)]
    escrever(ws, COLUNAS_DAS_GRAVACOES, gravacoes, (8, 12, 16, 32, 22, 30, 22, 7, 6, 8, 15, 15, 28, 6, 40, 40, 40, 40),
             lambda linha: cores.get(linha[2]))

    ws = livro.create_sheet("Álbuns")
    albuns, coletaneas = albuns_do_quadro(coleta.fonogramas)
    escrever(ws, ("Tipo", "Álbum", "Ano exibido", "Faixas", "Músicas do artista com print", "UPC", "Provas"),
             [("álbum" if not g["coletanea"] else "coletânea", g["album"], g["ano"], g["faixas"] or "", g["musicas"], g["upc"],
               g["provas_texto"]) for g in albuns + coletaneas], (10, 40, 10, 8, 12, 16, 50))

    ws = livro.create_sheet("Avisos")
    escrever(ws, ("Aviso",), [(a,) for a in coleta.avisos] or [("Nenhum aviso.",)], (150,))

    ws = livro.create_sheet("Resumo")
    escrever(ws, ("Item", "Valor"), contagens(coleta), (60, 20))
    saida = io.BytesIO()
    livro.save(saida)
    return saida.getvalue()


def contagens(coleta: Coleta) -> list[tuple]:
    linhas = [("Artista", coleta.pedido.artista), ("Selo", ", ".join(coleta.pedido.selos)),
              ("Levantamento", datetime.now().strftime("%d/%m/%Y %H:%M"))]
    for p in ORDEM:
        da = [f for f in coleta.fonogramas if f.plataforma == p]
        if not da and p not in coleta.feitas:
            continue
        linhas += [(f"{NOMES[p]}: músicas do artista lidas", len(da)),
                   (f"{NOMES[p]}: com o selo e print (provas)", sum(1 for f in da if f.prova)),
                   (f"{NOMES[p]}: com o selo, sem print", sum(1 for f in da if f.situacao == DO_SELO and not f.prova)),
                   (f"{NOMES[p]}: de outro titular", sum(1 for f in da if f.situacao == OUTRO_TITULAR)),
                   (f"{NOMES[p]}: verificar manualmente", sum(1 for f in da if f.situacao == VERIFICAR))]
        if p in coleta.paradas:
            linhas.append((f"{NOMES[p]}: a coleta parou", coleta.paradas[p]))
    albuns, coletaneas = albuns_do_quadro(coleta.fonogramas)
    linhas += [("Álbuns do artista com o selo (com print)", len(albuns)), ("Coletâneas com o selo (com print)", len(coletaneas)),
               ("Provas no total", sum(1 for f in coleta.fonogramas if f.prova))]
    return linhas


def pacote(coleta: Coleta, pasta_do_caso) -> tuple[bytes, bytes, list[str]]:
    """(planilha, zip, avisos). O zip traz a planilha, o quadro de álbuns e, por plataforma com provas, a lista da
    petição e as provas em PDF e em Word."""
    import zipfile

    tabela = planilha(coleta)
    saida, avisos = io.BytesIO(), []
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as arquivo:
        arquivo.writestr("Relatório de Fonogramas.xlsx", tabela)
        arquivo.writestr("Quadro de álbuns.docx", docx_do_quadro(coleta))
        for p in ORDEM:
            if not itens_da_lista(coleta, p):
                continue
            nome = NOMES[p]
            pdf, word, do_pdf = pdf_e_docx_das_provas(coleta, p, Path(pasta_do_caso) / PASTAS[p])
            arquivo.writestr(f"{nome}/Lista da petição - {nome}.docx", docx_da_lista(coleta, p))
            arquivo.writestr(f"{nome}/Provas - {nome}.pdf", pdf)
            arquivo.writestr(f"{nome}/Provas - {nome}.docx", word)
            avisos += [f"{nome}: {a}" for a in do_pdf]
    return tabela, saida.getvalue(), avisos


def salvar(coleta: Coleta, pasta_do_caso, parcial=False, agora=None) -> dict:
    """Grava a planilha e o zip em <caso>/resultado, com data e hora no nome (como a coleta de prints)."""
    from .resultado import _caminho, pasta_do_resultado

    tabela, zip_, avisos = pacote(coleta, pasta_do_caso)
    nome = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", f"{coleta.pedido.artista} x {', '.join(coleta.pedido.selos)}").strip(" .") or "caso"
    base = f"{{}} - {nome} - {(agora or datetime.now()):%Y-%m-%d %Hh%M}" + (" - PARCIAL" if parcial else "")
    pasta = pasta_do_resultado(pasta_do_caso)
    arquivos = [disco.gravar_bytes(_caminho(pasta, base.format("Relatório de Fonogramas"), ".xlsx"), tabela),
                disco.gravar_bytes(_caminho(pasta, base.format("Coleta por selo"), ".zip"), zip_)]
    return {"planilha": tabela, "pacote": zip_, "avisos": avisos, "resumo": contagens(coleta),
            "arquivos": [str(a) for a in arquivos], "parcial": parcial}


# --- andamento ------------------------------------------------------------------

class Andamento:
    """A barra de progresso da coleta por selo: as mesmas respostas do `andamento.Andamento` (a tela é a mesma)."""

    ETAPAS = [("deezer", "Deezer", 0.25), ("apple", "Apple Music", 0.2), ("spotify", "Spotify", 0.4), ("prints", "Prints", 0.15)]
    _CONTAGEM = re.compile(r"(\d+)\s*/\s*(\d+)\s*$")

    def __init__(self, plataformas, agora=time.monotonic):
        import threading

        self._etapas = [e for e in self.ETAPAS if e[0] in plataformas or e[0] == "prints"]
        self.etapas = [e[1] for e in self._etapas]  # os nomes, como no andamento da coleta de prints (o registro usa)
        self.parar = threading.Event()
        self.agora, self.inicio = agora, agora()
        self.indice, self.fracao, self.detalhe = 0, 0.0, "Iniciando…"
        self.salvo, self.erro_ao_salvar = None, ""
        self.estimativa = estimar_minutos(plataformas) * 60

    def __call__(self, texto: str) -> None:
        from .andamento import Interrompida

        if self.parar.is_set():
            raise Interrompida()
        texto = str(texto)
        self.detalhe = self._CONTAGEM.sub(lambda m: f"{m[1]} de {m[2]}", texto)
        nome, _, resto = texto.partition(": ")
        if "print" in resto:
            chave = "prints"
        else:
            chave = next((e[0] for e in self._etapas if e[1].lower() == nome.strip().lower()), None)
        if chave is None:
            return
        indice = next(i for i, e in enumerate(self._etapas) if e[0] == chave)
        self.indice = max(self.indice, indice)
        if indice < self.indice:
            return
        contagem = self._CONTAGEM.search(resto)
        dentro = (int(contagem[1]) - 1) / int(contagem[2]) if contagem and int(contagem[2]) else 0.1
        total = sum(e[2] for e in self._etapas)
        antes = sum(e[2] for e in self._etapas[:indice])
        self.fracao = max(self.fracao, (antes + self._etapas[indice][2] * min(dentro, 1.0)) / total)

    def texto_do_restante(self) -> str:
        from .pipeline import texto_da_estimativa

        decorrido = self.agora() - self.inicio
        segundos = decorrido * (1 - self.fracao) / self.fracao if self.fracao >= 0.05 and decorrido >= 30 else max(self.estimativa - decorrido, 60)
        minutos = segundos / 60
        if minutos < 1:
            return "falta menos de 1 minuto"
        texto = texto_da_estimativa(max(1, round(minutos)))
        return ("faltam " if not texto.endswith(("1 minuto", "1 hora")) else "falta ") + texto

    def retrato(self) -> dict:
        return {
            "fracao": min(self.fracao, 0.99), "etapa": self.indice + 1, "etapas": len(self._etapas), "nome": self._etapas[self.indice][1],
            "detalhe": self.detalhe, "restante": self.texto_do_restante(), "parando": self.parar.is_set(),
            "situacoes": [(e[1], "concluída" if i < self.indice else "em andamento" if i == self.indice else "na fila")
                          for i, e in enumerate(self._etapas)],
        }
