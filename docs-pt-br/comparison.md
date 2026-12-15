# Como se compara

Não existe a melhor biblioteca de PDF - a escolha certa depende de onde o layout
vive, quais saídas você precisa e quanto runtime pode carregar. Esta página é um
resumo honesto das principais alternativas, revisado por último em novembro de
2026. WeasyPrint, ReportLab e fpdf2 são maduras e mantidas ativamente; este
projeto é mais novo, então pese maturidade e ecossistema. Escolha por restrição,
não por contagem de recursos. O backend padrão de PDF é o Chromium; um backend
WeasyPrint experimental está disponível no extra `[weasyprint]`.

| | **isis-report-lib** | [WeasyPrint](https://weasyprint.org/) | [ReportLab](https://www.reportlab.com/) | [fpdf2](https://py-pdf.github.io/fpdf2/) |
|---|---|---|---|---|
| **Modelo de layout** | Jinja/HTML + dados hierárquicos | HTML/CSS | API Python (canvas/platypus) | API Python |
| **Motor de PDF** | Chromium via Playwright | renderizador próprio | renderizador próprio | renderizador próprio |
| **Precisa de navegador** | Sim, para PDF (extra `[pdf]`) | Não | Não | Não |
| **Suporte a CSS** | Chromium completo | CSS Paged Media | Estilos próprios | Limitado |
| **JavaScript** | Desativado na renderização | Não executado | N/A | N/A |
| **Saídas** | PDF, HTML, XLSX, CSV, texto puro | PDF, PNG | PDF (+ bitmap via `renderPM`) | PDF |
| **Registros aninhados** | Nativo (grupos → seções/tabelas) | Manual | Manual | Manual |
| **Tabelas + totais** | Nativo (`aggregate`, crosstab) | HTML manual | Tabelas Platypus | Manual |
| **Gráficos** | SVG inline (PDF/HTML); gráficos nativos do Excel (XLSX) | Externo/HTML | Externo | Externo |
| **Assinatura** | Selo HMAC-SHA256 / Ed25519 | — | — | — |
| **Pegada de runtime** | Instalação base sem navegador; `[pdf]` adiciona Playwright + Chromium | Pango/fontconfig | Python puro | Python puro |

## Quando escolher cada uma

**isis-report-lib** - relatórios com muitos dados feitos de registros
aninhados, onde o mesmo payload também precisa sair em XLSX/CSV, e onde você
quer quotas, um selo à prova de adulteração ou templates Jinja sem escrever um
servidor. O custo do PDF é o Chromium via extra opcional `[pdf]`; HTML, XLSX,
CSV e texto rodam sem navegador. A API síncrona abre um navegador por chamada de
PDF; a assíncrona reutiliza um pool. Se você só precisa de PDFs simples ou não
pode carregar um navegador, uma das alternativas encaixa melhor.

**WeasyPrint** - desenhos HTML/CSS que precisam virar PDF sem navegador.
Excelente suporte a CSS Paged Media (cabeçalhos correntes, contadores de página,
páginas nomeadas) e runtime muito menor que o Chromium. Você ainda escreve o
HTML; modelagem de dados aninhados, planilhas e assinatura são código da
aplicação.

**ReportLab** - controle programático preciso de cada elemento, longa
experiência em pipelines de faturas/extratos e nenhuma dependência de navegador
ou bibliotecas de sistema. O trade-off é que o layout é código: tabelas,
quebras de página e estilos são montados explicitamente, e HTML/CSS não é o
modelo principal.

**fpdf2** - uma dependência pequena e em Python puro para PDFs diretos. Ótima
para scripts, etiquetas e relatórios simples; suporte básico de HTML, mas muito
menos CSS que Chromium ou WeasyPrint. Você monta o documento célula a célula.

## Notas sobre a comparação

- "Assinatura" significa um selo de origem/integridade no nível da aplicação. O
  `isis-report-lib` **não** é uma implementação de PAdES; nenhuma dessas
  bibliotecas substitui uma assinatura eletrônica qualificada.
- O isis-report-lib nega http(s) de saída por padrão na renderização e roda o
  Chromium com JavaScript desativado; se você permitir hosts, trate o HTML
  renderizado como conteúdo não confiável.
- A pegada é qualitativa: ReportLab e fpdf2 são Python puro, WeasyPrint precisa
  de Pango/fontconfig, e o isis-report-lib precisa de Playwright + Chromium
  apenas para PDF (extra `[pdf]`). Meça tamanho de instalação e cold start no seu
  próprio deployment.
- O formato de entrada `.toon` é específico deste projeto; JSON e dicionários
  Python são o caminho portável.

Veja a [galeria](gallery.md) para saídas reais e o
[guia do usuário](guide.md) para o conjunto completo de recursos.
