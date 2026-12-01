"""Tabela da Amazon: o quadro da petição com cada música da lista e o recorte da janela "Créditos" do aplicativo.

Na petição contra a Amazon Music, depois da lista com os links, o escritório põe uma tabela de duas colunas: à
esquerda "N-Música: TÍTULO" e "Interpretada por: Fulano"; à direita, um recorte pequeno do print da janela de créditos
do aplicativo (o título "Créditos", o rótulo "Compositores" e os nomes, ou "Créditos Indisponíveis").

Entram a lista da petição (.docx) e as provas do aplicativo (o Word ou o PDF que a coleta gera). Nas provas, cada
música tem os seus prints na ordem da lista: o menu da faixa e, depois, a janela de créditos. O app lê cada print com o
leitor de texto do Windows, separa os de créditos dos de menu, liga cada música da lista ao seu grupo de prints, pela
ordem, e recorta a janela. Para conferir a ligação, procura o título da música no print do menu (a lista de faixas do
álbum aparece atrás do menu).
"""

import io
import re
from dataclasses import dataclass

from cantor.matching import normalizar

from .tabela_obras import FONTE, imagens_de, ler_textos, png

LARGURAS_DXA = (4811, 4812)  # as duas colunas da tabela da petição (A4 em pé, margens de 2 cm)
LARGURA_DO_RECORTE_CM = 5.5
ROTULOS = ("compositor", "letrista", "autor", "songwriter", "composer", "lyricist", "writer")
ITENS_DO_MENU = ("reproduzir a proxima", "adicionar a fila", "adicionar a playlist", "compartilhar musica",
                 "reproduzir musicas semelhantes", "fazer download")
A_CONFIRMAR = "a confirmar antes de usar"
# O recorte, medido nos prints de 1920 px de largura da petição feita à mão: margem em volta do texto da janela
_MARGEM_LADO, _MARGEM_EM_CIMA, _MARGEM_EMBAIXO, _LARGURA_MINIMA = 22, 38, 48, 437


@dataclass
class ItemDaLista:
    n: int
    obra: str
    interprete: str


@dataclass
class PrintDaAmazon:
    tipo: str = ""  # "créditos" ou "outro" (o menu da faixa, em geral)
    texto: str = ""  # tudo o que o leitor leu, normalizado (para achar o título da música no print do menu)
    linhas: list | None = None
    recorte: bytes | None = None  # só nos de créditos: a janela, em PNG
    miniatura: bytes | None = None  # só nos outros: o print pequeno, para a pessoa conferir


@dataclass
class LinhaDaTabela:
    item: ItemDaLista
    recorte: bytes | None = None
    menu: bytes | None = None  # miniatura do print do menu da mesma música
    titulo_no_menu: bool | None = None  # o título da música aparece no print do menu? (None: sem print de menu)


# ---------------------------------------------------------------- lista da petição


def _texto(elemento, qn) -> str:
    return "".join(t.text or "" for t in elemento.iter(qn("w:t"))).strip()


def itens_da_lista(conteudo: bytes) -> list[ItemDaLista]:
    """As músicas da lista da petição (.docx), na ordem: número, título e intérprete. A parte "A confirmar antes de
    usar" fica de fora. Dois formatos:

    - "N-Música: TÍTULO" e "Interpretada por: Fulano" (a lista que o app gera e a da petição, numa célula ou em
      parágrafos soltos, também numa linha só);
    - a tabela feita à mão: "Nº | título (e, na linha de baixo da mesma célula, o intérprete) | link".

    Número repetido vale a primeira vez: a petição inteira também serve de lista (a tabela de prints repete os números
    da lista com links)."""
    import docx
    from docx.oxml.ns import qn

    corpo = docx.Document(io.BytesIO(conteudo)).element.body
    itens: dict[int, ItemDaLista] = {}
    atual = None
    for elemento in corpo.iter(qn("w:p"), qn("w:tr")):
        if elemento.tag == qn("w:tr"):
            celulas = elemento.findall(qn("w:tc"))
            if len(celulas) >= 2 and re.fullmatch(r"\d+", _texto(celulas[0], qn)):
                linhas = [_texto(p, qn) for p in celulas[1].iter(qn("w:p"))]
                linhas = [l for l in linhas if l]
                if linhas and not re.match(r"^\d+\s*-\s*M[uú]sica:", linhas[0]):
                    n = int(_texto(celulas[0], qn))
                    interprete = re.sub(r"^Interpretad[ao] por:\s*", "", linhas[1]) if len(linhas) > 1 else ""
                    itens.setdefault(n, ItemDaLista(n, linhas[0], interprete))
            continue
        texto = _texto(elemento, qn)
        if normalizar(texto).startswith(A_CONFIRMAR):
            break
        achado = re.match(r"^(\d+)\s*-\s*M[uú]sica:\s*(.+?)(?=\s+https?://|\s+Interpretad[ao] por:|$)", texto)
        if achado:
            atual = None
            n = int(achado[1])
            if n not in itens:
                atual = itens[n] = ItemDaLista(n, achado[2].strip(), "")
            texto = texto[achado.end():]
        interprete = re.search(r"Interpretad[ao] por:\s*(.+)$", texto)
        if interprete and atual is not None and not atual.interprete:
            atual.interprete = interprete[1].strip()
    return list(itens.values())


# ---------------------------------------------------------------- provas


def prints_das_provas(nome: str, conteudo: bytes) -> list[bytes]:
    """Os prints das provas (Word, PDF, imagens ou .zip), na ordem, só a parte firme: a página "A confirmar antes de
    usar" e o que vem depois ficam de fora."""
    minusculo = nome.lower()
    if minusculo.endswith(".docx"):
        import docx
        from docx.oxml.ns import qn

        documento = docx.Document(io.BytesIO(conteudo))
        partes = documento.part.related_parts
        prints = []
        for paragrafo in documento.element.body.iter(qn("w:p")):
            if normalizar(_texto(paragrafo, qn)).startswith(A_CONFIRMAR):
                break
            prints += [partes[b.get(qn("r:embed"))].blob for b in paragrafo.iter(qn("a:blip")) if b.get(qn("r:embed")) in partes]
        return prints
    imagens = imagens_de(nome, conteudo)
    if minusculo.endswith(".pdf"):  # uma imagem por página: corta na página que separa a parte a confirmar
        import pypdfium2 as pdfium

        documento = pdfium.PdfDocument(conteudo)
        try:
            for numero, pagina in enumerate(documento):
                if numero < len(imagens) and A_CONFIRMAR in normalizar(pagina.get_textpage().get_text_range()):
                    return imagens[:numero]
        finally:
            documento.close()
    return imagens


def _linhas_da_janela(linhas: list[dict]) -> list[dict]:
    """As linhas da janela de créditos: do primeiro rótulo ("Compositores"...) para baixo, as que começam na mesma
    coluna e vêm logo embaixo umas das outras. [] se o print não tem a janela."""
    rotulo = next((l for l in sorted(linhas, key=lambda l: l["y0"]) if normalizar(l["texto"]).startswith(ROTULOS)), None)
    if rotulo is None or any(normalizar(l["texto"]).startswith(ITENS_DO_MENU) for l in linhas):
        return []
    altura = max(rotulo["y1"] - rotulo["y0"], 8)
    janela = [rotulo]
    for linha in sorted((l for l in linhas if l["y0"] > rotulo["y0"]), key=lambda l: l["y0"]):
        if abs(linha["x0"] - rotulo["x0"]) > 1.5 * altura:
            continue
        if linha["y0"] - janela[-1]["y1"] > 3.5 * altura:
            break
        janela.append(linha)
    return janela


def _topo_do_titulo(imagem, rotulo: dict) -> int | None:
    """Onde começa o título "Créditos" (branco, em negrito) acima do rótulo, ou None se não há nada claro ali. O leitor
    do Windows não lê esse título; ele é achado pelos pixels claros numa faixa acima do rótulo, longe do botão de
    fechar (que fica à direita)."""
    import numpy as np

    altura = max(rotulo["y1"] - rotulo["y0"], 8)
    x0, x1 = int(rotulo["x0"] + 7 * altura), int(rotulo["x0"] + 23 * altura)
    y0, y1 = int(max(0, rotulo["y0"] - 8.5 * altura)), int(rotulo["y0"] - altura)
    if y1 <= y0:
        return None
    faixa = np.asarray(imagem.convert("L").crop((x0, y0, x1, y1)))
    claras = np.where((faixa > 200).sum(1) >= 2)[0]
    return y0 + int(claras[0]) if len(claras) else None


def recorte_da_janela(imagem, linhas: list[dict]):
    """O recorte da janela de créditos (título, rótulo e nomes), ou None se o print não tem a janela."""
    janela = _linhas_da_janela(linhas)
    if not janela:
        return None
    rotulo, escala = janela[0], imagem.width / 1920
    titulo = _topo_do_titulo(imagem, rotulo)
    topo = (titulo if titulo is not None else rotulo["y0"] - 68 * escala) - _MARGEM_EM_CIMA * escala
    esquerda = rotulo["x0"] - _MARGEM_LADO * escala
    direita = max(esquerda + _LARGURA_MINIMA * escala, max(l.get("x1", l["x0"]) for l in janela) + _MARGEM_LADO * escala)
    base = janela[-1]["y1"] + _MARGEM_EMBAIXO * escala
    caixa = (max(0, int(esquerda)), max(0, int(topo)), min(imagem.width, int(direita)), min(imagem.height, int(base)))
    return imagem.crop(caixa)


def ler_prints(arquivos: list[bytes], ao_avancar=None, por_vez=4) -> list[PrintDaAmazon]:
    """Lê cada print com o leitor do Windows: o de créditos sai com o recorte da janela; os outros (o menu da faixa)
    com o texto, para conferir o título da música, e uma miniatura."""
    from PIL import Image

    prints = []
    for inicio in range(0, len(arquivos), por_vez):
        imagens = [Image.open(io.BytesIO(c)).convert("RGB") for c in arquivos[inicio: inicio + por_vez]]
        lidas = ler_textos(imagens)
        # Sem o menu e sem a janela: o leitor às vezes pula o rótulo "Compositores" na tela inteira. Lê de novo o
        # meio da tela, ampliado 2 vezes, e devolve as posições para a tela inteira.
        de_novo = [i for i, (imagem, linhas) in enumerate(zip(imagens, lidas))
                   if not _linhas_da_janela(linhas) and not any(normalizar(l["texto"]).startswith(ITENS_DO_MENU) for l in linhas)]
        if de_novo:
            caixas = [(imagens[i].width // 4, imagens[i].height // 5, 3 * imagens[i].width // 4, 4 * imagens[i].height // 5) for i in de_novo]
            ampliadas = [imagens[i].crop(c).resize(((c[2] - c[0]) * 2, (c[3] - c[1]) * 2)) for i, c in zip(de_novo, caixas)]
            for i, c, linhas in zip(de_novo, caixas, ler_textos(ampliadas)):
                lidas[i] = lidas[i] + [{**l, "x0": c[0] + l["x0"] / 2, "x1": c[0] + l.get("x1", l["x0"]) / 2,
                                        "y0": c[1] + l["y0"] / 2, "y1": c[1] + l["y1"] / 2} for l in linhas]
        # No print do menu, a faixa da música é a linha destacada (com o ▶), na altura do 1º item do menu, e o leitor
        # costuma pulá-la na tela inteira: lê de novo essa faixa, metade esquerda da tela, ampliada 2 vezes.
        faixas = []
        for i, linhas in enumerate(lidas):
            item = next((l for l in linhas if normalizar(l["texto"]).startswith(ITENS_DO_MENU)), None)
            if item is not None:
                y = item["y0"]
                faixas.append((i, (0, max(0, int(y - 45)), imagens[i].width // 2, min(imagens[i].height, int(y + 20)))))
        if faixas:
            ampliadas = [imagens[i].crop(c).resize(((c[2] - c[0]) * 2, (c[3] - c[1]) * 2)) for i, c in faixas]
            for (i, c), linhas in zip(faixas, ler_textos(ampliadas)):
                lidas[i] = lidas[i] + [{**l, "x0": c[0] + l["x0"] / 2, "x1": c[0] + l.get("x1", l["x0"]) / 2,
                                        "y0": c[1] + l["y0"] / 2, "y1": c[1] + l["y1"] / 2} for l in linhas]
        for imagem, linhas in zip(imagens, lidas):
            recorte = recorte_da_janela(imagem, linhas)
            p = PrintDaAmazon(tipo="créditos" if recorte is not None else "outro", linhas=linhas,
                              texto=" | ".join(normalizar(l["texto"]) for l in linhas))
            if recorte is not None:
                p.recorte = png(recorte)
            else:
                miniatura = imagem.copy()
                miniatura.thumbnail((640, 360))
                p.miniatura = png(miniatura)
            prints.append(p)
        if ao_avancar:
            ao_avancar(len(prints), len(arquivos))
    return prints


def titulo_no_print(titulo: str, p: PrintDaAmazon) -> bool:
    """O título da música aparece no print (numa linha lida, com folga para erro de leitura)?"""
    from rapidfuzz import fuzz

    alvo = normalizar(titulo)
    if not alvo:
        return False
    for linha in p.linhas or []:
        texto, sem_parentese = normalizar(linha["texto"]), normalizar(re.sub(r"[(\[].*", "", linha["texto"]))  # "(Ao Vivo)"
        if fuzz.ratio(alvo, texto) >= 75 or fuzz.ratio(alvo, sem_parentese) >= 75 or (len(alvo) >= 6 and alvo in texto):
            return True
    return False


def ligar(itens: list[ItemDaLista], prints: list[PrintDaAmazon]) -> tuple[list[LinhaDaTabela], list[str]]:
    """Cada música da lista com os seus prints, pela ordem. Cada print que não é de créditos (o menu) começa uma
    música; o de créditos fecha a música em curso. Devolve as linhas e os avisos."""
    grupos: list[list[PrintDaAmazon]] = []
    for p in prints:
        if p.tipo != "créditos" or not grupos or any(q.tipo == "créditos" for q in grupos[-1]):
            grupos.append([p])
        else:
            grupos[-1].append(p)
    avisos = []
    if len(grupos) != len(itens):
        avisos.append(f"A lista tem {len(itens)} músicas, mas as provas têm {len(grupos)} músicas ({len(prints)} prints, "
                      f"{sum(p.tipo == 'créditos' for p in prints)} da janela de créditos). A ligação foi feita pela "
                      "ordem e pode estar deslocada: confira as linhas marcadas abaixo.")
    linhas = []
    for item, grupo in zip(itens, grupos + [[]] * max(0, len(itens) - len(grupos))):
        creditos = next((p for p in grupo if p.tipo == "créditos"), None)
        menu = next((p for p in grupo if p.tipo != "créditos"), None)
        linha = LinhaDaTabela(item, creditos.recorte if creditos else None, menu.miniatura if menu else None,
                              titulo_no_print(item.obra, menu) if menu else None)
        if creditos is None:
            avisos.append(f"{item.n}-{item.obra}: sem o print da janela de créditos. A célula ficou vazia.")
        linhas.append(linha)
    return linhas, avisos


# ---------------------------------------------------------------- Word


def montar_docx(linhas: list[LinhaDaTabela]) -> bytes:
    """A tabela no formato da petição: A4 em pé, margens de 2 cm, duas colunas com borda, Bookman Old Style 10 com
    espaçamento 1,15; à esquerda "N-Música: TÍTULO" (o título em negrito), uma linha em branco e "Interpretada por:";
    à direita o recorte com 5,5 cm de largura."""
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, Twips

    doc = Document()
    secao = doc.sections[0]
    secao.page_width, secao.page_height = Cm(21.0), Cm(29.7)
    for lado in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(secao, lado, Cm(2.0))
    tabela = doc.add_table(rows=0, cols=2)
    tabela.autofit = False
    propriedades = tabela._tbl.tblPr
    bordas = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borda = OxmlElement(f"w:{lado}")
        for chave, valor in (("val", "single"), ("sz", "6"), ("space", "0"), ("color", "000000")):
            borda.set(qn(f"w:{chave}"), valor)
        bordas.append(borda)
    propriedades.append(bordas)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    propriedades.append(layout)
    for coluna, largura in zip(tabela.columns, LARGURAS_DXA):
        coluna.width = Twips(largura)

    def paragrafo(celula, primeiro=False):
        p = celula.paragraphs[0] if primeiro else celula.add_paragraph()
        p.paragraph_format.space_after, p.paragraph_format.line_spacing = Pt(0), 1.15
        return p

    def texto(p, conteudo, negrito=False):
        run = p.add_run(conteudo)
        run.font.name, run.font.size, run.bold = FONTE, Pt(10), negrito
        run._element.rPr.rFonts.set(qn("w:eastAsia"), FONTE)

    for linha in linhas:
        esquerda, direita = tabela.add_row().cells
        for celula, largura in zip((esquerda, direita), LARGURAS_DXA):
            celula.width = Twips(largura)
        p = paragrafo(esquerda, primeiro=True)
        texto(p, f"{linha.item.n}-Música: ")
        texto(p, linha.item.obra.upper(), negrito=True)
        paragrafo(esquerda)
        texto(paragrafo(esquerda), f"Interpretada por: {linha.item.interprete}")
        p = paragrafo(direita, primeiro=True)
        if linha.recorte:
            p.add_run().add_picture(io.BytesIO(linha.recorte), width=Cm(LARGURA_DO_RECORTE_CM))
    saida = io.BytesIO()
    doc.save(saida)
    return saida.getvalue()
