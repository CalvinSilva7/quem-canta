# Contexto do projeto

Estado em 16/10/2026, versão 0.5.52. Escrito para quem assume o projeto sem ter acompanhado a construção: o que
existe, o que foi validado e onde, o que deu errado e por quê, e o que está pendente.

Este arquivo é público. Não traz nome de cliente, de música nem de artista; os casos reais usados nos testes ficam
em anotações privadas do dono do projeto.

## 1. O que o app faz

Seis abas, independentes (as duas últimas, as tabelas da petição, estão nas seções 4.2 e 4.2.1):

1. **Buscar intérpretes.** Entra o relatório do ECAD (PDF, ou planilha com título e compositor). Sai uma planilha
   de duas colunas, obra e intérprete. Em preto, o intérprete de que o app tem certeza; em vermelho, o que ele só
   supõe (sem legenda na planilha: a frase "Em vermelho: o app não tem certeza…" saiu a pedido do dono em
   21/10/2026; a explicação fica na tela). Obra sem intérprete achado sai com a segunda coluna em branco. Usa Deezer e depois Apple Music, sem
   navegador e sem print. A planilha vai para o compositor conferir.
2. **Coleta de prints.** Entram o relatório e a planilha de intérpretes **conferida pelo compositor** (obrigatória:
   sem ela o botão de coletar não aparece). Para cada par obra + intérprete, o app acha a gravação em cada
   plataforma marcada, lê o crédito de compositor, classifica e tira o print. Saem a planilha de obras (formato do
   escritório), a lista da petição (.docx) e as provas por plataforma, num zip. As provas vêm em PDF e também em
   Word (decisão do dono, 14/10/2026), com as mesmas páginas, para quem precisa editar. Desde 21/10/2026 (pedido do
   dono, para todas as plataformas) cada página tem **só o print**: sem número, música ou intérprete em cima. A
   ordem é a da lista da petição, que traz o número, a música, o intérprete e o link; a parte "A confirmar antes de
   usar" continua separada por uma página própria, e o motivo de cada uma fica na lista (C1, C2...) e na planilha.
3. **Réplica (ECAD)** e 4. **Réplica (ISWC)** (0.5.50). Depois que a outra parte responde à petição, o escritório
   manda a réplica com prints do Ecadnet e do ISWC Network das obras da petição. Entram o relatório analítico e as
   listas da petição (.docx); saem os prints e um PDF único por site. Ver a seção 4.1.

O app roda no computador de quem usa (Windows, no escritório). Não há servidor. A instalação é por máquina
(`Instalar.cmd`) e a atualização é pelo botão "Procurar atualização".

## 2. Onde está cada coisa

| Arquivo | Papel |
|---|---|
| `creditos_app.py` | A tela (Streamlit): as duas abas, o andamento, o botão de atualização, "Recomeçar do zero" |
| `creditos/pipeline.py` | O motor: `executar()` roda as plataformas pedidas; um `coletar_<plataforma>` para cada |
| `creditos/classificador.py` | Decide o status de cada gravação a partir do crédito exibido |
| `creditos/interpretes.py` | A busca de intérpretes, a planilha em preto e vermelho, a leitura da planilha conferida |
| `creditos/saida.py`, `provas.py` | Planilha de obras, lista da petição e provas (PDF e Word) |
| `creditos/juntar.py` | Junta planilhas de obras de coletas feitas em separado, pela obra e pelo intérprete (nunca pela posição) |
| `creditos/captura.py`, `tela.py` | O print: faixa de carimbo, SHA-256, ficha `.json`; a foto do monitor inteiro |
| `creditos/navegador.py` | O Chromium do app (Playwright): ritmo, sinais de bloqueio, perfil com sessão guardada |
| `creditos/deezer.py`, `apple.py`, `ytmusic.py`, `spotify.py`, `tidal.py` (com `tidal_api.py`), `amazon.py`, `amazon_app.py`, `claro.py`, `palco.py`, `vagalume.py` | Um coletor por plataforma |
| `creditos/cdp.py` | Conversa direta com a porta de depuração do aplicativo da Amazon (o Playwright não conecta nele) |
| `creditos/ecad.py`, `ubc_pdf.py`, `ubc.py` | Leitura do relatório: do ECAD em PDF, da UBC em PDF (o `ecad.ler_pdf` escolhe pelo cabeçalho das obras) e em planilha |
| `creditos/filtro.py` | O filtro do que pode sair do computador |
| `creditos/andamento.py` | Barra de progresso e a tarefa em segundo plano (uma por vez) |
| `creditos/resultado.py` | A própria tarefa grava o resultado no disco ao terminar, ou o parcial se parar |
| `creditos/disco.py` | Gravação de cache sem arquivo pela metade; cache ilegível é descartado e lido de novo |
| `creditos/atualizacao.py`, `empacotar.py`, `versao-publicada.json` | A atualização dos apps instalados |
| `creditos/replica.py` | Réplica: a janela do navegador do app numa linha própria, o cruzamento lista da petição × relatório, o PDF dos prints |
| `creditos/tabela_obras.py`, `tabela_amazon.py` | As tabelas da petição: a de obras (relatório, ISWC, Ecadnet) e a da Amazon (lista + recorte da janela de créditos) |
| `creditos/selo.py` | Coleta por selo: as músicas de um artista creditadas a um selo, os prints, a planilha de fonogramas e o quadro de álbuns |
| `creditos/ecadnet.py`, `iswc.py` | Réplica: endereço e conferência da página no Ecadnet; o Chrome do ISWC, o PDF da página e a junção dos PDFs |
| `cantor/`, `app.py` | Primeira versão do projeto (achar o cantor de uma planilha). Ainda é usada: `cantor.matching` |

Dados de quem usa: `Documentos\Quem Canta\casos\<compositor>\<plataforma>\` (leituras em `leituras\*.json`, prints
`.png` com `.html` e `.json` ao lado). As sessões da Claro e da Deezer ficam em `Documentos\Quem Canta\perfil-claro`
e `perfil-deezer`, fora dos casos; a do Ecadnet em `perfil-ecadnet` e o Chrome do ISWC em `perfil-iswc-chrome`.
Os prints da réplica ficam em `casos\<compositor>\ecadnet\` e `iswc\`, e os PDFs únicos na pasta do caso.
O resultado de cada rodada (planilha de intérpretes; planilha de obras e `.zip` das provas) fica em
`casos\<compositor>\resultado\`, com data e hora no nome, e "PARCIAL" quando a rodada parou no meio. Erros das
tarefas, com o traceback, vão para `Documentos\Quem Canta\erros.log`.
Variáveis: `QUEMCANTA_DADOS` (pasta de dados), `QUEMCANTA_DB` (banco do `cantor`, usado nos testes),
`QUEMCANTA_DEV` (mostra o campo "quantas obras", só para teste).

## 3. Como classificar (resumo)

- **Firme** entra na contagem da petição e no PDF. **A confirmar** (`revisar=True`) fica fora dos dois e aparece
  em amarelo, com o motivo.
- Homônimo provável, medley e título aproximado nunca são firmes.
- Aviso de bloqueio procurado no texto da página ignora os títulos e intérpretes do caso (0.5.45): uma obra cujo
  título era igual a um dos avisos parava a coleta do Spotify sempre na mesma faixa, e parecia bloqueio por volume.
  Antes de concluir "a plataforma bloqueou", ver o motivo gravado na aba Resumo e em que faixa parou.
- Crédito que traz só o primeiro nome do nome artístico do compositor conta como creditado (decisão do dono em
  13/10/2026, 0.5.40): não é violação nem vai para "a confirmar". Não vale para o sobrenome sozinho, para o primeiro
  nome do nome civil, nem para nome de menos de quatro letras.
- Título com grafia diferente da do cadastro (uma letra que seja) fica "a confirmar", com print. Decisão do dono em
  13/10/2026: não tolerar letra no título, porque o funcionário tem de conferir sempre. A tolerância de uma letra vale
  só para o nome do intérprete conferido. Desde a 0.5.39, título com grafia diferente e medley, quando têm print,
  entram na parte "A confirmar antes de usar" da lista e do PDF; a homônima provável (sem print) fica só na planilha.
- **Intérprete conferido pelo compositor** (veio da planilha): crédito só com outros nomes é violação firme.
  Decisão do dono: o compositor já disse que aquele intérprete gravou a obra dele.
- Nome artístico de uma palavra seguido de sobrenome que o relatório não traz é "variante a confirmar", e não
  crédito errado. O dono pode cadastrar o nome em "Outros nomes artísticos do titular".
- **Karaokê fica fora da coleta do YouTube Music** (decisão do dono em 15/10/2026, 0.5.48): vídeo com "karaokê" no
  título não é aberto, não tem print e não entra na lista nem no PDF; o resumo diz quantos foram deixados de fora.
  Se a própria obra tem "karaokê" no título, a palavra não conta. Cover, playback e parecidos continuam entrando
  (só vão para o fim da fila de cada intérprete).
- O que a plataforma escreve no lugar dos nomes ("Créditos indisponíveis", "Desconhecido") não é nome de autor:
  a faixa fica sem créditos.

## 4. Estado de cada plataforma

"Validado" quer dizer: comparado com o gabarito do escritório (planilha preenchida à mão e documento com os prints).

| Plataforma | Como acha a gravação | Print | Situação |
|---|---|---|---|
| Deezer | API pública, sem navegador | 2 por música, logado na conta (decisão do dono, 14/10/2026): o menu da faixa com "Consulte créditos musicais" destacado, um clique antes, e o painel de créditos; **com a música tocando** (pedido do dono, 27/10/2026) | Leitura validada (sem login). Print logado com a música tocando testado no Windows em 27/10/2026, conta real, 3 faixas: 6 prints certos, 38 s; de novo em 28/10/2026 (2 faixas, as duas tocando no print). Publicado na 0.5.70. A sessão é reconhecida pelo cookie `arl`; visitante não o tem (conferido) |
| Apple Music | API do iTunes e página do álbum | Fora da coleta de prints (decisão do dono) | Só na busca de intérpretes. Recusa buscas (403/429) em relatório grande |
| YouTube Music | Busca do site | Menu da faixa | Validado com três gabaritos (no terceiro, Mac, 0.5.38: 29 de 31 links; os 2 restantes saem "a confirmar" por grafia do título). Intérprete conferido vale com uma letra de diferença e, se a busca mostra os músicos no lugar da banda, o app consulta o canal do vídeo (oEmbed público, só o código do vídeo sai); tela inteira validada no Windows |
| Spotify | Busca do site (cada consulta também na forma enxuta) | Janela "Créditos" | Validado no Mac e no Windows (0.5.36): 10 de 10 e 4 de 4. As leituras anteriores à 0.5.35 podiam trazer violação falsa |
| Tidal | API oficial pelo ISRC da Deezer (0.5.51); sem as chaves, a busca do site (fraca) | Tocador com a aba "Créditos" (prévia de 30 s, sem login); clipes: lista para o print à mão (0.5.52) | Coleta real de um caso (Windows, 16/10/2026): 161 gravações, 154 álbuns, 10 de 10 prints, 16 min, sem bloqueio. Antes: 3 de 13 |
| Amazon (aplicativo) | Busca do site, depois o aplicativo de desktop | 2 por música: menu com "Créditos" e janela de créditos | Validado no Windows: 9 de 9 e 5 de 5. Na 0.5.51, 10 de 10 refeitas certas (ver seção 5: o menu do álbum) |
| Amazon (site) | As mesmas faixas do aplicativo, só as que vieram sem o titular nele | Menu da faixa, sem item de créditos, com a música tocando: o tocador, no pé da página, mostra a música e o cantor | Funciona; a busca acha poucas faixas. Desde a 0.5.49 não roda sozinho (ver abaixo) |

**Amazon é uma escolha só** (decisão do dono em 15/10/2026, 0.5.49), como o escritório faz à mão: primeiro o
aplicativo de desktop em todas as músicas; depois, só para as que vieram sem o titular no aplicativo (sem créditos
ou crédito de outros), o print do menu da mesma faixa no site, que não tem tela de créditos. Saem duas pastas de
provas, "Amazon Music (aplicativo)" e "Amazon Music (site)". Sem o aplicativo (Mac, ou programa não instalado), o
site não fotografa nada: não dá para saber quais músicas estão sem o titular. `coletar_amazon_completa`.
| Claro Música | Lista de músicas da busca, logado; página do artista como último recurso | Álbum com o menu da faixa e o cartão "Informações e créditos" | Validado no Windows: 5 de 6 (a sexta é link errado no gabarito) |
| Palco MP3 | Caixa de busca do site | Página da música; 2º print (página de créditos) quando o site corta a linha | Validado no Windows com gabarito de 2026: 3 de 3 e 5 de 6. Com o gabarito de 2024 diverge, porque o site mudou |
| Vagalume | Site de letras | Fora da coleta de prints (decisão do dono) | Código mantido, não exposto na tela |

### 4.1 Réplica (0.5.50)

**Cruzamento.** A réplica só precisa das obras da petição. As listas da petição (.docx; pode ser
mais de uma, a mesma música entra uma vez) dão os títulos, e só a parte firme: "A confirmar antes de usar" fica de
fora. Dois formatos de lista (0.5.53): a que o app gera ("N-Música: TÍTULO") e a tabela feita à mão no Word
("Nº | obra, com o intérprete na linha de baixo da mesma célula | link"). Lista sem nenhuma obra reconhecível dá erro
na tela (antes ficava em silêncio, com 0 obras).

**Título escrito de outro jeito** (decisão do dono, 20/10/2026: "se está no relatório e na lista, entra"). O ECAD
cadastra com título alternativo entre parênteses, sem artigo, com "MTG" de montagem, com parêntese cortado ou com
letra trocada. `replica.cruzar` tenta, em ordem: título igual; uma das formas igual (`_formas_do_titulo`); uma
forma começando pela outra; formas quase iguais (`SEMELHANCA_MINIMA` 0,85). Vale a primeira regra que achar alguma
obra, e entram todas que ela achar. A tela lista os que entraram por aproximação, para conferir na hora do print.
Num caso real (82 títulos, relatório de 1.135 obras): antes 74 títulos, agora os 82 (8 por aproximação).
 O relatório dá o código da obra (endereço no Ecadnet) e o ISWC. O cruzamento é pelo título
(`_titulo_base`): título com mais de um cadastro no relatório (mesma música cadastrada por associações diferentes,
em geral marcada BL/DU) traz todos os cadastros. São páginas diferentes no Ecadnet (autores e percentuais mudam),
por isso entram todos; quem decide qual vai na réplica é o jurídico.

**Ecadnet** (aba "Réplica (ECAD)"). A pessoa abre a janela do navegador do app e faz o login nela (o Ecadnet
recusa navegador sem janela, "Access Denied"). O app abre a página de cada obra pelo código, sem busca. Botões
(decisão do dono, 16/10/2026): **Fotografar** não muda de obra (às vezes são dois ou três prints da mesma, rolando
a página); **Próxima obra →** passa para a seguinte e já abre a página dela. O print é sempre o do monitor inteiro,
com a data e a hora do relógio do Windows (obrigatório, decisão do dono): sem ele, o print é descartado e a tela
pede para tentar de novo. O print sai sem a faixa de carimbo (pedido do dono); os dados dela ficam no `.json`, e o
monitor é achado pela posição que a janela informa. "Juntar os prints em PDF": uma página por print (A4 deitado),
na ordem da fila, com os prints da última rodada de cada obra (até 3 minutos antes do mais recente; prints de
testes anteriores ficam de fora). O Ecadnet não mostra cadastros pendentes de identificação ou em conflito ("Não há
resultados nesta busca"): o app avisa na hora e deixa fotografar essa tela como registro. Testado no Windows
pelo dono, com login real em dois dias seguidos (a sessão fica guardada).

**Busca alternativa na Socinpro** (0.5.55; pedido do jurídico e decisão do dono, 20/10/2026). Quando a obra não
aparece no Ecadnet (raro), a Socinpro às vezes tem o cadastro, e o print dela vai como prova complementar. Não é para
coletar sempre: fica num expander da aba "Réplica (ECAD)", para a obra da vez. A consulta
(`associado.socinpro.org.br/portal-web/pages/public/consulta.xhtml`) é pública, mas pede o reCAPTCHA a cada
pesquisa e o resultado não tem endereço próprio. Por isso (`creditos/socinpro.py`), como no ISWC, o app usa o Google
Chrome da pessoa (perfil `perfil-socinpro-chrome`, porta 9341): preenche o título (sem o que vem entre parênteses,
busca "Começando com"), clica em Pesquisar, espera a pessoa resolver o "não sou um robô" e clicar em Validar (até 3
minutos), acha a linha pelo código ECAD OBRA (o mesmo do relatório) e abre os detalhes. "Fotografar na Socinpro"
confere que os detalhes abertos são do mesmo código, traz a janela para a frente e tira o print do monitor inteiro
(obrigatório, como no Ecadnet). O print é guardado na pasta do Ecadnet, com a etapa dele e a plataforma "Socinpro"
na ficha. Desde a 0.5.59 (pedido do dono) os prints da Socinpro têm lista própria (↑ ↓ ✕) e PDF próprio,
"Socinpro - <titular>.pdf": não se misturam com os do Ecadnet, que continuam em "Ecadnet - <titular>.pdf". Termos de uso da Socinpro: proíbem copiar, baixar e
distribuir sem consentimento; o jurídico já fazia esses prints à mão para o processo, e o aval sobre os termos é do
jurídico. Testado: o preenchimento e a verificação no site real (uma pesquisa); a tabela, a abertura dos detalhes e
o print numa página de imitação com a mesma estrutura, no Chrome real. Não testado: o caminho inteiro com o
reCAPTCHA resolvido (a tabela de resultados de verdade). 0.5.56: no primeiro teste do dono, com o reCAPTCHA resolvido,
o app achou a obra pelo código ECAD e abriu os detalhes sozinho; mas "Abrir" e "Fotografar" ficavam apagados (a tela
os desenhava antes de o Chrome abrir). Agora ficam sempre clicáveis e avisam se o Chrome não estiver aberto.
0.5.57 (pedido do dono: "muito botão, a pessoa se perde"): só dois botões. **Buscar na Socinpro** pesquisa, espera o
"não sou um robô" e abre a obra; se a pesquisa já está na tela (verificação ou resultados), não pesquisa de novo, só
espera e abre. **Fotografar na Socinpro** tira o print. Fechar o Chrome é no X da própria janela.
0.5.58: na segunda obra, os resultados da primeira continuavam na tela e o Buscar não pesquisava de novo (procurava o
código novo nos resultados velhos: "a obra não está nos resultados" para qualquer música). Agora só aproveita a
pesquisa da tela se o título no campo de busca for o desta obra (`pesquisa_desta_obra`). Também visto no teste do
dono: o reCAPTCHA travou uma vez (o Verificar não ia); recarregar a página resolveu. Causa não confirmada.
UBC: consulta web em ubc.org.br/ferramentas/consulta-web (título, titular, intérprete; reCAPTCHA na própria página,
antes do Pesquisar). Feita na 0.5.60 (pedido do dono), no mesmo modelo.

**Busca alternativa na UBC** (0.5.60, pedido do dono). As duas associações agora usam o mesmo motor
(`creditos/consulta_web.py`, classe `ConsultaWeb`); `socinpro.py` e `ubc_web.py` só têm o endereço, a porta do Chrome
(9341 e 9342), o rótulo do código ECAD nos detalhes e os três scripts da página (preencher, ler a tela, abrir a obra).
Na UBC o "não sou um robô" vem antes do Pesquisar: o app preenche o título (página em React: `value` nativo + evento
`input`, senão o site não vê o texto), espera o reCAPTCHA preencher `g-recaptcha-response` e clica em Pesquisar uma
vez só; acha a linha pela coluna ECAD (`cdObraEcad`) e clica no botão "Detalhes" do fim da linha; confere o "ECAD" da
janela "Detalhes da Obra". A estrutura da tabela e dos detalhes saiu do código da própria página (o resultado de
verdade só aparece com a verificação resolvida). Testado: no site real, o preenchimento e a verificação pendente;
numa imitação, a tabela, os detalhes e a sequência verificação → Pesquisar → resultados → detalhes. Não testado: o
resultado de verdade. Lista e PDF próprios: "UBC - <titular>.pdf". Enquanto a verificação está na tela, o app olha a
página a cada 2 s (antes 1 s, nas duas associações).

**Ordem e exclusão dos prints** (pedido do dono, 20/10/2026, Ecadnet e ISWC). A lista "Prints … já tirados" mostra
exatamente o que vai no PDF único, na ordem dele, com ↑ ↓ e ✕ em cada linha. A ordem escolhida fica em
`ordem.json` na pasta do site (`replica.em_ordem`/`mover`); print novo, ainda não mexido, entra depois, na ordem da
fila. ✕ (`remover_print`) não apaga: move a ficha e os arquivos para a subpasta `removidos` (são provas; engano se
desfaz trazendo de volta). Continuam valendo as regras de antes: no ISWC, o PDF mais recente de cada obra; no
Ecadnet, a última rodada de cada obra e só obras da fila.

**Zoom do navegador** (0.5.53). O jurídico diminui o zoom (Ctrl -) para caber mais na tela, e o print falhava
("janela coberta" / "não está à vista"). Duas causas: o zoom muda `innerWidth` e `devicePixelRatio`, mas não
`screenX` nem `outerWidth` (`captura.posicao_da_pagina` agora acha o nível de zoom e a escala do Windows); e, abaixo
de 100%, o print do Playwright sai maior que a janela, com a página num canto e o resto branco (sem carimbo, o print
vem do próprio Chrome por CDP, `_print_da_pagina`, certo em qualquer zoom). Testado no Windows (escala 100%) com
zoom de 50%, 67%, 80%, 100%, 125% e 150%, janela maximizada e solta. Falta testar com o Windows em 125% ou 150%.

0.5.61: no computador de um colega (monitor diferente), o print falhava com zoom de 67% ("algo por cima"); até 75%
funcionava. Aqui, com monitores iguais em escala 100%, 67% sempre funcionou: a conta que transforma a posição que o
navegador informa em pixels do monitor não vale com qualquer monitor (escala do Windows, monitores de escalas
diferentes). Agora (`captura.janela_da_pagina` + `tela.retangulo_da_janela`) o app pergunta ao próprio Windows onde a
janela está, em pixels de verdade; para não confundir com outra janela aberta na mesma página, a página ganha por um
instante um título único, que volta ao normal antes do print. A conta antiga fica de reserva, e por último o app
procura a página até 12 pixels em volta. Testado aqui forçando a conta a errar 150 px: o app acha a página pela janela
com 50% e 67%, maximizada e solta, nos dois monitores. Quando o print falha, o print da página e as medidas ficam em
`ecadnet/diagnostico/` (os últimos 10). Falta o teste no computador do colega.

**ISWC Network** (aba "Réplica (ISWC)"). O "não sou um robô" recusa o navegador do app (Playwright), e os termos
só permitem consulta manual. Por isso o app abre o **Google Chrome** da pessoa, com um perfil só dele
(`perfil-iswc-chrome`) e uma porta local de depuração (9339), maximizado no monitor em que o app não está. A
pessoa resolve o captcha; o app só abre o link de resultado (`/search?iswc=`), na mesma aba a cada obra, e salva a
página em PDF quando ela clica em **Salvar PDF**. O PDF tem de sair igual ao Ctrl+P feito à mão (decisão do dono):
A3, com data, título, endereço e "1/1" do próprio Chrome (`Page.printToPDF`). O site monta o resultado em linhas
("ISWC:", "Original Title:", nomes completos) só em janela de até 1024 px; maximizada, vira tabela e corta os
nomes. Na hora de salvar, o app faz a página se comportar como numa janela de 1000 px, também durante a impressão
(as regras de CSS por largura e o `matchMedia`), e desfaz depois. "Juntar os PDFs": uma página por obra, a mais
recente. A junção usa o `pypdfium2`, que vem com o pdfplumber: a atualização do app não instala biblioteca nova.
Testado no Windows com o captcha resolvido à mão e 5 obras reais; posições do texto iguais às do PDF feito à mão
(diferença menor que 1 pt).
29/10/2026, pedido do dono: além do PDF único, **"Gerar o ZIP (um PDF por obra)"** → `ISWC - <titular> (um PDF por
obra).zip` na pasta do caso, com as mesmas obras e a mesma ordem do PDF único (↑ ↓ valem), cada uma como
`01 - TÍTULO (T-xxx.xxx.xxx-x).pdf`. O PDF entra como foi salvo (mesmo SHA-256 da ficha). Os dois botões ficam.

### 4.2 Tabela de obras (29/10/2026; liberada para todos na 0.5.74, 03/11/2026)
Foi publicada escondida na 0.5.73 (só com `QUEMCANTA_DEV`), por causa dos erros conhecidos abaixo. Revistos, o dono
mandou liberar: na 0.5.74 a aba está em `ETAPAS` para todos.
Aba **Tabela de obras** (`creditos/tabela_obras.py`): o Word que o escritório montava à mão, com uma linha por obra e
4 colunas (obra, recorte do relatório analítico, do ISWC e do Ecadnet), no formato do modelo (A4 deitado, margens de
1,27 cm, Bookman Old Style 10, larguras 2262/3355/4017/5989 dxa, cada recorte na largura útil da coluna). Entram o
relatório (o PDF enviado lá em cima), os PDFs do ISWC (um, vários ou o .zip da Réplica ISWC) e os prints do Ecadnet
(Word, PDF, imagens ou .zip). Decisões do dono: as linhas são as obras do ISWC, na ordem do relatório e **com o título
do relatório**; obra sem print do Ecadnet fica com a célula vazia.
- Relatório e ISWC são PDFs com texto: a obra é achada pelo ISWC e o recorte sai do próprio PDF (pypdfium2), em alta
  resolução. No relatório: a linha da obra (Courier-Bold) e os nomes dos titulares (Courier-Oblique), da coluna ISWC
  em diante, **até o nome do cliente** (a linha com o código do titular do cabeçalho; decisão do dono, como na
  maioria das linhas feitas à mão); se o cliente está na página seguinte, ela entra num 2º recorte. No ISWC: o quadro do resultado, de
  "ISWC:" até a divisória antes de "IP Name Number".
- Relatório **reimpresso** ("Imprimir > Microsoft Print to PDF"; achado em 30/11/2026, caso de 242 obras): o Windows
  troca os nomes das fontes por "CIDFont+F1…F6" e nem a descrição da fonte diz o que é negrito ou itálico. A contagem
  do topo funcionava (só olha o texto), mas a tabela dava "não achei obras no relatório". Agora, sem Courier no PDF,
  o papel de cada fonte sai do que ela escreve: a dos ISWCs é a da linha da obra, a da palavra "ISWC" do cabeçalho é a
  dos rótulos, e a que mais aparece na coluna NOME é a dos nomes. No caso real: 242 obras, todas até o cliente.
- Ecadnet são prints de tela: o leitor de texto **do Windows** (Windows.Media.Ocr pelo PowerShell; nada instalado) lê
  o alto do print ampliado 3x. O endereço `.../obras-musicais/<n>` traz o **CÓD. OBRA do relatório**: é a ligação
  principal; depois o ISWC (1 dígito de tolerância) e o título. Print sem a barra azul = continuação (página rolada)
  do anterior. Recorte: da barra azul até a última divisória cinza que tem branco logo embaixo (a barra de tarefas e o
  fundo do site são cinza sem branco embaixo). A tela mostra cada print com a obra ligada, para trocar se precisar.
- Teste com um caso real do escritório: 50 obras iguais às da tabela feita à mão, 59 prints ligados certo (41 obras
  com Ecadnet, 9 sem, 6 continuações, 13 prints de obras fora do ISWC), leitura em ~45 s. Diferenças: o título (o
  modelo usava a grafia do Ecadnet); recorte do relatório igual em 45 de 50 (em 4 a tabela à mão pegou todos os
  titulares, fora do padrão, e em 1 colou o recorte de outra obra).
- **Os 3 "erros conhecidos" de 29/10, revistos em 03/11/2026 com o gabarito do 2º caso (75 obras):**
  1. Título longo cortado: era o próprio relatório, que corta o título na coluna. **Corrigido:** quando o título do
     relatório é o começo do "Original Title" do ISWC, vale o do ISWC, sem acento (`titulo_completo`).
  2. Ecadnet "não ligado": **não era erro.** Os prints eram de outras obras do relatório (outro código e outro ISWC,
     título parecido: "Distribuidora De Bebida" x "...Bebidas"); a tabela à mão colou o print errado. O app liga pelo
     código e deixa a célula vazia.
  3. As 11 obras a mais: têm print no PDF do ISWC. Regra do dono (03/11): primeiro as obras do relatório, depois o
     ISWC; **sem print do ISWC a obra sai da tabela**; sem Ecadnet fica vazia. Então as 11 entram.
- Comparação com o gabarito (03/11): das 64 linhas da tabela à mão, 39 iguais, 19 com o mesmo conteúdo (a mão usou
  um print do Ecadnet com a tela reduzida; o app, o print e o rolado), e 6 em que a tabela à mão errou (Ecadnet ou
  relatório de outra obra, ISWC faltando, recorte passando do cliente). O recorte do relatório que corta letras do
  pseudônimo é igual no gabarito: não mexer.
- Liberada na 0.5.74 (03/11/2026), por decisão do dono.
- **Lista da petição (26/11/2026, decisão do dono):** campo opcional na aba. Com a lista, só as obras dela entram,
  **na ordem do relatório**; o cruzamento é o da Réplica (`replica.cruzar`, pelo título). Avisa o título da lista que
  o relatório não tem, a obra da lista sem ISWC ou sem o PDF do ISWC (fica fora) e o título ligado por aproximação.
  A leitura da lista (`replica.titulos_da_lista`) passou a aceitar também a tabela à mão **sem a coluna do número**
  ("obra / intérprete(s) | link(s)"), que antes dava 0 obras. Testado com uma lista real de 85 obras (85 lidas); o
  filtro, só com dados inventados (sem o relatório e o ISWC daquele caso).

### 4.2.1 Tabela da Amazon (01/12/2026, pedido do dono; publicada na 0.5.81)
Aba **Tabela da Amazon** (`creditos/tabela_amazon.py`): o quadro que a petição contra a Amazon Music traz depois da
lista com os links. Duas colunas, A4 em pé, margens de 2 cm, larguras 4811/4812 dxa, borda simples, Bookman Old Style
10, espaçamento 1,15: à esquerda "N-Música: **TÍTULO**", linha em branco, "Interpretada por: Fulano"; à direita o
recorte da janela "Créditos" do aplicativo (título, "Compositores" e os nomes), com 5,5 cm de largura. Só isso é
automatizado (decisão do dono); o logo que a petição põe acima da tabela continua à mão.
- Entram a **lista da petição** (.docx: a que a coleta gera ou a própria petição; número repetido vale a primeira vez,
  porque a petição repete os números na tabela de prints; "A confirmar antes de usar" fica de fora) e as **provas do
  aplicativo** (Word ou PDF da coleta; para na página "A confirmar antes de usar"). O relatório lá em cima só dá o nome
  do arquivo e a pasta do caso.
- Cada print é lido pelo leitor do Windows (o mesmo da Tabela de obras, que passou a devolver também onde a linha
  termina, `x1`). Print de créditos = tem o rótulo "Compositores" (ou letrista, autor…) e não tem itens de menu. O
  leitor **não lê o título "Créditos"** (negrito branco no fundo escuro): o recorte se apoia no rótulo e acha o título
  pelos pixels claros acima dele. O leitor às vezes pula o rótulo na tela inteira (4 de 80 no caso real): o print sem
  menu e sem janela é lido de novo, só o meio da tela, ampliado 2x.
- Ligação: cada print que não é de créditos (o menu) começa uma música; o de créditos fecha a música em curso. Contagem
  diferente da lista vira aviso. Conferência: o título da música é procurado no print do menu (a lista de faixas do
  álbum aparece atrás do menu), ignorando "(Ao Vivo …)". O leitor costuma pular a faixa destacada (a do ▶, na altura
  do 1º item do menu): essa faixa é lida de novo, ampliada 2x. Sem isso, um 2º caso real dava 2 avisos falsos em 57.
- Teste com um caso real (Windows, 01/12/2026): petição com 80 músicas, provas com 160 prints. As 80 ligadas, 80
  recortes, título achado no menu nas 80, leitura em ~1 min. Comparado com a tabela feita à mão: mesmo conteúdo em 75; nas
  outras 5 a tabela à mão usou o recorte de outra música (nomes de compositor onde o print real diz "Créditos
  Indisponíveis"). 2º caso real (01/12/2026): lista de 57, provas com 114 prints, as 57 ligadas, título achado nas 57,
  ~50 s. A tela foi usada pelo dono no Windows com esse 2º caso.

### 4.2.2 Coleta por selo (15/12/2026, pedido do dono; publicada na 0.5.82, as outras quatro plataformas na 0.5.83)
Aba **Coleta por selo** (`creditos/selo.py`). Outro tipo de caso: o cliente é o **artista** (intérprete), e a ação é
contra o **selo** que pôs as gravações dele nas plataformas. Não usa o relatório do ECAD (a aba é tratada antes do
envio do relatório). Entram o artista, o selo como aparece no crédito (mais de um nome com ";"), o código do
registrante no ISRC (opcional, as 5 primeiras letras) e a discografia informada pelo cliente em Word (opcional, só
para conferir: linhas com ano). A coleta é **por música** (decisão do dono): cada música do artista com o selo vira
uma linha e um print, e cada plataforma segue o padrão de print que a coleta de prints já usa. Músicas de outros
artistas do selo não entram.
- **Onde o selo aparece:** Deezer, só no rodapé da página do álbum, "(C) 1997 Selo / (P) 1997 Selo"
  (`COPYRIGHT` e `PRODUCER_LINE` no estado da página; a página da faixa e a janela de créditos não mostram). Apple
  Music, no rodapé do álbum, "℗ 1997 Selo" (o campo `copyright` da API do iTunes). Spotify, na janela "Créditos",
  bloco "Fontes: 2000 Selo". YouTube Music mostra só "Metadados fornecidos por" (o distribuidor): o selo está na
  descrição do vídeo da faixa no youtube.com ("Provided to YouTube by … / ℗ 2000 Selo"; a linha "Music Publisher" é a
  editora, não conta). Tidal, no fim da página do álbum, "(C) 1999 Selo". Amazon Music (site, sem login), no fim da
  página do álbum, "℗© 2005 Selo". Claro Música, no campo "Gravadora" do cartão de informações da faixa (só logado).
  As quatro entraram na 0.5.83 (15/12/2026).
- **Como cada uma acha as músicas:** a partir dos títulos que a Deezer mostra com o selo. YouTube: aba "Músicas" da
  busca do YouTube Music (janela própria, fechada antes de abrir a da leitura: o Playwright não aceita duas na mesma
  linha), e a descrição lida no youtube.com. Amazon: busca de músicas do site, num navegador à parte (a música só toca
  no Google Chrome). Claro: busca pelo título, com o perfil logado (como na coleta de prints); sem login a fila para
  com o aviso. Tidal: **só pela API com as chaves**, pelo ISRC de cada música do selo na Deezer; a busca do site deu
  "não sou um robô" ao navegador do app em 15/12/2026 (a página do álbum abre normalmente). Sem as chaves, o Tidal fica
  de fora com aviso.
- **Prints novos:** YouTube, o título do vídeo, o canal e a descrição contornada. Amazon, o fim da página do álbum
  com a música tocando; a faixa "Ouça Grátis" fica fixa por cima do fim da página, e uma folga em branco depois da
  linha "℗©" deixa levá-la ao meio da tela (como na Claro). Tidal, o fim da página do álbum com a prévia tocando.
  Claro, o print do cartão que a coleta de prints já tirava.
- Spotify, YouTube e Claro não dizem de quem é o álbum: o mesmo álbum lido na Deezer diz se é coletânea
  (`completar_pela_deezer`).
- **Achar as músicas (Deezer):** a lista de álbuns do artista na API **não traz** os álbuns antigos de selo; a
  busca simples não traz as coletâneas. Por isso: discografia + busca pelo nome + busca "artista + título" de cada
  música; depois as coletâneas pela página de cada faixa (o estado traz, em `ISRC.data`, todos os álbuns com a mesma
  gravação) e pela busca das outras edições de cada série ("Vol. N"). Álbum cujo endereço devolve outro álbum já lido é
  descartado sem aviso. As séries de coletânea que a Apple achou e a Deezer não são procuradas de novo na Deezer.
- **Apple:** API do iTunes (≈20 consultas por minuto: uma a cada 3 s), busca de álbuns no Brasil e nos EUA e busca
  por música só dos títulos que a Deezer mostra com o selo, uma vez por título. Álbum só na loja dos EUA sai marcado.
- **Classificação:** "do selo" só com o nome do selo lido no crédito (palavra inteira); outro titular no crédito =
  "outro titular"; crédito vazio, erro ou música que a plataforma lista mas não deixa tocar ("não disponível no seu
  país") = "verificar manualmente", com o print, fora das provas numeradas. ISRC do registrante com outro titular na
  tela vira aviso.
- **Prints:** Deezer e Apple, a página do álbum com a música tocando (a prévia, na Apple, que toca sem login) e o
  rodapé do selo contornado; a Deezer usa o perfil logado da coleta de prints. Spotify, a janela "Créditos" (o print
  que já existia). Print já tirado é reaproveitado (`_prints_do_selo.json` em cada pasta).
- **Saída:** "Relatório de Fonogramas.xlsx" (abas Fonogramas, Gravações, Álbuns, Avisos, Resumo), "Quadro de
  álbuns.docx" (copia a formatação do quadro da petição: cabeçalho azul 0070C0 em Bookman Old Style, corpo em Verdana
  8,5; colunas álbum, ano, faixas, UPC, provas "Dz 01–13 · Ap … · Sp …"; coletâneas em tabela própria) e, por
  plataforma, a lista da petição e as provas em PDF e Word. Provas numeradas na ordem Deezer, Apple, Spotify; em cada
  uma, os álbuns do artista por ano e depois as coletâneas.
- Teste com um caso real (Windows, 15/12/2026, sem login na Deezer): a busca achou na Deezer 12 álbuns do artista com
  184 faixas do selo (o quadro da petição tinha 11 com 159; o 12º estava, segundo a petição, só na Apple dos EUA) e 28
  coletâneas com 33 faixas; na Apple, 11 álbuns e 48 coletâneas. Prints tirados de verdade: 2 na Deezer, 3 na Apple, 8
  no Spotify; na 0.5.83, 7 no YouTube, 2 na Amazon (com Chrome) e 1 no Tidal (faixa achada pela página, sem chaves:
  **a busca pela API não foi testada**). Claro: só conferido que, sem login, a fila para com o aviso (**a leitura do
  campo "Gravadora" não foi testada**). **A coleta inteira não foi rodada** (são horas, por causa do ritmo de uma
  página a cada 5 a 10 s).

- **0.5.84 (16/12/2026): Amazon e Tidal que não rodaram, e o YouTube Music.** Na coleta completa de 15/12 (outro
  computador, 0.5.83, ~3 h) o Tidal ficou de fora porque o arquivo `chaves-tidal.txt` não estava na pasta de dados
  daquele computador (lá é `C:\Quem Canta`), e a Amazon leu 0 músicas sem aviso. Causa na Amazon: o site está
  trocando de versão e, **por sessão do navegador**, às vezes vem a nova (sem os componentes `music-*`): a busca lista
  as músicas como links "/tracks/<faixa>?do=play", sem o álbum; o álbum lista as faixas como botões com o título e
  "Faixa N" (com o mouse por cima, "Reproduzir faixa N"; tocando, "Pausar faixa N"), sem o código da faixa; a linha
  "℗© 2001 Selo" continua no fim. Num teste aqui, 5 de 9 sessões vieram na versão nova. Agravantes: a busca vazia
  ficava guardada (a 2ª rodada repetiu o "nada" em 5 s) e o aviso "Chrome não instalado" saía sem o navegador ter
  aberto. Corrigido: `AmazonWeb(layout_novo=True)` (só a coleta por selo) lê as duas versões (a faixa achada no site
  novo é aberta pela página dela, que tem o link do álbum; no álbum novo, a faixa é a única linha com o mesmo título,
  senão "verificar manualmente"; toca pelo "Reproduzir faixa N" e confere "Pausar faixa N" com o tempo do áudio
  andando); busca vazia não é guardada (vale para a coleta de prints também); "nenhuma busca trouxe música" vira
  aviso; o aviso do Chrome só sai se o navegador abriu. **A coleta de prints (menu da faixa na Amazon pelo site) ainda
  não lê a versão nova**: nela, a busca do site novo não traz candidato.
- Título com ou sem artigo no começo ("O Baile..." numa plataforma, "Baile..." na outra) é a mesma música (`mesmo_titulo`,
  nas buscas do Spotify, Amazon, Claro e YouTube).
- **YouTube Music (pedido do dono, 16/12/2026):** quando a música tem o item "Créditos", a janela "Créditos da música"
  traz "Metadados de música fornecidos por: 2007 Selo" (foto do dono). Plataforma própria (`ytmusic`, sigla "Ym",
  pasta `youtube-music`), com os mesmos vídeos que a busca do YouTube acha; a leitura e o print são os da coleta de
  prints (`ytmusic.YouTubeMusic.ler`, janela de créditos, música pausada). Sem o item de créditos ou com erro:
  "verificar manualmente".
- A barra de progresso da aba seguia uma ordem diferente da coleta: os prints da Apple (no meio) faziam a barra pular
  para "Prints", e a Amazon aparecia como concluída sem ter rodado. Agora segue a ordem de `_executar`, e "Prints" é o
  da Deezer.
- Teste real (Windows, 16/12/2026, o caso de 15/12, Deezer limitada a 2 álbuns, janela escondida, 35 min): Amazon 22
  músicas, 17 com o selo e print, todas com a música tocando, todas na **versão nova** do site (a antiga não apareceu
  nessa sessão; ela foi validada na 0.5.83); YouTube Music 44, 34 com o selo e print, 3 de outro titular, 3 sem o item
  de créditos e 4 em que o player não confirmou a faixa; Tidal (pela API, com as chaves) 55, 43 com o selo e print e 12
  "verificar manualmente" (a linha da faixa não apareceu na página do álbum em 30 s).

### 4.3 Desligar no fim da coleta e o registro da coleta (0.5.73, 03/11/2026)
Pedido do dono: o pessoal deixa o computador ligado à noite para a coleta, e ele tem de desligar sozinho no fim.
`creditos/desligamento.py`, ligado pela caixinha **Desligar o computador quando a coleta terminar** (Coleta de prints).
- Desliga **também quando a coleta para no meio** (erro, captcha, pedido de parada): decisão do dono. Antes de pedir, a
  coleta já gravou o resultado (completo ou parcial) na pasta `resultado` do compositor.
- **Forçado** (decisão do dono): `shutdown /s /f /t 300`. Com `/t` maior que 0 o Windows já força; o `/f` explícito só
  deixa claro. Um Word sem salvar é fechado sem perguntar: por isso o aviso amarelo ao marcar a caixinha. No modo
  normal, um programa com algo sem salvar seguraria o PC ligado na tela "este programa está impedindo o desligamento".
- 5 minutos para cancelar: botão **Cancelar o desligamento** na tela (`shutdown /a`) ou o próprio aviso do Windows.
- O pedido sai da **linha da coleta** (`Tarefa.ao_terminar`, em `andamento.py`), não da tela: funciona com a aba do
  navegador fechada.
- Toda coleta (com ou sem a caixinha) acrescenta um bloco a `resultado/Registro da coleta.txt`: horário, versão,
  plataformas, situação, onde parou, arquivos gravados, avisos de cada plataforma, traceback do erro e se o Windows
  aceitou o desligamento. É o arquivo que a pessoa manda quando algo dá errado. A busca de intérpretes não registra
  nem desliga.
- O `shutdown` responde na página de código do console: lido com `encoding="oem"`, senão os acentos saem trocados.
- Testado no computador de desenvolvimento: uma coleta de 2 músicas com a caixinha marcada gravou a planilha e o
  .zip, escreveu o registro e pediu o desligamento (aceito pelo Windows); depois, cancelado com `shutdown /a`.
- Também na 0.5.73: o teste do tocador da Amazon pelo site falhava de vez em quando no Windows. Com a espera zerada
  no teste, `time.monotonic() > limite` às vezes ainda era falso (o relógio do Windows anda de ~15 ms em ~15 ms) e o
  laço pedia mais uma leitura do tocador; agora é `>=`.

## 5. Erros que custaram tempo, e a causa de cada um

Vale ler antes de mexer na plataforma correspondente.

**Print e captura**
- *Print tirado sem a tela certa aberta.* Na Deezer o menu abre com animação; o clique no item de créditos saía
  cedo demais, o painel não abria, a página rolava e o print era tirado assim mesmo. Regra: só fotografar depois
  de conferir que o painel ou a janela está de fato por cima (`document.elementFromPoint`), e tentar de novo.
- *Menus escondidos na página.* O aplicativo da Amazon guarda na página uma lista de playlists invisível, com
  itens parecidos com os do menu da faixa. O app leu essa lista e concluiu "sem créditos". Regra: ler só o que
  está à vista, e reconhecer o menu por itens que só ele tem.
- *O menu do álbum no lugar do menu da música* (Amazon, aplicativo; corrigido na 0.5.51). Quando o álbum não abria,
  a busca do aplicativo pegava o resultado da seção "Álbuns" com o mesmo nome. O menu do álbum não tem "Créditos" e
  virou "sem créditos" falso em 10 músicas de um caso; refeitas, 9 traziam o titular no crédito. Regras: menu com
  "Compartilhar álbum" nunca vale; na busca, só a seção "Músicas"; o álbum que não abre de primeira abre depois de
  voltar ao início e esperar (segunda tentativa). Leitura guardada com menu de álbum é refeita.
- *Aba de créditos do Tidal que demora.* O tocador às vezes leva até 12 s para mostrar os créditos, às vezes fica
  vazio até trocar de aba e voltar. Com 2 s de espera, 4 de 9 prints falhavam. Agora: espera até 12 s, troca de aba
  e volta, e recarrega a faixa uma vez; o print só sai com a aba carregada (ela sempre mostra "Lançamento" e
  "Gravadora") e com os mesmos autores da página do álbum. Na 0.5.51, a música sem créditos era fotografada antes de
  a aba abrir (nenhum autor esperado = nenhum autor na tela vazia): o print saía com a capa. Print guardado com a aba
  vazia é refeito.
- *Lista de clipes do Tidal incompleta* (0.5.52). A API entrega os clipes de um artista em páginas de 20; o endereço
  da página seguinte vem codificado ("page%5Bcursor%5D") e era reenviado codificado de novo, e a API devolvia sempre
  a primeira página. Cada artista mostrava só 20 clipes, repetidos. Corrigido (o cache antigo, `_clipes.json`, é
  ignorado; o novo é `_clipes_v2.json`).
- *Navegador antigo.* O aplicativo da Amazon embute um Chromium velho: `?.` e `??` derrubam o script inteiro. Há
  um teste que proíbe essa escrita nos scripts usados ali.
- *Carimbo escurecido.* Janela modal (créditos do Spotify) fica numa camada acima de tudo e escurece a faixa de
  carimbo. O print de tela inteira acha a janela pela linha vermelha do carimbo e desistia. O carimbo agora entra
  na mesma camada, como popover.
- *Carimbo cobrindo o que importa.* Na Tidal ele cobria a aba "Créditos"; o tocador é empurrado para baixo durante
  a captura.
- *Menu que não cabe na tela.* Na Claro o menu abre para baixo; na última faixa do álbum o item de informações
  ficava fora. Esticar a página deixava o print ilegível no PDF. Solução: levar a faixa para o alto da tela, com um
  espaço em branco depois da lista, e **não rolar de novo logo antes do clique** (fecha o menu).
- *Página que troca de música.* No Palco MP3 alguns endereços levam para outra música em menos de um segundo.
  Bloquear o autoplay não segura. Fica como "indisponível", com o motivo.
- *Print reaproveitado.* Com a tela inteira marcada, o app reaproveitava print guardado sem a foto do monitor.
  Agora só serve o print feito nesse modo; o outro é refeito.
- *PDF com um print por música.* No aplicativo da Amazon, no Palco e na Deezer a prova são dois; ver `TODOS_OS_PRINTS`.
  Na Deezer, print antigo só do painel não é reaproveitado: a música é fotografada de novo, com o menu.

- *Papéis lidos como blocos.* No Spotify, "Autores • Letrista" embaixo de um nome são dois papéis da mesma pessoa.
  O app adivinhava os blocos pela ordem dos textos, tomava "Letrista" por título e cortava a lista de autores: deu
  **violação falsa com o compositor na tela**. A página agora informa o que é título, nome e papel. Lição: não
  inferir a estrutura pela ordem do texto quando a página tem marcação; e conferir o print contra a classificação.
- *Página que troca de música, de novo.* No Palco MP3 a página existe, mas o tocador pula e ela troca junto. O que
  funciona: desligar a execução de scripts pelo navegador (`Emulation.setScriptExecutionDisabled`), na mesma
  janela, só naquela leitura. O que não funciona: segunda janela (cobre o print de tela inteira) e recusar os
  arquivos de script (o site os serve de um cache próprio; passou no Mac e falhou no Windows). Depois disso a
  busca seguinte precisa de uma página nova.
- *Página que confere aos poucos.* A página de créditos do Palco mostra "16 de 20 etapas" e pode ficar parada aí.
  Esperar enquanto avança; parada por uns 20 segundos, fotografar e anotar a etapa.

**Achar a gravação**
- *Palavras que quebram a busca.* No Spotify, "feat" e o "e" das duplas na consulta escondem a faixa; sem eles
  ela vem em primeiro lugar (`_consulta_enxuta`). Só foi aplicado ao Spotify; pode valer para outras.
- *Comparação de nomes por plataforma.* O Spotify usava uma comparação mais antiga e descartava duplas. Todas
  devem usar a mesma: `mesmo_artista`, `_nome_dentro`, `_mesma_grafia` e, para o intérprete conferido,
  `_palavra_do_nome`.
- *Grafia do intérprete.* "e" e "&", letra dobrada ("Beltrano"/"Beltranno") já são tolerados (`_mesma_grafia`).
  Letra a mais no meio do nome ("Tiago"/"Thiago") ainda não: é a principal causa de música não achada no
  Palco MP3.
- *Título escrito por quem publicou.* No Palco e no YouTube o título traz número de faixa, nome do artista, ano,
  "®", "- Compositor…". `_titulo_do_video` limpa parte disso.
- *Limite de nomes.* A Tidal procurava só os 8 primeiros nomes, começando pelos do próprio compositor.
- *Título comum demais.* A busca devolve 200 músicas e a do intérprete não está entre elas (Claro). Último recurso:
  a página do artista.
- *Claro lenta (12/11/2026, decisão do dono; versão 0.5.76).* Medido em 4 casos guardados no computador de
  desenvolvimento: o último recurso abria mais da metade das páginas da coleta (no maior caso, 2.647 páginas para
  134 faixas; num caso médio, 1.112 páginas para 61 faixas, cerca de 2 horas). Agora abre no máximo 4 álbuns por
  artista (antes 10), os com o nome da música primeiro, e para na primeira faixa achada (antes 2 por intérprete).
  Nos casos medidos, 70% das faixas achadas por esse caminho estavam nos 4 primeiros álbuns; as páginas de álbum
  caem para menos da metade. Quando não acha e sobram álbuns sem abrir, a coleta avisa "Confira à mão" (nunca vira
  "sem créditos"). Testado só em teste automático; falta conferir o tempo numa coleta real no Windows.
- *Claro: ler direto na lista da busca (12/11/2026, recusado pelo dono).* A lista da busca tem o mesmo menu da
  faixa com "Informações e créditos", e o cartão abre por cima dela (visto no site logado: cerca de 4 s por faixa,
  sem abrir a página do álbum, contra 9,9 s mais uma página). Cortaria uma página por faixa, mas o print sairia
  com a lista da busca atrás, e não a página do álbum. O dono decidiu manter o print do álbum.
- *Pausa da Claro (pendente).* Entre páginas é de 4 a 7 s, abaixo da regra de 5 a 10 s. Corrigir deixa a coleta
  mais lenta; espera decisão do dono.
- *Endereço de álbum.* O álbum achado no site da Amazon nem sempre abre no aplicativo; aí o app usa a busca do
  próprio aplicativo. Os endereços de álbum do site deixam a tela do aplicativo vazia: não usar.

**Classificação e saída**
- *Relatório em planilha sem código.* Todas as obras ficavam com o código em branco e eram tratadas como uma só.
  Cada linha ganha um identificador local.
- *"A confirmar" sumia do PDF.* Hoje o PDF tem uma segunda parte, "A confirmar antes de usar", com o print e o
  motivo de cada uma (C1, C2...). A contagem da petição continua só com as firmes.
- *Nome junto ou separado.* "Di Tal" e "DiTal" são o mesmo nome artístico, e não grafia errada.
- *Texto do site no lugar do nome.* "Adicionar composição" (Palco) e "Créditos indisponíveis" (Amazon) não são autores.
- *Gabarito também erra.* Um link do gabarito apontava para outra música. Conferir o link antes de concluir que o
  app errou.
- *Plataforma muda.* O Palco MP3 passou a preencher compositores a partir de bases de direitos autorais; músicas
  que eram violação no gabarito de 2024 hoje trazem o compositor, às vezes no meio de dezenas de nomes de obras
  homônimas.

**Operação**
- *Pasta temporária.* O sistema limpou o ambiente virtual no meio de uma busca de mais de 4 horas. Tudo que dura
  fica em pasta fixa.
- *Substituição de trecho por marcador.* Um corte de arquivo entre dois marcadores pegou o marcador errado e
  duplicou 230 linhas da tela. Conferir o `git diff --stat` depois de edição grande.
- *Perfil em uso.* A janela de login da Claro aberta impede a coleta de abrir o mesmo perfil. Vira aviso
  (`PerfilEmUso`) e só a Claro para. Vale igual para a Deezer: só os prints dela param.
- *Amazon vazia em toda coleta completa* (0.5.73 e 0.5.74; corrigido na 0.5.75, 05/11/2026). O navegador da Amazon
  pelo site (o Chrome, para a música tocar) abria um segundo `sync_playwright()` com o navegador comum (Spotify,
  Tidal, Palco MP3) ainda aberto, na mesma linha de execução. O Playwright recusa ("It looks like you are using
  Playwright Sync API inside the asyncio loop") e todas as buscas falharam: numa coleta real, 515 buscas e 0
  gravações, no aplicativo e no site (os dois usam a busca do site). O teste de sexta (30/10) rodou só a Amazon, com
  3 faixas, e o navegador comum nem abriu. Regra: um Playwright por linha de execução; outro navegador aberto ao
  mesmo tempo usa `Navegador(junto_de=...)`. `tests/test_navegador.py` abre os dois de verdade (invisíveis) e
  reproduz o erro. Conferido numa coleta real, Spotify + Amazon (2 obras): 12 + 5 + 2 gravações, prints do site com
  a música tocando.
- *Coleta "que não rodou".* Várias vezes o zip recebido era o da rodada anterior: o app não tinha sido fechado e
  aberto depois da atualização, ou reaproveitou leituras. Conferir a hora dos arquivos dentro do zip.
- *Aviso de atualização.* O `versao-publicada.json` passa por um cache de cerca de 5 minutos no GitHub.
- *N/A em música que a plataforma achou (21/10/2026).* Na planilha de um compositor, músicas apareciam com "N/A" no
  Spotify mesmo tendo sido achadas lá. Cada plataforma escreve o intérprete de um jeito ("Fulano e Beltrano" ×
  "Fulano & Beltrano", "Cantor Fulano" × "Fulano Cantor", três artistas em ordens diferentes), e a aba Obras fazia
  uma linha por grafia: a plataforma que achou ficava na linha vizinha e a outra linha mostrava N/A. Agora a linha
  é por artistas (`saida.chave_do_interprete`: separa por e/&/vírgula/feat, ignora a ordem e "cantor"/"oficial");
  aparece a grafia mais usada. Na planilha real: 143 linhas viraram 119.
- *Música da Deezer na lista da petição sem print (21/10/2026).* Algumas faixas não têm "Consulte créditos musicais"
  no menu "…" (o menu vai de "Ouvir em seguida" a "Reportar um problema"). O app esperava o item, dava erro, descartava
  o print do menu e a música (corretamente sem crédito) ia para a lista sem prova; o escritório tirou o print à mão.
  Agora `abrir_creditos_da_deezer` reconhece o menu aberto sem o item (`MenuSemCreditos`, com o menu ainda aberto) e a
  prova é esse print, um só (etapa `menu_sem_creditos`, também reaproveitado nas coletas seguintes). Testado com
  navegador falso; falta conferir no site numa coleta real.
- *Intérprete que nem foi aberto no Spotify (21/10/2026).* Numa obra com 12 intérpretes conferidos, o último saía
  "N/A" no Spotify, embora a música estivesse lá (e no Deezer, na Claro e na Amazon). O Spotify abria no máximo 8
  faixas por OBRA: as versões ao vivo de dois intérpretes gastaram as 8 vagas e os outros nem foram abertos, sem
  aviso. Agora são 4 por intérprete (os mesmos artistas escritos de jeitos diferentes contam juntos) e 40 por obra,
  e o que o limite cortar vira aviso no Resumo. YouTube, Amazon, Claro e Palco já limitavam por intérprete; nas três
  últimas o limite subiu de 2 para 3 faixas por intérprete (a 3ª versão, ao vivo ou acústica, ficava de fora sem
  aviso) e o corte também vira aviso.
- *Coluna colada de outra planilha (21/10/2026).* Uma planilha veio com os links do Palco MP3 (e do Deezer) nas obras
  erradas e com o fim da coluna vazio. Não era o app: a planilha tinha só YouTube e Spotify coletados (abas Gravações
  e Resumo) e foi salva de novo à mão depois; as colunas Deezer e Palco foram coladas de outra coleta. Cada coleta
  monta as linhas com o que achou (uma obra com 5 intérpretes numa e 1 na outra), então colar pela posição desloca
  tudo. Solução: "Juntar planilhas de coletas feitas em separado" (`creditos/juntar.py`), que remonta a aba Obras a
  partir da aba Gravações de cada planilha, pela obra e pelo intérprete. Para conferir uma planilha suspeita: as
  plataformas da aba Gravações e o rodapé da aba Obras dizem o que o app de fato coletou.

**Tarefa em segundo plano**
- *ZIP que sumia (23/10/2026).* Quem deixava a coleta rodando e voltava depois não achava o resultado. O ZIP era
  montado só na memória da aba do navegador (`st.session_state`): PC suspenso, aba congelada pelo Chrome ou página
  recarregada levavam a sessão e o resultado junto. E, ao recarregar, a tela só reencontrava a coleta se ela ainda
  estivesse rodando. Agora a própria tarefa grava o resultado em `casos\<compositor>\resultado\`
  (`creditos/resultado.py`); ao parar (botão ou erro), grava o que as plataformas já terminadas deram, com
  "PARCIAL" no nome; e recarregar a página pega também a coleta que terminou sem ninguém olhando. PC desligado ou
  janela preta fechada no meio ainda perdem a rodada (as leituras e os prints ficam no cache).
- *"JSONDecodeError: Expecting value: line 1 column 1 (char 0)" (23/10/2026).* A busca de intérpretes de um caso
  de 501 obras parava com esse erro. O cache era gravado com `write_text`, que zera o arquivo antes de escrever: o
  app fechado nessa hora deixava um `.json` vazio, e toda rodada seguinte quebrava ao ler o álbum. O `_buscas.json`
  da Deezer, reescrito inteiro a cada busca, chega a 8 MB num caso grande. Agora a gravação é atômica
  (`creditos/disco.py`) e cache ilegível é apagado e lido de novo. A causa exata daquele caso não foi confirmada (não
  havia registro); daqui em diante o traceback vai para o `erros.log`.
- *"A coleta não terminou: DadoSensivel: percentual" (23/10/2026).* O filtro de saída barra qualquer "número%" e
  barrava também o "%" do título de uma obra ou do nome de um intérprete (títulos como "100% ..."). E, no Spotify, na
  Amazon, no Palco MP3 e no Tidal, a busca barrada derrubava a coleta inteira, em vez de só pular aquela busca. Busca barrada agora
  vira aviso, como já era no YouTube. E a regra do "%" foi tirada do filtro por completo (decisão do dono,
  23/10/2026): o relatório não traz percentual com "%", e os do cadastro ("50,00") seguem barrados pelos códigos.
- *"PermissionError: [WinError 5] Acesso negado: '..._isrc.json.NNNN.tmp' -> '..._isrc.json'" (23/10/2026, na
  0.5.67).* A gravação atômica troca o arquivo temporário pelo original, e o Windows recusa a troca quando outro
  programa está com o arquivo aberto naquele instante: o antivírus, ou o Google Drive / OneDrive sincronizando a
  pasta Documentos (as pastas do escritório aparecem com o ícone verde de sincronizado). O `_isrc.json` do Tidal é
  regravado a cada faixa, então caía nisso. Agora a troca é tentada de novo por até ~5 s; cache que mesmo assim não
  puder ser guardado não para a coleta; e cache preso na leitura não é apagado. Vale tirar a pasta
  `Documentos\Quem Canta` da sincronização.
- *Coleta inteira derrubada por uma busca (27/10/2026).* "A coleta não terminou: Error: Page.goto: net::ERR_FAILED at
  https://music.youtube.com/search?q=…": a página de UMA busca do YouTube Music não carregou e o erro derrubou a
  coleta toda, inclusive as plataformas que ainda iam rodar. A leitura de cada faixa já tratava o erro técnico; a
  busca, não. Pedido do dono: com erro, a coleta segue. Agora (`pipeline._buscar`), erro técnico na busca (do
  navegador, tempo esgotado, conexão; `_erro_tecnico`) espera 15 s e tenta de novo uma vez; falhou de novo, a consulta
  vai para o Resumo ("ERRO (não verificado)") e a obra fica **"verificar manualmente (a busca deu erro)"** naquela
  plataforma (`Coleta.obras_com_erro`), nunca "N/A". Vale para YouTube, Spotify, Amazon site, Claro e Palco.
  Bloqueio, página traduzida, falta de login e filtro de saída não são erro técnico: continuam parando a fila como
  antes. E erro que a plataforma não previu para só ela (`_sem_derrubar_as_outras`): as outras seguem e as obras
  dela saem "verificar manualmente". Testado só com navegador falso.
- *Deezer: print com a música tocando (pedido do dono, 27/10/2026).* Antes dos dois prints (menu e créditos), o app
  clica em "Ouvir" na página da faixa e espera a barra do tocador (embaixo) mostrar ESTA música tocando: o título do
  tocador igual ao do cabeçalho da página e o tempo andando (`tocar_na_deezer`). Cuidado que custou um teste: o
  tocador abre com a música da sessão anterior, e o título da aba do navegador acompanha o tocador, não a página; o
  título certo é a 1ª linha do cabeçalho (`[data-testid="masthead"]`). Anúncio antes (conta gratuita): espera, até
  90 s. Sem tocar nesse tempo, os prints saem mesmo assim (a prova do crédito não depende da música) e vira aviso no
  Resumo. O navegador do app já era mudo (`--mute-audio`): não sai som. O JSON de cada print guarda o que o tocador
  mostrava ("tocador"). Só na Deezer.
- *Amazon pelo site sem tela inteira (28/10/2026).* Numa coleta real, os 133 prints do site saíram só com a captura
  de página ("a janela do navegador não está à vista neste monitor"); em dois casos anteriores, o mesmo em parte. A
  causa: a etapa do site vem logo depois da do aplicativo de desktop, e a janela do aplicativo fica aberta no mesmo
  monitor, por cima do navegador. Agora, antes do site (só se há músicas para ele), o app minimiza a janela do
  aplicativo (`AmazonApp.sair_da_frente`), que continua aberto e logado. A janela é achada pelo nome do programa
  ("Amazon Music.exe"), não pela classe: a do aplicativo é igual à do Chrome. Minimizar testado no Windows com outro
  programa; com o Amazon Music numa coleta, ainda não.

- *Amazon pelo site: print sem o cantor (30/10/2026, pedido do dono).* No álbum, o cantor só aparece no cabeçalho, lá
  em cima; a linha da faixa só o mostra em participação ("feat."). Com a faixa mais para baixo, o print do menu saía
  sem o cantor, o que a defesa pode usar. Agora, como na Deezer, a faixa é posta para tocar antes do print
  (`AmazonWeb.tocar`): o app clica no tocar da linha e espera a barra do tocador (`#miniNPVTrackInfo`, no pé da
  página) mostrar ESTA música, com o botão de pausa e o tempo andando; o print é um só, com o menu aberto e o tocador
  mostrando música e cantor. Sem login, o site toca uma prévia de 30 s (o tempo da barra vai até 30), o bastante.
  O JSON do print guarda o tocador ("tocador" e "tocador_no_print"). Sem tocar (sem o Chrome, ou a música não
  começou em 25 s), o print sai mesmo assim e vira aviso no Resumo; leitura guardada sem a música tocando é
  fotografada de novo (`Leitura.com_o_cantor`).
  **Por que só no Google Chrome:** a música do site tem proteção contra cópia (Widevine). O Chromium do app não tem
  esse componente, e o site responde "este navegador não é mais compatível". O Chrome tem, mas o Playwright o abre
  com `--disable-component-update`, que impede o componente de carregar: foi isso que também deixou o clipe do Tidal
  preto no Chrome automatizado (seção 6). A Amazon pelo site abre agora o Chrome do computador sem essa opção
  (`Navegador(toca_musica=True)`, num navegador só dela, aberto pelo Playwright do navegador comum: `junto_de=nav`,
  0.5.75, ver seção 5); sem o Chrome instalado, abre o Chromium e avisa. Não é
  contornar bloqueio: é o Chrome com o componente que ele tem em qualquer computador.
  Tentado e descartado: diminuir o zoom (com 67% o cabeçalho continua fora e o menu abre deslocado; com 50% fica
  ilegível, e num álbum de 100 faixas não há zoom que sirva); dois prints, topo do álbum e menu (recusado pelo dono:
  tem de ser um print só); print na lista da busca, onde a linha mostra música e cantor (o dono preferiu o álbum).
  Junto, corrigido o nome do álbum, que saía em branco: a página tem dois `music-detail-header`, e o primeiro é só a
  moldura. Testado no site real, aqui (Windows, 1 monitor 1920x1080), com e sem tela inteira, num álbum de 15 faixas:
  faixas 2, 13 e 15 tocaram e saíram com o tocador. Em tela inteira, a janela do app tem de ficar na frente: com o
  Chrome da pessoa em uso por cima, o print de tela inteira falhou ("não está à vista"), como em qualquer
  plataforma. Falta: o computador do escritório (tem o Chrome?) e uma coleta completa.

**Spotify, bloco "Fontes" sem leitura (achado em 15/12/2026).** "Fontes" vem em negrito menor, não no estilo dos
títulos de bloco: o bloco e o fornecedor ("2000 Selo") ficavam de fora, e a coluna de fornecedor do Spotify vinha
vazia também na coleta de prints. O título "Fontes" agora abre o bloco pelo texto.

**Deezer, faixa sem botão de tocar.** Faixa cinza ("Esta faixa não está disponível para o seu país") não tem o botão
"Tocar": esperar por ele travava o print por 30 s. Sem login, a Deezer também cobre a página com "Quer ouvir a faixa
completa?" depois da prévia: o app fecha esse aviso antes do print.

## 6. O que foi tentado e não funciona

- **Tidal sem login.** A página de busca abre em branco e a caixa de sugestões só devolve artista famoso. Buscar
  "título + intérprete" devolve resultados sem relação.
- **Tidal com login pelo navegador do app.** A Tidal detecta a automação e bloqueia a tela de login ("acesso
  temporariamente restrito"). Não insistir nem disfarçar o navegador: é contornar bloqueio.
- **Serviço público de links entre plataformas** (a partir do link da Deezer): foi desativado.
- **Tidal pela API oficial** (0.5.51, o caminho que resolveu): developer.tidal.com, chave de app (Client ID e
  Secret, sem login de usuário), consulta `/v2/tracks?filter[isrc]=` com `include=albums`, um ISRC por vez (com
  vários, ela devolve só uma faixa por ISRC). O ISRC vem das gravações que a Deezer leu na rodada e, para as obras
  que faltarem, da busca da Deezer por título + intérprete. As chaves ficam em `chaves-tidal.txt` na pasta de dados
  (ou nas variáveis TIDAL_CLIENT_ID e TIDAL_CLIENT_SECRET), nunca no repositório. Obra sem gravação na Deezer não é
  procurada no Tidal (o resumo lista quais).
- **Clipes do Tidal** (0.5.52). Decisão do dono: quando a música tem clipe, a prova é o clipe (o tocador do vídeo
  com a aba "Créditos"). O vídeo do Tidal tem proteção contra cópia (Widevine) e só toca no Google Chrome de verdade:
  no navegador do app (Chromium) e no Chrome aberto em modo automatizado fica preto, com o aviso "problema de rede
  (NPBIO)". Num Chrome de verdade com perfil próprio, tocou depois de o Chrome baixar o componente. Decisão do dono:
  o app não fotografa os clipes; acha-os pela API (os clipes de cada artista das faixas achadas e, para obra sem
  gravação na Deezer, do artista achado pelo intérprete conferido) e lista no fim das provas do Tidal, com o link,
  em duas partes: os do intérprete da planilha conferida e os de outro artista (conferir se é a mesma música). Clipe
  medley vem marcado "a confirmar". O clipe tem ISRC próprio (não o do áudio) e a busca por texto da API recusou
  todos os formatos tentados. Num caso real: 42 clipes de obras do relatório (28 do intérprete conferido).
- **Playwright no aplicativo da Amazon:** `connect_over_cdp` falha; por isso existe `creditos/cdp.py`.
- **Versão da Microsoft Store do Amazon Music:** não abre por linha de comando comum; abre com
  `Invoke-CommandInDesktopPackage` e a porta de depuração.
- **Amazon Music no Mac:** não instala. O aplicativo só é testado no Windows; no Mac o que se faz é ensaiar numa
  cópia falsa das telas (ver seção 8).

## 7. Pendências

Decisões que são do dono:
- Tidal: cada computador do escritório precisa do arquivo `chaves-tidal.txt` na pasta de dados.
- Tidal, clipes: se o escritório quiser o print automático, o caminho é o Chrome de verdade com perfil próprio (como o
  do ISWC), com o componente de vídeo baixado na primeira vez. A lista de clipes percorre todos os clipes de cada
  artista (num caso, 2.742 de 102 artistas, 5 min): dá para limitar aos intérpretes conferidos.
- Nome artístico com sobrenome a mais conta como o compositor?
- No Palco MP3, compositor no meio de dezenas de nomes de obras homônimas vale como "tem crédito"?
- Duas gravações da mesma música pelo mesmo intérprete: a petição conta por música ou por link?
- Na Amazon pelo aplicativo, serve o print do menu tirado na tela de busca (quando o álbum não abre)?
- No Palco MP3, manter o segundo print (página de créditos) quando a linha vem cortada? Ele mostra também os
  autores que o próprio site achou nas bases de direitos autorais.

Trabalho proposto e não feito:
- Apple Music na busca de intérpretes: detectar o bloqueio (recusas seguidas), pausar, desistir depois de algumas
  pausas, e **avisar na tela** quantas obras ficaram sem a consulta. Hoje a aba termina como se tudo tivesse dado
  certo; num relatório de 640 obras, 483 buscas ficaram sem resposta.
- Palco MP3: limpar "®" e sobras do título (a letra de diferença no nome do intérprete conferido entrou na 0.5.38)
  ("Open Bar"). Refazer o teste com o gabarito de 2024: as páginas "fora do ar" devem ser lidas agora.
- Decidir se a forma enxuta da consulta (sem "feat" e sem o "e") vale também para as outras plataformas.
- Resumo no fim de cada coleta dizendo se foi completa.
- Material de apoio para o pessoal do escritório (um Claude Project): descreve a versão 0.4.2.
- Carimbo do tempo (RFC 3161) nos prints e uma tela "Conferir um print": discutidos, não aprovados.

Deezer com login (primeira versão, só no navegador dos prints):
- Sem a sessão, os prints da Deezer param com o aviso "Entrar na Deezer"; a leitura dos créditos segue sem login.
  Se nenhuma gravação da Deezer precisa de print, o navegador nem abre e o login não é conferido.
- Falta testar no Windows, com a conta do escritório: o login na janela do app (a Deezer pode recusar navegador
  automatizado, como a Tidal; se recusar, não insistir), o painel de créditos logado e o print de tela inteira.
- Decidir depois se a leitura dos créditos também passa a usar a conta.

Réplica (0.5.50):
- Qual cadastro vai na réplica quando a mesma obra tem vários no relatório (hoje entram todos): decisão do jurídico.
- O cruzamento é pelo título; se a lista da petição passar a trazer o código da obra, dá para cruzar por ele.
- Gerar o documento da réplica em si (tabela com o trecho do relatório destacado): discutido, não feito.
- Nunca rodou uma réplica inteira (dezenas de obras) de ponta a ponta.

Nunca testado em tamanho real:
- Coleta de prints com centenas de pares (o maior teste teve 14 obras).
- A tela do app com relatório grande (a busca de 640 obras rodou pelo motor, não pela tela).
- Várias plataformas na mesma coleta.
- Tela inteira em Tidal, Deezer, Amazon pelo site e Amazon pelo aplicativo (no Palco MP3 e na Claro já rodou).
- Instalação do zero por alguém do escritório.

## 8. Como testar uma plataforma

O método que funcionou, e que o dono espera:

1. Ele manda o relatório do compositor, a planilha do escritório preenchida (o gabarito, com uma coluna por
   plataforma: link onde há violação, "tem créditos" onde há) e um documento com os prints feitos à mão.
2. Olhar os prints para saber **o formato** que o escritório usa naquela plataforma. O print do app tem de ser o
   mesmo.
3. Montar duas planilhas de teste: o relatório só com as obras do teste (título, compositor, pseudônimo e
   coautores; nada de percentual, código ou editora) e a planilha de intérpretes daquelas obras. Incluir as obras
   com violação e algumas com crédito.
4. Rodar aqui primeiro. Só depois pedir o teste no Windows.
5. Comparar música por música e separar: bateu; não achou (por quê); divergiu porque a plataforma mudou; gabarito
   errado.

Sem o aplicativo ou a conta à mão, dá para ensaiar com uma cópia falsa das telas: um HTML que imita o site ou o
aplicativo, servido localmente, com um Chromium aberto com porta de depuração. Foi assim que o coletor do
aplicativo da Amazon foi desenvolvido. O ensaio prova o mecanismo, não a plataforma: sempre dizer isso ao relatar.

## 9. Como publicar

1. `creditos/versao.py`: subir o número.
2. Testes passando.
3. Commit com corpo explicativo, sem coautoria, e `git push`.
4. `python empacotar.py` gera `quem-canta-<versão>-windows.zip` e atualiza `versao-publicada.json`.
5. `gh release create v<versão> quem-canta-<versão>-windows.zip --title "Quem Canta <versão>" --notes "..."`.
6. Commit e push do `versao-publicada.json` ("Publica a versão <versão> como atualização").

A ordem importa: o json só pode apontar para um pacote que já está na release. Quem instala a atualização precisa
fechar a janela preta do programa e abrir o app de novo.

## 10. Rodar no computador de desenvolvimento

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m playwright install chromium
set QUEMCANTA_DB=%CD%\dados\teste.db
.venv\Scripts\python -m pytest -q
set QUEMCANTA_DEV=1
.venv\Scripts\python -m streamlit run creditos_app.py --server.port 8502
```

No Mac ou Linux, troque `.venv\Scripts\python` por `.venv/bin/python` e `set` por `export`.
