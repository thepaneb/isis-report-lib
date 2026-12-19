# Agent skill

The library ships an **Agent Skill** (`SKILL.md`, the format used by coding
assistants) that teaches an agent how to use it: the payload contract, masks
and parameters, PDF options, the security rules and the common pitfalls.

```bash
isis-report skill            # print it (pipe it into your agent)
isis-report skill -o SKILL.md
```

```python
from isis_report_lib import agent_skill

text = agent_skill()
```

It lives in the wheel at `isis_report_lib/assets/skills/isis-report/SKILL.md`,
so an installed package always carries the version matching the code.

## What it covers

- Quickstart and the `Report` facade.
- `meta` / `layout` / `sections` / `data`.
- Masks, aggregates and report parameters.
- PDF options (PDF/A, PDF/UA, attachments, encryption, metadata, reproducible).
- Security rules (untrusted data, no paths/URLs/passwords in payloads, quotas).
- Pitfalls (raw data without a layout, WeasyPrint limits, sign after encrypt).
