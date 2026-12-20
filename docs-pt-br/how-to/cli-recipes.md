# Receitas de CLI

```bash
isis-report generate order.toon -o report.pdf --page-format Letter
isis-report generate data.csv --delimiter ";" -o report.xlsx
isis-report generate payload.json --format csv --bom -o report.csv
isis-report generate payload.json --format text -o report.txt
isis-report render payload.json --format text -o report.txt
isis-report render order.toon --inline-css -o email.html   # precisa do extra email
isis-report schema -o payload.schema.json                 # JSON Schema para editores
```

Códigos de saída: `0` ok, `1` falha de geração, `2` entrada/uso inválido.
Arquivos de chave devem ser `0600` (o CLI avisa caso contrário no POSIX;
`--require-key-permissions` faz falhar).
