# isis-report-lib

Relatórios tabulares em PDF a partir de Python — layouts hierárquicos,
renderização Jinja2 e Playwright. Uma chamada para transformar dados em um
documento pronto para impressão: síncrono ou assíncrono, a partir de um
dicionário Python ou de um arquivo `.toon` compacto.

[PyPI](https://pypi.org/project/isis-report-lib/) · [Código](https://github.com/thepaneb/isis-report-lib) · [Releases](https://github.com/thepaneb/isis-report-lib/releases) · [Wiki](https://github.com/thepaneb/isis-report-lib/wiki)

[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/17047/badge)](https://www.bestpractices.dev/projects/17047)

> **Porta PT-BR.** Guia, galeria, comparação, suporte, segurança, ASVS e
> contribuição estão traduzidos; a referência da API é gerada em inglês e os
> documentos normativos/de histórico (STANDARDS, ROADMAP) ficam em inglês, que é
> a versão canônica. Use o seletor de idioma no topo para alternar entre os sites.

## Comece aqui

- [Guia rápido](quickstart.md) — do `pip install` ao primeiro PDF.
- [Guia do usuário](guide.md) — passo a passo completo: payload, layout, seções, assinatura e limites.
- [Galeria](gallery.md) — saídas reais e atalho para a galeria completa.
- [Referência da API](https://thepaneb.github.io/isis-report-lib/api/) — assinaturas e docstrings (em inglês).

## Mapa da documentação

A documentação segue o [Diátaxis](https://diataxis.fr/), então cada página
tem uma função:

| Modo | Comece por | O que é |
|---|---|---|
| Tutoriais | [Guia rápido](quickstart.md), [Primeiro relatório](tutorials/first-report.md) | Lições orientadas ao aprendizado, do zero ao primeiro relatório. |
| Guias práticos | [Guias práticos](guide.md) | Receitas orientadas a tarefas: dados, recursos de PDF, assinatura, segurança e operação. |
| Referência | [Toolbox](toolbox.md), [Galeria](gallery.md) | Consulta: comandos, superfícies executáveis e políticas. |
| Explicação | [Explicação](explanation/index.md) | Contexto: comparação, core nativo do XLSX e modelo de segurança. |

## O que faz

- **Layouts hierárquicos** — grupos aninhados viram seções; listas filhas viram tabelas.
- **JSON, JSONL, CSV ou `.toon`** — passe um dicionário/`ReportPayload`, um documento `.toon` compacto, JSON Lines, CSV ou um DataFrame.
- **Templates Jinja2** — incluídos no pacote; aponte `template_dir` para o seu diretório para sobrescrever o layout ou reutilizar macros.
- **Quatro saídas de documento + texto** — PDF, XLSX (com gráficos nativos), CSV e HTML, a partir do mesmo payload; `render_text` acrescenta uma exportação de texto puro sanitizada para LLM/RAG.
- **PDF via Playwright (extra `[pdf]`)** — o Chromium renderiza o documento final. A API síncrona abre/fecha o navegador por chamada; a assíncrona reutiliza um pool.
- **Síncrono e assíncrono** — `generate_pdf`, `agenerate_pdf` e `render_html` para o HTML intermediário (sem navegador).
- **Máscaras por locale** — `str`, `int`, `float`, `date`, `time`, `datetime`, `percent`, `currency` e `bool` via Babel/CLDR, com `timezone` opcional no campo.

## Instalação

```bash
pip install "isis-report-lib[pdf]"
playwright install chromium   # necessário para gerar PDFs
```

> Depois de atualizar o `playwright`, reinstale o navegador: cada versão fixa
> uma build específica do Chromium.

HTML, CSV e texto não precisam do Playwright; instale o pacote base para esses
formatos. XLSX usa o extra `[xlsx]` e também não precisa de navegador.

O [guia rápido](quickstart.md) mostra o primeiro relatório em poucos minutos.
