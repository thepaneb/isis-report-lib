"""Shell completion scripts and generated manual page."""

import pytest


def test_render_completions_for_all_shells():
    from isis_report_lib.cli import build_parser
    from isis_report_lib.completions import SHELLS, render_completions

    parser = build_parser()
    markers = {
        "bash": "complete -F _isis_report_completions isis-report",
        "zsh": "#compdef isis-report",
        "fish": "complete -c isis-report",
        "powershell": "Register-ArgumentCompleter -Native -CommandName 'isis-report'",
        "elvish": "set edit:completion:arg-completer[isis-report]",
    }
    assert SHELLS == tuple(markers)
    for shell, marker in markers.items():
        text = render_completions(shell, parser, "isis-report")
        assert marker in text, shell
        for command in ("generate", "completions", "man"):
            assert command in text, (shell, command)
    bash = render_completions("bash", parser)
    assert "bash zsh fish powershell elvish" in bash
    assert "--output" in bash and "--page-format" in bash
    assert "qr" in bash and "--scale" in bash
    fish = render_completions("fish", parser)
    assert "-s o -l output -r" in fish
    zsh = render_completions("zsh", parser)
    assert "_arguments -C" in zsh and "--output[Output path" in zsh
    powershell = render_completions("powershell", parser)
    assert "$options = @{" in powershell and "'generate' = @(" in powershell
    elvish = render_completions("elvish", parser)
    assert "var options = [" in elvish and "&generate=[" in elvish


def test_render_completions_rejects_unknown_shell():
    from isis_report_lib.completions import render_completions

    with pytest.raises(ValueError, match="Unsupported shell"):
        render_completions("tcsh")


def test_render_man_page_roff_and_text():
    from isis_report_lib.cli import build_parser
    from isis_report_lib.completions import render_man_page

    parser = build_parser()
    roff = render_man_page(parser)
    assert roff.startswith(".TH ISIS-REPORT 1 ")
    assert ".SH COMMANDS" in roff and ".SH COMMAND OPTIONS" in roff
    assert ".B generate" in roff and "\\-\\-output" in roff
    assert ".SS completions" in roff and ".SS man" in roff
    assert "\\-\\-scale" in roff
    text = render_man_page(parser, format="text")
    assert "NAME" in text and "COMMANDS" in text and "COMMAND OPTIONS" in text
    assert "generate" in text and "completions" in text and "--output" in text
    assert "qr" in text and "--scale" in text
    with pytest.raises(ValueError, match="Unsupported man page format"):
        render_man_page(parser, format="html")


def test_cli_completions_and_man_commands(tmp_path, capsys):
    from isis_report_lib.cli import main

    assert main(["completions", "bash"]) == 0
    out = capsys.readouterr().out
    assert "complete -F _isis_report_completions isis-report" in out
    target = tmp_path / "isis-report.bash"
    assert main(["completions", "zsh", "-o", str(target)]) == 0
    assert str(target) in capsys.readouterr().out
    assert "#compdef isis-report" in target.read_text(encoding="utf-8")

    assert main(["man"]) == 0
    roff = capsys.readouterr().out
    assert ".TH ISIS-REPORT 1 " in roff and ".SH COMMANDS" in roff
    assert main(["man", "--format", "text", "-o", str(target)]) == 0
    assert str(target) in capsys.readouterr().out
    assert "COMMAND OPTIONS" in target.read_text(encoding="utf-8")
