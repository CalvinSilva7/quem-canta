"""Coleta por selo: as regras, a leitura da Deezer e da discografia, a numeração, o quadro, a planilha e o pacote
(dados inventados, sem rede e sem navegador)."""

import io
import json
import zipfile

import pytest

from creditos import selo as s
from creditos.deezer import interpretar_pagina

PEDIDO = s.Pedido("Banda do Baile", ["Selo Xis"], "BRSXS")


def test_selo_so_como_palavra_inteira():
    assert s.contem_selo("(C) 1997 SELO XIS", ["Selo Xis"])
    assert s.contem_selo("℗ 2003 Selo Xis / © 2003 Selo Xis", ["Selo Xis"])
    assert s.contem_selo("Fontes: 2000 Selo Xis", ["outro", "Selo Xis"])
    assert not s.contem_selo("(C) 1997 Selo Xisto", ["Selo Xis"])
    assert not s.contem_selo("", ["Selo Xis"])
    assert not s.contem_selo("(C) 2010 Outra Gravadora", ["Selo Xis"])
    assert s.dividir_selos("Selo Xis; Xis Discos\nXis RS") == ["Selo Xis", "Xis Discos", "Xis RS"]


def test_situacao_pelo_credito():
    assert s.situacao_pelo_credito("(C) 1997 Selo Xis", PEDIDO)[0] == s.DO_SELO
    assert s.situacao_pelo_credito("(C) 2016 Outra Gravadora", PEDIDO)[0] == s.OUTRO_TITULAR
    assert s.situacao_pelo_credito("", PEDIDO)[0] == s.VERIFICAR  # sem titular na tela: nunca "não é do selo"


def test_isrc_do_registrante():
    assert s.isrc_do_registrante("BRSXS1604342", "BRSXS")
    assert s.isrc_do_registrante("BR-SXS-16-04342", "brsxs")
    assert not s.isrc_do_registrante("BROUT1604342", "BRSXS")
    assert not s.isrc_do_registrante("BRSXS1604342", "")


def test_do_artista_e_coletanea():
    assert s.do_artista("Banda do Baile", "Banda do Baile")
    assert s.do_artista("Banda do Baile & Zeca Lima", "Banda do Baile")
    assert not s.do_artista("Zeca Lima", "Banda do Baile")
    f = s.Fonograma(s.DEEZER, "Coisa Feita", "Banda do Baile", artista_do_album="Vários intérpretes")
    assert f.coletanea
    assert not s.Fonograma(s.DEEZER, "Coisa Feita", "Banda do Baile", artista_do_album="Banda do Baile").coletanea


def test_serie_da_coletanea():
    assert s.serie("Baile da Serra, Vol. 12") == s.serie("Baile da Serra - Vol. 3") == "baile da serra"
    assert s.serie("Baile da Serra") == "baile da serra"


def _pagina_da_deezer(album_id="10", artista="Banda do Baile", copyright="(C) 1997 Selo Xis", produtor="(P) 1997 Selo Xis"):
    estado = {
        "DATA": {"ALB_ID": album_id, "ALB_TITLE": "Disco Um", "ART_NAME": artista, "LABEL_NAME": "1997 Selo Xis", "UPC": "123",
                 "ORIGINAL_RELEASE_DATE": "1997-01-01", "NUMBER_TRACK": "2", "COPYRIGHT": copyright, "PRODUCER_LINE": produtor},
        "SONGS": {"data": [
            {"SNG_ID": album_id + "1", "SNG_TITLE": "Coisa Feita", "ART_NAME": "Banda do Baile", "ISRC": "BRSXS9700001", "TRACK_NUMBER": "1",
             "DISK_NUMBER": "1", "DURATION": "200"},
            {"SNG_ID": album_id + "2", "SNG_TITLE": "Amor de Baile", "ART_NAME": "Zeca Lima", "ISRC": "BRSXS9700002", "TRACK_NUMBER": "2",
             "DISK_NUMBER": "1", "DURATION": "180"},
        ]},
    }
    return f"<script>window.__DZR_APP_STATE__ = {json.dumps(estado)}</script>"


def test_deezer_le_copyright_produtor_e_posicao():
    album = interpretar_pagina(_pagina_da_deezer(), "10")
    assert (album.copyright, album.produtor, album.upc) == ("(C) 1997 Selo Xis", "(P) 1997 Selo Xis", "123")
    assert [(f.numero, f.disco) for f in album.faixas] == [(1, 1), (2, 1)]


def test_fonogramas_da_deezer_so_do_artista():
    albuns = [interpretar_pagina(_pagina_da_deezer(), "10"),
              interpretar_pagina(_pagina_da_deezer("11", copyright="(C) 2016 Outra", produtor=""), "11")]
    fonogramas, avisos = s.fonogramas_da_deezer(albuns, PEDIDO)
    assert [(f.album, f.titulo, f.situacao) for f in fonogramas] == [("Disco Um", "Coisa Feita", s.DO_SELO),
                                                                     ("Disco Um", "Coisa Feita", s.OUTRO_TITULAR)]
    assert fonogramas[0].credito == "(C) 1997 Selo Xis / (P) 1997 Selo Xis" and fonogramas[0].ano == "1997"
    assert fonogramas[1].motivo.startswith("o ISRC é do registrante")  # ISRC do selo, mas a página não mostra o selo


def test_endereco_redirecionado_nao_vira_erro():
    class FalsaDeezer:
        requisicoes = 0

        def artistas(self, nome):
            return [{"id": "7", "nome": nome}]

        def albuns_do_artista(self, _):
            return ["10", "99"]

        def buscar_faixas(self, consulta, maximo=300):
            return []

        def buscar_albuns(self, consulta, maximo=100):
            return []

        def albuns_da_gravacao(self, faixa_id):
            return ["10"]

        def album(self, album_id):
            from creditos.deezer import Album
            if album_id == "99":
                return Album(id="99", erro="a página devolveu o álbum 10 em vez do 99")
            return interpretar_pagina(_pagina_da_deezer(), "10")

    albuns, avisos = s.descobrir_na_deezer(FalsaDeezer(), PEDIDO, lambda t: None)
    assert [a.id for a in albuns] == ["10"] and not avisos


def _fonograma(plataforma, titulo, album, ano="1997", numero=1, coletanea=False, prova=True, loja=""):
    return s.Fonograma(plataforma, titulo, "Banda do Baile", album, "Vários" if coletanea else "Banda do Baile", ano, numero,
                       faixas_do_album=2, upc="123" if plataforma == s.DEEZER else "", credito="(C) Selo Xis",
                       situacao=s.DO_SELO, link=f"https://x/{plataforma}/{album}/{numero}", provas=["p"] if prova else [], loja=loja)


def _coleta():
    fonogramas = [
        _fonograma(s.SPOTIFY, "Coisa Feita", "Disco Um"),
        _fonograma(s.DEEZER, "Amor de Baile", "Disco Um", numero=2),
        _fonograma(s.DEEZER, "Coisa Feita", "Disco Um"),
        _fonograma(s.DEEZER, "Coisa Feita", "Baile da Serra, Vol. 2", ano="2018", coletanea=True),
        _fonograma(s.APPLE, "Coisa Feita", "Disco Dois", ano="2003", loja="us"),
        _fonograma(s.DEEZER, "Sem Print", "Disco Um", numero=3, prova=False),
        s.Fonograma(s.DEEZER, "Outra", "Banda do Baile", "Disco Três", situacao=s.OUTRO_TITULAR, credito="(C) Outra"),
    ]
    coleta = s.Coleta(PEDIDO, fonogramas, avisos=["um aviso"])
    s.numerar(coleta.fonogramas)
    return coleta


def test_numeracao_na_ordem_da_peticao():
    coleta = _coleta()
    numerados = sorted((f for f in coleta.fonogramas if f.prova), key=lambda f: f.prova)
    assert [(f.sigla, f.album, f.titulo) for f in numerados] == [
        ("Dz 01", "Disco Um", "Coisa Feita"), ("Dz 02", "Disco Um", "Amor de Baile"),
        ("Dz 03", "Baile da Serra, Vol. 2", "Coisa Feita"),  # coletânea depois dos álbuns do artista
        ("Ap 04", "Disco Dois", "Coisa Feita"), ("Sp 05", "Disco Um", "Coisa Feita")]
    assert not next(f for f in coleta.fonogramas if f.titulo == "Sem Print").prova  # sem print não é prova


def test_faixas_por_numero():
    assert s.faixas_por_numero([3, 1, 2, 7, 9, 10]) == "01–03, 07, 09–10"
    assert s.faixas_por_numero([5]) == "05"


def test_quadro_junta_as_plataformas_por_album():
    albuns, coletaneas = s.albuns_do_quadro(_coleta().fonogramas)
    assert [(g["album"], g["ano"], g["upc"], g["provas_texto"]) for g in albuns] == [
        ("Disco Um", "1997", "123", "Dz 01–02 · Sp 05"),
        ("Disco Dois", "2003", "", "Ap 04 (Apple: loja dos Estados Unidos)")]
    assert [g["album"] for g in coletaneas] == ["Baile da Serra, Vol. 2"]


def test_docx_do_quadro_no_formato_da_peticao():
    from docx import Document

    doc = Document(io.BytesIO(s.docx_do_quadro(_coleta())))
    tabela = doc.tables[0]
    assert [c.text for c in tabela.rows[0].cells] == list(s.CABECALHO_DO_QUADRO)
    assert tabela.rows[1].cells[0].text == "Disco Um" and tabela.rows[1].cells[4].text == "Dz 01–02 · Sp 05"
    assert tabela.rows[-1].cells[0].text == "Total: 2 álbuns"
    xml = tabela._tbl.xml
    assert 'w:fill="0070C0"' in xml and "Bookman Old Style" in xml and "w:tblHeader" in xml
    assert len(doc.tables) == 2  # as coletâneas em tabela própria


def test_discografia_informada():
    from docx import Document

    doc = Document()
    for linha in ("Principais CDs", "* Disco Um (1997)", "* Disco Perdido (2001)", "* Outro Nome (2003 / 2004) CD.", "Observação sem ano"):
        doc.add_paragraph(linha)
    saida = io.BytesIO()
    doc.save(saida)
    discos = s.ler_discografia(saida.getvalue())
    assert [(d["titulo"], d["anos"]) for d in discos] == [("Disco Um", [1997]), ("Disco Perdido", [2001]), ("Outro Nome", [2003, 2004])]
    pedido = s.Pedido("Banda do Baile", ["Selo Xis"], discografia=discos)
    avisos = s.conferir_discografia(pedido, _coleta().fonogramas)
    assert any('"Disco Perdido (2001)" não aparece' in a for a in avisos)
    assert any('"Outro Nome (2003 / 2004) CD." não aparece' in a and "Disco Dois" in a for a in avisos)  # mesmo ano: talvez
    assert any('fora da discografia informada: "Baile da Serra, Vol. 2"' in a for a in avisos)
    assert not any('"Disco Um"' in a for a in avisos)


def test_planilha_e_pacote(tmp_path):
    from openpyxl import load_workbook

    coleta = _coleta()
    livro = load_workbook(io.BytesIO(s.planilha(coleta)))
    assert livro.sheetnames == ["Fonogramas", "Gravações", "Álbuns", "Avisos", "Resumo"]
    fonogramas = list(livro["Fonogramas"].values)
    assert fonogramas[1][1:4] == ("Coisa Feita", "Banda do Baile", "Disco Um")
    colunas = dict(zip(fonogramas[0], fonogramas[1]))
    assert (colunas["Deezer"], colunas["Apple Music"], colunas["Spotify"], colunas["YouTube"]) == ("Dz 01", "-", "Sp 05", "-")
    assert len(list(livro["Gravações"].values)) == 1 + len(coleta.fonogramas)
    tabela, pacote, avisos = s.pacote(coleta, tmp_path)
    nomes = zipfile.ZipFile(io.BytesIO(pacote)).namelist()
    assert {"Relatório de Fonogramas.xlsx", "Quadro de álbuns.docx", "Deezer/Lista da petição - Deezer.docx",
            "Deezer/Provas - Deezer.pdf", "Spotify/Provas - Spotify.docx"} <= set(nomes)
    assert any("sem captura de tela" in a for a in avisos)  # os prints de teste não existem em disco


def test_andamento_avanca_e_para():
    from creditos.andamento import Interrompida

    andamento = s.Andamento(["deezer", "spotify"], agora=lambda: 0.0)
    assert andamento.etapas == ["Deezer", "Spotify", "Prints"]
    andamento("Deezer: lendo álbum 5/10")
    andamento("Spotify: lendo faixa 1/4")
    retrato = andamento.retrato()
    assert retrato["nome"] == "Spotify" and 0 < retrato["fracao"] < 1
    andamento.parar.set()
    with pytest.raises(Interrompida):
        andamento("Spotify: lendo faixa 2/4")


def test_descricao_do_youtube_provided_to_youtube():
    descricao = """Provided to YouTube by Distribuidora Tal

Coisa Feita · Banda do Baile · Zeca Lima

Disco Um

℗ 1997 Selo Xis

Released on: 1997-01-01

Music  Publisher: Xis Edições

Auto-generated by YouTube."""
    lido = s.interpretar_descricao_do_youtube(descricao)
    assert lido == {"distribuidor": "Distribuidora Tal", "titulo": "Coisa Feita", "artistas": ["Banda do Baile", "Zeca Lima"],
                    "album": "Disco Um", "fonograma": "℗ 1997 Selo Xis", "ano": "1997", "lancamento": "1997-01-01"}
    assert s.situacao_pelo_credito(lido["fonograma"], PEDIDO)[0] == s.DO_SELO
    # A editora ("Music Publisher") não é o titular da gravação: sem a linha "℗", nada de "do selo".
    sem_fonograma = s.interpretar_descricao_do_youtube(descricao.replace("℗ 1997 Selo Xis", ""))
    assert sem_fonograma["fonograma"] == "" and s.situacao_pelo_credito(sem_fonograma["fonograma"], PEDIDO)[0] == s.VERIFICAR
    assert s.interpretar_descricao_do_youtube("Clipe oficial da Banda do Baile")["distribuidor"] == ""


def test_completar_pela_deezer_marca_a_coletanea_nas_outras_plataformas():
    fonogramas = [
        s.Fonograma(s.DEEZER, "Coisa Feita", "Banda do Baile", "Baile da Serra, Vol. 2", "Vários", faixas_do_album=14),
        s.Fonograma(s.YOUTUBE, "Coisa Feita", "Banda do Baile", "Baile da Serra, Vol. 2"),
        s.Fonograma(s.SPOTIFY, "Coisa Feita", "Banda do Baile", "Disco Um"),
    ]
    s.completar_pela_deezer(fonogramas)
    assert fonogramas[1].coletanea and fonogramas[1].faixas_do_album == 14
    assert not fonogramas[2].coletanea  # álbum que a Deezer não tem: fica como estava


def test_titulo_com_ou_sem_artigo_no_comeco():
    """Uma plataforma escreve "O Baile ...", a outra "Baile ...": é a mesma música (16/12/2026)."""
    assert s.mesmo_titulo("O Coisa Feita", "Coisa Feita")
    assert s.mesmo_titulo("Coisa Feita", "A Coisa Feita (Ao Vivo)")
    assert s.mesmo_titulo("Os Bailes", "Bailes")
    assert not s.mesmo_titulo("Coisa Feita", "Coisa Desfeita")
    assert not s.mesmo_titulo("Oba Coisa", "Coisa")  # "o" só como palavra


def test_amazon_site_novo_busca_sem_album():
    """O site novo da Amazon (16/12/2026) lista as músicas como "/tracks/<faixa>?do=play", sem o álbum: a faixa
    é aberta pela página dela, que tem o link do álbum. Link de faixa só vale do site novo."""
    from creditos import amazon

    itens = [{"titulo": "Coisa Feita", "interprete": "Banda do Baile", "endereco": "/tracks/T2?do=play", "novo": True},
             {"titulo": "Outra", "interprete": "Banda do Baile", "endereco": "/albums/A1?trackAsin=T1"},
             {"titulo": "Coisa Feita", "interprete": "Banda do Baile", "endereco": "/tracks/T2?do=play", "novo": True},
             {"titulo": "Sem Novo", "interprete": "Banda do Baile", "endereco": "/tracks/T3"}]
    candidatos = amazon.interpretar_resultados(itens)
    assert [(c.album, c.faixa) for c in candidatos] == [("", "T2"), ("A1", "T1")]
    assert candidatos[0].link == amazon.SITE + "tracks/T2"
    assert candidatos[1].link == amazon.SITE + "albums/A1?trackAsin=T1"


def test_amazon_busca_vazia_nao_fica_guardada(tmp_path):
    """A coleta de 15/12/2026 guardou as buscas vazias, e a segunda rodada só repetiu o "nada" em 5 segundos."""
    from types import SimpleNamespace

    from creditos import amazon

    respostas = iter([[], [{"titulo": "Coisa Feita", "interprete": "Banda do Baile", "endereco": "/albums/A1?trackAsin=T1"}]])

    def evaluate(script, *argumentos):
        if script == amazon._LER_RESULTADOS:
            return next(respostas)
        return False  # _SITE_NOVO: o site antigo

    pagina = SimpleNamespace(evaluate=evaluate, wait_for_selector=lambda *a, **k: None, wait_for_timeout=lambda ms: None)
    nav = SimpleNamespace(pagina=pagina, ir=lambda url: None, conferir=lambda texto: None)
    web = amazon.AmazonWeb(nav, tmp_path, layout_novo=True)
    assert web.buscar("Banda do Baile Coisa Feita") == []
    assert [c.faixa for c in web.buscar("Banda do Baile Coisa Feita")] == ["T1"]  # buscou de novo
    assert [c.faixa for c in web.buscar("Banda do Baile Coisa Feita")] == ["T1"]  # e agora vem do que foi guardado


def _leitura_do_ytmusic(**campos):
    from creditos.ytmusic import Leitura

    base = {"video": "V1", "titulo": "Coisa Feita", "interprete": "Banda do Baile", "detalhe": "Baile da Serra • 2007",
            "tem_item_de_creditos": True, "fornecedor": "2007 Selo Xis", "provas": ["coisa-feita_creditos"]}
    return Leitura(**{**base, **campos})


def test_youtube_music_pelo_fornecedor_dos_metadados():
    """A janela "Créditos da música" do YouTube Music traz "Metadados de música fornecidos por: 2007 Selo" (foto do
    dono, 16/12/2026). Sem o item de créditos, ou com erro, é "verificar manualmente", nunca "não é do selo"."""
    from types import SimpleNamespace

    from creditos.ytmusic import Candidato

    cand = Candidato("V1", "Coisa Feita", "Banda do Baile")

    def ler(leitura):
        return s.ler_no_ytmusic(SimpleNamespace(ler=lambda video, obra, esperado: leitura), cand, PEDIDO)

    f = ler(_leitura_do_ytmusic())
    assert (f.plataforma, f.situacao, f.credito, f.album, f.ano, f.provas) == (
        s.YTMUSIC, s.DO_SELO, "2007 Selo Xis", "Baile da Serra", "2007", ["coisa-feita_creditos"])
    assert f.link == "https://music.youtube.com/watch?v=V1"
    f = ler(_leitura_do_ytmusic(fornecedor="Distribuidora Tal"))
    assert (f.situacao, f.provas) == (s.OUTRO_TITULAR, [])
    f = ler(_leitura_do_ytmusic(tem_item_de_creditos=False, fornecedor=""))
    assert f.situacao == s.VERIFICAR and "Créditos" in f.motivo and not f.provas
    f = ler(_leitura_do_ytmusic(coleta="erro", erro="o menu não abriu", tem_item_de_creditos=False))
    assert f.situacao == s.VERIFICAR and "o menu não abriu" in f.motivo


def test_youtube_music_entra_na_numeracao_depois_do_youtube():
    fs = [s.Fonograma(s.YTMUSIC, "Coisa Feita", "Banda do Baile", situacao=s.DO_SELO, provas=["p1"]),
          s.Fonograma(s.YOUTUBE, "Coisa Feita", "Banda do Baile", situacao=s.DO_SELO, provas=["p2"])]
    s.numerar(fs)
    assert [f.sigla for f in fs] == ["Ym 02", "Yt 01"]


def test_andamento_segue_a_ordem_da_coleta():
    """Os prints da Apple saem no meio da coleta: a barra não pode pular para "Prints" com a Amazon na fila."""
    andamento = s.Andamento(["deezer", "apple", "ytmusic", "amazon"], agora=lambda: 0.0)
    andamento("Apple Music: print 1/3")
    andamento("YouTube: buscando 1/2")  # só o YouTube Music pedido: a busca conta para ele
    assert andamento.retrato()["nome"] == "YouTube Music"
    andamento("Amazon Music: lendo faixa 1/4")
    assert andamento.retrato()["nome"] == "Amazon Music"
    andamento("Deezer: print 1/9")
    assert andamento.retrato()["nome"] == "Prints"
