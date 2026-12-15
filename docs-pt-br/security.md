# Política de segurança

Este é o ponto de entrada estável no site de documentação. A política canônica é
o [`SECURITY.md`](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md).

## Reportando uma vulnerabilidade

**Não abra uma issue pública para uma vulnerabilidade suspeita.** Use GitHub
Security Advisories → **Report a vulnerability**:

<https://github.com/thepaneb/isis-report-lib/security/advisories/new>

Os relatos são privados por padrão e visíveis apenas para os mantenedores até a
correção.

Formato legível por máquina: <https://thepaneb.github.io/isis-report-lib/security.txt>
(fallback na raiz, RFC 9116).

Inclua a versão afetada (`pip show isis-report-lib`), o formato de saída
(`pdf` / `xlsx` / `csv` / `html`), como o payload foi construído, um reprodutor
mínimo (com dados reais ofuscados) e sua avaliação de impacto.

## Versões suportadas

Veja a [política de suporte](support.md) para a janela de releases suportadas
(atualmente os dois últimos minors; Python 3.11+). Fixe
`isis-report-lib==x.y.z` e atualize nas notas de release marcadas `Security`.

## O que acontece depois

- Confirmação em até **5 dias úteis**.
- Se confirmada, a correção é feita em privado, coberta por teste de regressão e
  lançada em uma versão patch/minor com `Security` no `CHANGELOG.md`; o autor do
  relato é creditado, salvo se pedir anonimato.
- A severidade é triada com CVSS, delimitada pelo modelo de ameaças em
  [`docs/ASVS.md`](https://github.com/thepaneb/isis-report-lib/blob/main/docs/ASVS.md):
  dados são não confiáveis, templates são código, chaves são geridas pelo
  operador.

## Notas de escopo

- A API de assinatura é um **selo** à prova de adulteração, não Adobe PAdES.
- Os dados do relatório são não confiáveis por desenho e são escapados, nunca
  executados; templates são código e devem vir de fontes confiáveis.
- Mensagens de erro e logs citam campos/caminhos e tipos esperados, nunca
  valores do payload.

## Uso assistido por IA e ingestão de relatórios

A biblioteca **não** usa IA em tempo de execução. Relatórios são dados, não
instruções. Se você entregar um PDF/HTML/XLSX/CSV gerado a um LLM ou agente,
trate-o como entrada não confiável: texto oculto ou invisível, conteúdo de
template e pós-processamento podem carregar instruções. `render_text`/
`arender_text` oferecem uma exportação de texto sanitizada e apenas visível;
use-a com delimitadores claros e um prompt de sistema que trate o relatório como
dados; nunca deixe o documento acionar ferramentas ou revelar segredos.

Contribuições assistidas por IA seguem o
[`AI_USAGE.md`](https://github.com/thepaneb/isis-report-lib/blob/main/AI_USAGE.md)
e o
[`AGENTS.md`](https://github.com/thepaneb/isis-report-lib/blob/main/AGENTS.md).
