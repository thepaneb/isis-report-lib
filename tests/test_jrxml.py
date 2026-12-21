"""JRXML migration scanner tests (safe parsing, starter payload and CLI)."""

import json

import pytest

BASIC_JRXML = """<?xml version="1.0" encoding="UTF-8"?>
<jasperReport name="Orders">
  <field name="order" class="java.lang.Integer"/>
  <field name="amount" class="java.math.BigDecimal"/>
  <field name="product" class="java.lang.String"/>
  <field name="rate" class="java.lang.Double"/>
  <field name="due_date" class="java.util.Date"/>
  <variable name="OrderTotal" class="java.math.BigDecimal" calculation="Sum">
    <variableExpression><![CDATA[$F{amount}]]></variableExpression>
  </variable>
  <group name="OrderGroup">
    <groupExpression><![CDATA[$F{order}]]></groupExpression>
    <detail>
      <band>
        <textField pattern="¤#,##0.00">
          <textFieldExpression><![CDATA[$F{amount}]]></textFieldExpression>
        </textField>
        <textField pattern="dd/MM/yyyy">
          <textFieldExpression><![CDATA[$F{due_date}]]></textFieldExpression>
        </textField>
      </band>
    </detail>
  </group>
  <detail>
    <band>
      <textField><textFieldExpression><![CDATA[$F{product}]]></textFieldExpression></textField>
      <textField pattern="0%"><textFieldExpression><![CDATA[$F{rate}]]></textFieldExpression></textField>
    </band>
  </detail>
  <summary>
    <band>
      <textField pattern="#,##0.00">
        <textFieldExpression><![CDATA[$F{amount} * 2]]></textFieldExpression>
      </textField>
    </band>
  </summary>
</jasperReport>
"""

COMPLEX_JRXML = """<jasperReport name="Complex">
  <parameter name="StartDate" class="java.util.Date"/>
  <queryString><![CDATA[SELECT * FROM orders]]></queryString>
  <field name="amount" class="java.math.BigDecimal"/>
  <scriptlet class="com.acme.MyScriptlet"/>
  <subreport>
    <reportElement x="0" y="0" width="100" height="20"/>
    <subreportExpression><![CDATA[$P{SUBREPORT_DIR} + "sub.jasper"]]></subreportExpression>
  </subreport>
  <crosstab/>
  <barChart/>
  <barcode/>
  <image>
    <imageExpression><![CDATA["logo.png"]]></imageExpression>
  </image>
  <detail>
    <band>
      <textField><textFieldExpression><![CDATA[$F{amount} * 3]]></textFieldExpression></textField>
    </band>
  </detail>
</jasperReport>
"""


def test_scan_jrxml_builds_starter_payload_and_inventory():
    from isis_report_lib import validate_payload
    from isis_report_lib.jrxml import jrxml_to_payload

    report = jrxml_to_payload(BASIC_JRXML)
    payload = report["payload"]
    assert payload["meta"] == {"title": "Orders"}
    assert payload["data"] == []
    layout = payload["layout"]
    assert list(layout) == ["order_group"]
    fields = layout["order_group"]
    assert list(fields) == ["order", "amount", "product", "rate", "due_date"]
    assert fields["order"] == {"label": "Order", "format_mask": "int"}
    assert fields["amount"] == {
        "label": "Amount",
        "format_mask": "currency",
        "aggregate": "sum",
        "decimal": True,
    }
    assert fields["product"]["format_mask"] == "str"
    assert fields["rate"]["format_mask"] == "percent"
    assert fields["due_date"]["format_mask"] == "date"
    assert validate_payload(payload)["meta"]["title"] == "Orders"
    kinds = [item["kind"] for item in report["inventory"]]
    assert kinds.count("expression") == 1
    expression = next(item for item in report["inventory"] if item["kind"] == "expression")
    assert "$F{amount} * 2" in expression["detail"]
    assert expression["hint"]


def test_scan_jrxml_inventory_covers_unsupported_constructs():
    from isis_report_lib.jrxml import jrxml_to_payload

    report = jrxml_to_payload(COMPLEX_JRXML)
    inventory = report["inventory"]
    kinds = {item["kind"] for item in inventory}
    assert {
        "scriptlet",
        "subreport",
        "crosstab",
        "chart",
        "barcode",
        "image",
        "parameter",
        "query",
        "expression",
        "absolute-layout",
    } <= kinds
    for item in inventory:
        assert set(item) == {"kind", "element", "detail", "hint"}
        assert item["hint"]
    assert report["payload"]["meta"]["title"] == "Complex"
    assert any("SELECT" in item["detail"] for item in inventory if item["kind"] == "query")
    assert any("logo.png" in item["detail"] for item in inventory if item["kind"] == "image")


def test_scan_jrxml_rejects_hostile_or_invalid_input(monkeypatch):
    from isis_report_lib.errors import InputError
    from isis_report_lib.jrxml import jrxml_to_payload

    cases = [
        ('<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><jasperReport name="x"/>', "DOCTYPE"),
        ('<jasperReport name="x"><![CDATA[<!ENTITY x>]]></jasperReport>', "DOCTYPE"),
        ('<?xml version="1.0"?><!doctype x><jasperReport/>', "DOCTYPE"),
    ]
    for text, message in cases:
        with pytest.raises(InputError, match=message) as exc:
            jrxml_to_payload(text)
        assert exc.value.field == "jrxml"
    assert exc.value.field == "jrxml"
    with pytest.raises(InputError, match="Invalid JRXML") as exc:
        jrxml_to_payload("<jasperReport>")
    assert exc.value.field == "jrxml"
    with pytest.raises(InputError, match="root element") as exc:
        jrxml_to_payload("<other/>")
    assert exc.value.field == "jrxml"
    with pytest.raises(InputError, match="expected bytes") as exc:
        jrxml_to_payload(123)
    assert exc.value.field == "jrxml"
    import isis_report_lib.service as service

    monkeypatch.setattr(service, "DEFAULT_LIMITS", {"max_bytes": 16, "max_rows": 100})
    with pytest.raises(InputError, match="exceeding") as exc:
        jrxml_to_payload('<jasperReport name="Too big"/>')
    assert exc.value.field == "jrxml"


def test_scan_jrxml_edge_hints_and_title_fallbacks():
    import xml.etree.ElementTree as element_tree

    from isis_report_lib import jrxml
    from isis_report_lib.jrxml import jrxml_to_payload

    assert jrxml._local(None) == ""
    assert jrxml._label("") == ""
    assert jrxml._pattern_mask(None) is None
    assert jrxml._pattern_mask("   ") is None
    assert jrxml._pattern_mask("#,##0.00") == "#,##0.00"
    assert jrxml._class_mask("java.lang.Boolean") == "bool"
    assert jrxml._truncate("x" * 250).endswith("...")
    long_element = element_tree.Element("a")
    long_element.text = "x" * 250
    assert jrxml._text(long_element).endswith("...")

    edge = (
        """<jasperReport>
      <field name=""/>
      <field name="flag" class="java.lang.Boolean"/>
      <variable name="x_total" calculation="Sum">
        <variableExpression><![CDATA[$F{x}]]></variableExpression>
      </variable>
      <field name="x" class="java.lang.Integer"/>
      <field name="note" class="java.lang.String"/>
      <title><band><staticText><text>Fallback from title band</text></staticText></band></title>
      <group name="OuterGroup"><groupExpression><![CDATA[$F{flag}]]></groupExpression></group>
      <group name="OuterGroup"><groupExpression><![CDATA[$F{x}]]></groupExpression></group>
      <detail><band><printWhenExpression></printWhenExpression>
        <textField><textFieldExpression><![CDATA["""
        + " + ".join(["$F{x}"] * 40)
        + """]]></textFieldExpression></textField>
      </band></detail>
    </jasperReport>"""
    )
    report = jrxml_to_payload(edge)
    assert report["payload"]["meta"]["title"] == "Fallback from title band"
    layout = report["payload"]["layout"]
    assert "outer_group" in layout and isinstance(layout["outer_group"], dict)
    nested = layout["outer_group"]
    assert "outer_group_2" in nested
    assert nested["outer_group_2"]["x"]["aggregate"] == "sum"
    assert nested["outer_group_2"]["x"]["format_mask"] == "int"
    assert any(item["kind"] == "expression" and item["detail"].endswith("...") for item in report["inventory"])

    fallback = jrxml_to_payload("<jasperReport><title><staticText/></title></jasperReport>")
    assert fallback["payload"]["meta"]["title"] == "Migrated report"
    assert fallback["payload"]["layout"] == {}

    empty_field = jrxml_to_payload('<jasperReport name="T"><field name=""/></jasperReport>')
    assert empty_field["payload"]["layout"] == {}


def test_migrate_jrxml_cli_and_errors(tmp_path, capsys):
    from isis_report_lib.cli import main

    source = tmp_path / "orders.jrxml"
    source.write_text(BASIC_JRXML, encoding="utf-8")
    assert main(["migrate", "jrxml", str(source), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["payload"]["meta"]["title"] == "Orders"
    assert report["inventory"] and report["inventory"][0]["kind"] == "expression"

    output = tmp_path / "out" / "payload.json"
    assert main(["migrate", "jrxml", str(source), "-o", str(output)]) == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == str(output)
    assert "inventory (1):" in captured.err and "expression:" in captured.err
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["layout"]["order_group"]["amount"]["aggregate"] == "sum"

    assert main(["migrate", "jrxml", str(source)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed == payload

    missing = tmp_path / "missing.jrxml"
    assert main(["migrate", "jrxml", str(missing)]) == 2
    assert "not found" in capsys.readouterr().err
    bad = tmp_path / "bad.jrxml"
    bad.write_text("<!DOCTYPE x><jasperReport/>", encoding="utf-8")
    assert main(["migrate", "jrxml", str(bad)]) == 2
    err = capsys.readouterr().err
    assert "DOCTYPE" in err and "jrxml" in err
    assert main(["migrate", "jrxml", str(source), "-o", str(tmp_path)]) == 2
    assert "cannot write" in capsys.readouterr().err
