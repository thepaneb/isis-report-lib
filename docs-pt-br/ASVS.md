# OWASP ASVS 4.0.3 — Mapeamento de aplicabilidade

Escopo: `isis_report_lib` como **biblioteca** (sem listeners de rede, sem auth,
sem sessões, sem gestão de usuários). Contexto de avaliação: uso embarcado —
integradores passam payloads dict/JSON/`.toon` e distribuem artefatos
PDF/XLSX/CSV/HTML. Achados marcados **L1** são a barra do Level 1; notas
**L2/L3** mostram onde o projeto já atende níveis mais altos. Esta é uma
autoavaliação contra o padrão público, não uma certificação.

Convenções: **Pass** (controle implementado + testado), **Partial** (atende à
intenção com limites documentados), **N/A** (não existe essa superfície no
projeto).

## V1 — Arquitetura, Design e Modelagem de Ameaças

| Req | Lvl | Veredito | Evidência |
|---|---|---|---|
| 1.1.4 | L1L2 | Pass | Fronteiras de confiança, componentes e fluxos de dados: `STANDARDS.md` §1–§3, `README.md` Security, este arquivo |
| 1.1.5 | L1L2 | Pass | Arquitetura e serviços conectados: `STANDARDS.md` §1 (pipeline, mapa de módulos, pool do Chromium) |
| 1.1.7 | L1L2 | Pass | `STANDARDS.md` + `AGENTS.md` são o checklist de código seguro; aplicados pelos gates de CI |
| 1.5.4 | L1L2 | Pass | Codificação de saída no interpretador: Jinja `autoescape=True` no render (`rendering.py`) |
| 1.7.1 | L1L2 | Partial | O logging da stdlib é usado de forma consistente, mas não há formato de log central/syslog — o roteamento de logs é da aplicação hospedeira |
| 1.10.1 | L1L2 | Pass | git + `main` protegida + check `gate` obrigatório; aprovação de revisão não é exigida (mantenedor único — veja `ROADMAP.md`) |
| 1.11.1 | L1L2 | Pass | Componentes documentados por função de segurança (`STANDARDS.md` §1.2) |
| 1.14.3 | L2L3 | Pass | Gate de `pip-audit` e Dependabot avisando/atualizando componentes desatualizados |
| V1.2/V1.3/V1.4 (auth/sessão/acesso) | — | N/A | não existem identidades, sessões ou decisões de acesso na biblioteca |
| V1.6 (ciclo de vida de chaves) | — | Partial | chaves entram como bytes e nunca são logadas, com rotação por `key_id`; armazenamento em vault é dever do deployer (documentado em `STANDARDS.md` §3.3) |
| V1.8/V1.9 (classificação de dados, comms criptografadas) | — | N/A com nota | a biblioteca não classifica dados do chamador nem abre conexões; TLS/armazenamento de segredos são deveres do deployer |

## V5 — Validação, Sanitização e Codificação

| Req | Lvl | Veredito | Evidência |
|---|---|---|---|
| 5.1.3 | L1L2 | Pass | Validação positiva de layout/operadores/máscaras (valores em allow-list, `ValueError` fail-closed); *dados* de texto livre são codificados na saída em vez de restringidos |
| 5.1.4 | L1L2 | Partial | modelos `pydantic` + checagens por campo; payloads dict crus são validados incrementalmente no build, não contra o JSON Schema completo (`payload_schema()` disponível) |
| 5.2.4 | L1L2 | Pass | Sem `eval`/`exec`/`pickle`/import dinâmico (verificado por grep; o `ruff` S-gate cobre) |
| 5.2.5 | L1L2 | Pass | `SandboxedEnvironment` com autoescape; violações do sandbox levantam `ValueError` fail-closed (`tests/test_security.py`) |
| 5.2.6 | L1L2 | Pass | `_inline_css` remove folhas `<link>` — o render não faz fetch no servidor (verificado: o `evil.css` remoto acertava o listener local antes da correção, zero depois) |
| 5.2.7 | L1L2 | Pass | SVG é gerado, nunca fornecido pelo usuário: só interpolação numérica/geométrica, cores em allow-list/escapadas, JS desligado no render |
| 5.3.1/5.3.2 | L1L2 | Pass | Escaping HTML correto por contexto; locales/Unicode preservados via Babel (`tests/test_formatting.py`) |
| 5.3.3 | L1L2 | Pass | Testes de regressão de XSS armazenado (`<script>`/handlers de evento renderizam inertes) |
| 5.3.9 | L1L2 | Pass | `FileSystemLoader` bloqueia templates `..`/absolutos (testado); sem superfície de inclusão de arquivo |
| 5.5.3 | L1L2 | Pass | JSON lido só com `json` (sem `eval`); RecursionError → `ValueError`; parser `.toon` próprio com guarda de profundidade |
| 5.2.2 | L1L2 | Pass | `DEFAULT_LIMITS` (1M registros / 64 MiB) aplicado antes do shaping para toda saída; `meta.limits` do payload só pode apertar; API `limits`, CLI `--max-rows/--max-bytes/--unlimited`; profundidade de aninhamento também limitada |
| V5.1.1/5.1.2/5.1.5, 5.2.1, 5.2.3, 5.2.8, 5.3.4–5.3.8, 5.3.10, 5.4.x, 5.5.2 | — | N/A | sem params HTTP/redirects/WYSIWYG/mail/SQL/LDAP/OS-shell/XPath/parsing XML no escopo |

## V6 — Criptografia Armazenada

| Req | Lvl | Veredito | Evidência |
|---|---|---|---|
| 6.2.1 | L1L2 | Pass | `verify_pdf` falha fechado para `invalid`; `decrypt_pdf`/`audit_pdf_fonts` levantam `ValueError` genérico para senha ausente/errada e nunca a ecoam |
| 6.2.2 | L2L3 | Pass | HMAC-SHA256, Ed25519 e criptografia AES-256 de PDF via `cryptography`/`pypdf`; sem cripto própria (`signing.py`, `pdf_metadata.py`) |
| 6.2.3/6.2.4/6.2.6 | L1L2 | Pass | Criptografia AES-256 (R6) via `pypdf`/`cryptography`; IVs aleatórios por objeto de `secrets.token_bytes`, sem cifra selecionável |
| 6.2.5 | — | N/A | algoritmo/modo fixados pela ISO 32000 (AES-256 R6); a biblioteca não oferece cifra fraca nem ECB |
| 6.2.7 | L2 | Pass | Envelope (hash + metadados incl. `key_id`) assinado; adulteração quebra a verificação |
| 6.2.8 | L2 | Pass | `hmac.compare_digest` para HMAC; verificação Ed25519 é constante no tempo em `cryptography` |
| 6.3.1 | L1L2 | Pass | `secrets.token_bytes` para chaves HMAC; keygen/sign exigem ≥32 bytes, e `verify_pdf` aceita chaves curtas legadas com aviso de rotação |
| 6.4.1/6.4.2 | L2L3 | Partial | A biblioteca nunca persiste chaves ou senhas de PDF e nunca as loga; rotação é suportada via keyrings selecionados por `key_id` (`verify_pdf` mapping/list, `--key-file` repetível no CLI); vault/HSM e armazenamento de senhas seguem como dever do deployer |
| V6.1.x | — | N/A | a criptografia de PDF é proteção de saída opt-in, não armazenamento de PII; chave/senha e política de rotação ficam com o deployer |

## V7 — Tratamento de Erros e Logging

| Req | Lvl | Veredito | Evidência |
|---|---|---|---|
| 7.1.1/7.1.2 | L1L2 | Pass | Segredos/chaves nunca são logados e nenhum corpo de payload é logado; erros de validação escapam o valor ofensor; todo registro de log é codificado em linha única (7.3.1) |
| 7.3.1 | L1L2 | Pass | `logging_utils.log_value` escapa CR/LF/tabs, ANSI/controle e separadores Unicode; o logger do pacote instala `LogEncodingFilter` como rede de segurança; testes cobrem CRLF/ANSI/U+2028 e o caminho sem duplo escape |
| 7.4.1 | L1L2 | Pass | `verify_*` devolve vereditos genéricos `invalid`; CLI sai com `0/1/2` sem internals |
| 7.4.2 | L1L2 | Pass | `ValueError` fail-closed + dicas de `ImportError` em inputs, layout, export, signing |
| V7.2/V7.3.3/V7.3.4 | — | N/A | sem decisões de autenticação/acesso nem pipeline de log central na biblioteca |

## V8/V9/V11 — Proteção de Dados, Comunicações, Lógica de Negócio

Quase tudo **N/A**: sem caches, sessões, armazenamento do navegador, listeners,
endpoints TLS ou fluxos de negócio multi-etapa na biblioteca. As quotas de
volume são controladas pelo operador e ligadas por padrão (12.1.1); limites do
payload só podem apertá-las.

## V10 — Código Malicioso

| Req | Lvl | Veredito | Evidência |
|---|---|---|---|
| 10.1.1 | L3 | Pass | SAST Semgrep em todo PR/push/semanal (pack de registro + regras próprias em `.semgrep/`) com SARIF para code scanning; `ruff` S-rules + `pip-audit` + `mypy` + 99% testes no CI |
| 10.2.3 | L3 | Pass | `main` protegida + `gate` obrigatório; sem segredos/chaves hardcoded (verificado); Gitleaks varre todo PR/push/semanal com SARIF, mais um hook de pre-commit opcional |
| 10.3.2 | L1L2L3 | Pass | Sem auto-update; sem execução remota de código (JS desligado, sem fetch de links, sem imports dinâmicos); releases via OIDC trusted publishing |

## V12 — Arquivos e Recursos

| Req | Lvl | Veredito | Evidência |
|---|---|---|---|
| 12.1.1 | L1L2 | Pass | Caps de quota do operador (`DEFAULT_LIMITS`: 1M registros / 64 MiB) aplicados fail-closed em `prepare_report` para toda saída; `meta.limits` só aperta, API `limits`, CLI `--max-rows/--max-bytes/--unlimited`; guardas de recursão limitam o aninhamento abaixo disso |
| 12.3.1/12.3.2/12.3.5 | L1L2 | Pass | Nomes de template não escapam do diretório de templates (testado); metadados do usuário nunca tocam APIs de filesystem |
| 12.3.3 | L1L2 | Pass | Sem inclusão remota de arquivos: `<link>` removido, sem includes guiados por URL |
| 12.3.6 | L1L2 | Pass | Sem bibliotecas CDN/remotas não verificadas na saída; JS desligado |
| 12.6.1 | L1L2L3 | Pass | http(s) de saída do Chromium é negado por padrão via route guard por página; `allowed_hosts` (só API/CLI, nunca payload) libera hostnames |

## V13 — API e Serviço Web

| Req | Lvl | Veredito | Evidência |
|---|---|---|---|
| 13.2.2 | L1L2 | Pass | `payload_schema()` + `ReportPayload` publicados; dicts crus validados contra o schema do envelope (chaves conhecidas, tipos corretos) em `prepare_report` fail-closed; regras de campo profundas validadas incrementalmente com `ValueError` |
| Resto do V13 | — | N/A | sem API HTTP, sessões, cookies, CORS, GraphQL ou XML na biblioteca |

## V14 — Configuração

| Req | Lvl | Veredito | Evidência |
|---|---|---|---|
| 14.1.3 | L2L3 | Partial | JS desligado, autoescape, sandbox, flags mínimas do navegador conforme a orientação do framework; hardening do host/servidor é dever do deployer |
| 14.2.1 | L1L2 | Pass | `pip-audit` roda em todo build de CI |
| 14.2.4 | L2L3 | Pass | Só PyPI + Dependabot; Actions com SHA fixado; dependency-review bloqueia dependências vulneráveis/copyleft em PRs |
| 14.2.5 | L2L3 | Pass | `sbom.json` CycloneDX 1.6 (reproduzível, gerado do wheel de release em ambiente isolado) anexado a todo GitHub Release, estável e prerelease; atestações Sigstore (provenance SLSA + SBOM) verificáveis com `gh attestation verify` |
| 14.3.2 | L1L2 | Pass | Não existe modo debug, erros verbosos ou tracebacks nas saídas |
| Resto do V14 | — | N/A | sem headers HTTP/CORS/superfície de servidor na biblioteca |

## Lacunas aceitas (deliberadas, rastreadas)

1. Gestão de segredos (armazenamento em vault/HSM) fica com o deployer; rotação entre chaves é suportada pela biblioteca (keyrings por `key_id`), e ela garante nunca-logar/nunca-persistir.
2. `verify_pdf` aceita chaves HMAC legadas menores que 32 bytes para selos existentes (com aviso); chaves novas de keygen/sign têm ≥32 bytes.
