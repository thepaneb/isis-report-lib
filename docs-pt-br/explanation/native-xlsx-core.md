# Core nativo do XLSX

O writer XLSX tem um core nativo opcional (`pip install "isis-report-lib[xlsx,core]"`, do
[`isis-report-core`](https://pypi.org/project/isis-report-core/)) feito com PyO3 + `rust_xlsxwriter`. Ele é usado
automaticamente quando instalado e cai para o openpyxl em gráficos, data bars, regras de célula, escalas de cor,
datas, tabelas do Excel, fórmulas de total e validação de dados.

Medido no benchmark de referência (Windows, Python 3.14):

| Carga | openpyxl | core nativo |
| --- | ---: | ---: |
| 100k linhas, `generate_xlsx` completo | 10,13 s | **1,29 s** (7,9x) |
| 1M linhas, fase XLSX | 118,8 s | **12,3 s** (9,6x) |
| 1M linhas, RSS de pico | 6,5 GiB | **0,59 GiB** (10,9x) |

O fallback openpyxl também escreve em modo write-only, mantendo ~0,9 MiB de heap Python em 1M linhas.
