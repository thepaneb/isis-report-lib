# Política de suporte e depreciação

Esta política vale a partir da **1.0.0** e cobre a API Python, as flags do CLI,
o schema e as opções do payload, os templates incluídos e os extras opcionais.

## Releases suportadas

- Os **dois últimos minors** têm suporte com correções de bug e segurança. Por
  exemplo, com 1.2 atual, 1.2 e 1.1 são suportados; 1.0 não é.
- Patches são lançados para o minor atual. Um minor anterior ainda suportado
  recebe backport de segurança quando é viável.
- **Python 3.11+** é suportado. Remover uma versão do Python é anunciado com
  pelo menos um minor de antecedência nas notas de release e no `CHANGELOG.md`.
- Releases pré-1.0 (0.x) não são cobertas por esta política.

## Janela de depreciação

API pública, flags do CLI, chaves/opções do payload, contratos de template e
extras são depreciados por **pelo menos um minor** antes da remoção:

1. A superfície depreciada continua funcionando e emite um aviso (veja abaixo).
2. Um minor posterior pode removê-la; a remoção aparece em `### Removed` no
   CHANGELOG e nas notas de release.
3. Um substituto ou caminho de migração é documentado quando existe.

**Exceção de segurança:** uma superfície vulnerável ou insegura pode ser
removida ou alterada imediatamente, com a justificativa nas notas de release e
uma entrada `Security` no CHANGELOG. Vulnerabilidade conhecida não espera a
janela de depreciação.

## Como as depreciações são anunciadas

| Superfície | Aviso |
|---|---|
| API Python | `DeprecationWarning` via `warnings.warn(..., stacklevel=2)`, citando a versão atual e o alvo de remoção |
| CLI | Uma linha em `stderr` (código de saída inalterado) e nota no `--help` |
| Chaves/opções do payload | Aviso de validação citando a chave/caminho sem ecoar valores; docs e CHANGELOG |
| Templates | Nota em docs/CHANGELOG e, quando viável, um aviso do Jinja |
| Extras/dependências | Notas de release e CHANGELOG; o pip não avisa em runtime |

Use uma mensagem acionável, por exemplo:

```text
X is deprecated since 1.2 and will be removed in 1.4; use Y instead.
```

## Adicionando uma depreciação

1. Avise na fronteira pública (API, CLI ou validação), não no fundo do
   pipeline; inclua a versão atual e o alvo de remoção.
2. Adicione uma entrada `### Deprecated` no
   [`CHANGELOG.md`](https://github.com/thepaneb/isis-report-lib/blob/main/CHANGELOG.md)
   em `[Unreleased]`.
3. Atualize a documentação e inclua um exemplo de substituição/migração quando
   houver.
4. Adicione um teste que verifique o aviso e mantenha o comportamento antigo
   funcionando.
5. Abra ou referencie uma issue de remoção para o minor alvo; remova a
   superfície só depois da janela.
6. Regenere [`docs/api.md`](https://thepaneb.github.io/isis-report-lib/api/) se
   uma assinatura ou docstring pública mudou.

## Versionamento

O projeto segue o [Semantic Versioning](https://semver.org/): patches corrigem
bugs, minors adicionam recursos e podem depreciar, e majors podem remover
superfícies depreciadas. O padrão `print_background=True` na 0.18.0 foi uma
mudança de comportamento documentada, não uma quebra da 1.0.

## Dúvidas

Abra uma discussão ou uma issue com o rótulo `question`. Relatos de segurança
devem usar o fluxo privado de advisory em [SECURITY.md](security.md), nunca uma
issue pública. Regras de contribuição estão no
[CONTRIBUTING.md](https://github.com/thepaneb/isis-report-lib/blob/main/CONTRIBUTING.md)
e na [página de contribuição](https://thepaneb.github.io/isis-report-lib/contributing/).
