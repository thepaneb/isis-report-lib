# Skill de agente

A biblioteca traz uma **Agent Skill** (`SKILL.md`, o formato usado por
assistentes de código) que ensina a um agente como usá-la: o contrato do
payload, máscaras e parâmetros, opções de PDF, regras de segurança e as
armadilhas comuns.

```bash
isis-report skill            # imprime (pode ser canalizado para o agente)
isis-report skill -o SKILL.md
```

```python
from isis_report_lib import agent_skill

text = agent_skill()
```

Ela fica no wheel em `isis_report_lib/assets/skills/isis-report/SKILL.md`, então
um pacote instalado sempre carrega a versão correspondente ao código.

## O que cobre

- Quickstart e a façade `Report`.
- `meta` / `layout` / `sections` / `data`.
- Máscaras, agregados e parâmetros de relatório.
- Opções de PDF (PDF/A, PDF/UA, anexos, criptografia, metadados, reproduzível).
- Regras de segurança (dados não confiáveis, sem caminhos/URLs/senhas em payloads, quotas).
- Armadilhas (dados crus sem layout, limites do WeasyPrint, assinar depois de criptografar).
