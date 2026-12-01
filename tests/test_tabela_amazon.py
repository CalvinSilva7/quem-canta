"""Tabela da Amazon: a lista da petição, os prints das provas do aplicativo, o recorte da janela e o Word (dados
inventados)."""

import io
import sys

import pytest

from creditos import tabela_amazon as a


def _lista(com_confirmar=True, repetida=False) -> bytes:
    """Uma lista no formato que a coleta gera: tabela com "N-Música: TÍTULO", linha em branco, "Interpretada por"."""
    from docx import Document

    doc = Document()
    doc.add_paragraph("Há 2 obras intelectuais sendo disponibilizadas na plataforma. São elas:")
    tabela = doc.add_table(rows=0, cols=2)
    for n, obra, interprete in [(1, "COISA FEITA", "Zeca Lima"), (2, "AMOR DE BAILE", "Banda do Baile & Zeca Lima")]:
        esquerda, direita = tabela.add_row().cells
        p = esquerda.paragraphs[0]
        p.add_run(f"{n}-Música: ")
        p.add_run(obra).bold = True
        esquerda.add_paragraph("")
        esquerda.add_paragraph(f"Interpretada por: {interprete}")
        direita.paragraphs[0].add_run(f"https://music.example.com/albums/X{n}")
    if repetida:  # a petição inteira: a tabela de prints repete os números
        tabela = doc.add_table(rows=0, cols=2)
        esquerda, _ = tabela.add_row().cells
        esquerda.paragraphs[0].add_run("1-Música: OUTRA COISA")
        esquerda.add_paragraph("Interpretada por: Ninguém")
    if com_confirmar:
        doc.add_heading("A confirmar antes de usar (não entram na contagem acima)", level=2)
        doc.add_paragraph("C1-Música: DUVIDOSA Interpretada por: Fulano")
        doc.add_paragraph("3-Música: DEPOIS DO CORTE Interpretada por: Fulano")
    saida = io.BytesIO()
    doc.save(saida)
    return saida.getvalue()


def test_lista_le_numero_titulo_e_interprete_e_para_no_a_confirmar():
    itens = a.itens_da_lista(_lista())
    assert [(i.n, i.obra, i.interprete) for i in itens] == [
        (1, "COISA FEITA", "Zeca Lima"), (2, "AMOR DE BAILE", "Banda do Baile & Zeca Lima")]


def test_a_peticao_inteira_serve_de_lista_numero_repetido_vale_a_primeira_vez():
    itens = a.itens_da_lista(_lista(com_confirmar=False, repetida=True))
    assert [(i.n, i.obra, i.interprete) for i in itens] == [
        (1, "COISA FEITA", "Zeca Lima"), (2, "AMOR DE BAILE", "Banda do Baile & Zeca Lima")]


def test_lista_numa_linha_so_e_tabela_feita_a_mao():
    from docx import Document

    doc = Document()
    doc.add_paragraph("1 - Música: COISA FEITA https://music.example.com/x Interpretada por: Zeca Lima")
    tabela = doc.add_table(rows=1, cols=3)
    tabela.rows[0].cells[0].text = "2"
    tabela.rows[0].cells[1].text = "AMOR DE BAILE"
    tabela.rows[0].cells[1].add_paragraph("Banda do Baile")
    tabela.rows[0].cells[2].text = "https://music.example.com/y"
    saida = io.BytesIO()
    doc.save(saida)
    itens = a.itens_da_lista(saida.getvalue())
    assert [(i.n, i.obra, i.interprete) for i in itens] == [(1, "COISA FEITA", "Zeca Lima"), (2, "AMOR DE BAILE", "Banda do Baile")]


def _tela(com_janela: bool, largura=1920, altura=1080):
    """Uma tela escura; com a janela, o título "Créditos" em branco no lugar em que o aplicativo o põe."""
    from PIL import Image, ImageDraw

    imagem = Image.new("RGB", (largura, altura), (12, 12, 12))
    if com_janela:
        ImageDraw.Draw(imagem).rectangle((916, 488, 1004, 506), fill="white")
    return imagem


JANELA = [{"texto": "Compositores", "x0": 752, "x1": 846, "y0": 555, "y1": 569},
          {"texto": "Zeca Lima, Fulano de Tal", "x0": 753, "x1": 1027, "y0": 595, "y1": 609},
          {"texto": "Pesquisar", "x0": 757, "x1": 814, "y0": 1050, "y1": 1064}]  # a barra de tarefas não entra
MENU = [{"texto": "Coisa Feita (Ao Vivo)", "x0": 93, "x1": 260, "y0": 512, "y1": 536},
        {"texto": "Reproduzir a próxima", "x0": 1524, "x1": 1677, "y0": 540, "y1": 555},
        {"texto": "Créditos", "x0": 1523, "x1": 1583, "y0": 688, "y1": 700},
        {"texto": "Compartilhar música", "x0": 1523, "x1": 1673, "y0": 651, "y1": 666}]


def test_recorte_vai_do_titulo_ate_os_nomes_e_deixa_a_barra_de_tarefas_de_fora():
    recorte = a.recorte_da_janela(_tela(True), JANELA)
    assert recorte is not None
    assert recorte.size == (437, 657 - 450)  # do título (488 - 38) até os nomes (609 + 48), com a largura mínima
    assert recorte.getpixel((916 - 730 + 5, 488 - 450 + 5)) == (255, 255, 255)  # o título está dentro


def test_o_menu_da_faixa_nao_e_a_janela_de_creditos():
    assert a.recorte_da_janela(_tela(False), MENU) is None
    assert a.recorte_da_janela(_tela(False), []) is None


def test_nomes_longos_alargam_o_recorte():
    janela = [dict(JANELA[0]), {**JANELA[1], "x1": 1400}]
    assert a.recorte_da_janela(_tela(True), janela).width == 1400 + 22 - 730


def _print(tipo, linhas=()):
    return a.PrintDaAmazon(tipo=tipo, linhas=list(linhas), recorte=b"r" if tipo == "créditos" else None,
                           miniatura=b"m" if tipo != "créditos" else None)


ITENS = [a.ItemDaLista(1, "COISA FEITA", "Zeca Lima"), a.ItemDaLista(2, "AMOR DE BAILE", "Banda do Baile")]


def test_cada_musica_fica_com_o_seu_menu_e_a_sua_janela_e_o_titulo_e_conferido_no_menu():
    linhas, avisos = a.ligar(ITENS, [_print("outro", MENU), _print("créditos"), _print("outro"), _print("créditos")])
    assert not avisos
    assert [l.recorte for l in linhas] == [b"r", b"r"]
    assert [l.titulo_no_menu for l in linhas] == [True, False]


def test_musica_sem_a_janela_fica_vazia_sem_deslocar_as_outras():
    linhas, avisos = a.ligar(ITENS, [_print("outro"), _print("outro"), _print("créditos")])
    assert [l.recorte for l in linhas] == [None, b"r"]
    assert len(avisos) == 1 and "1-COISA FEITA" in avisos[0]


def test_contagem_diferente_avisa():
    linhas, avisos = a.ligar(ITENS, [_print("outro"), _print("créditos")])
    assert len(linhas) == 2 and linhas[1].recorte is None
    assert any("A lista tem 2 músicas, mas as provas têm 1" in aviso for aviso in avisos)


def test_provas_em_word_param_no_a_confirmar():
    from docx import Document
    from PIL import Image

    doc = Document()
    for cor in ("red", "blue"):
        imagem = io.BytesIO()
        Image.new("RGB", (40, 20), cor).save(imagem, "PNG")
        doc.add_paragraph().add_run().add_picture(imagem)
    doc.add_heading("A confirmar antes de usar", level=1)
    imagem = io.BytesIO()
    Image.new("RGB", (40, 20), "green").save(imagem, "PNG")
    doc.add_paragraph().add_run().add_picture(imagem)
    saida = io.BytesIO()
    doc.save(saida)
    prints = a.prints_das_provas("Provas.docx", saida.getvalue())
    assert [Image.open(io.BytesIO(p)).getpixel((0, 0)) for p in prints] == [(255, 0, 0), (0, 0, 255)]


def test_word_no_formato_da_peticao():
    from docx import Document
    from PIL import Image

    imagem = io.BytesIO()
    Image.new("RGB", (437, 208), "black").save(imagem, "PNG")
    linhas = [a.LinhaDaTabela(ITENS[0], imagem.getvalue()), a.LinhaDaTabela(ITENS[1], None)]
    doc = Document(io.BytesIO(a.montar_docx(linhas)))
    tabela = doc.tables[0]
    assert len(tabela.rows) == 2
    esquerda = tabela.rows[0].cells[0]
    assert [p.text for p in esquerda.paragraphs] == ["1-Música: COISA FEITA", "", "Interpretada por: Zeca Lima"]
    assert esquerda.paragraphs[0].runs[1].bold and esquerda.paragraphs[0].runs[0].font.name == "Bookman Old Style"
    figuras = tabela.rows[0].cells[1]._tc.xpath(".//wp:extent")
    assert len(figuras) == 1 and abs(int(figuras[0].get("cx")) - 1980000) < 1000  # 5,5 cm
    assert not tabela.rows[1].cells[1]._tc.xpath(".//wp:extent")


@pytest.mark.skipif(sys.platform != "win32", reason="o leitor de texto é o do Windows")
def test_leitor_do_windows_acha_a_janela(tmp_path):
    from PIL import ImageDraw, ImageFont

    imagem = _tela(True)
    desenho = ImageDraw.Draw(imagem)
    fonte = ImageFont.truetype("arial.ttf", 16)
    desenho.text((752, 553), "Compositores", fill="white", font=fonte)
    desenho.text((752, 593), "Zeca Lima, Fulano de Tal", fill="white", font=fonte)
    conteudo = io.BytesIO()
    imagem.save(conteudo, "PNG")
    try:
        prints = a.ler_prints([conteudo.getvalue()])
    except Exception as e:  # leitor indisponível nesta máquina
        pytest.skip(f"leitor do Windows indisponível aqui: {e}")
    assert prints[0].tipo == "créditos" and prints[0].recorte
