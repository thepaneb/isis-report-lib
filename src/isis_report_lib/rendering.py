"""Jinja2 rendering with templates bundled in the package.

Custom templates can be supplied via ``template_dir``: the directory is
prepended to the loader, so it can override bundled templates (e.g. a custom
``tabular.jinja``) or provide new ones referenced by ``template_name``.

Every template receives: ``dataset``, ``layout``, ``meta``, plus the ``fmt``
value formatter, ``cellstyle`` and the RTL-aware ``text_align`` helper. With
``inline_css=True`` the stylesheet is inlined and CSS variables are resolved to
literal values (email clients such as Outlook largely ignore ``var()``).
"""

import re
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any, TypedDict

from jinja2 import FileSystemLoader
from jinja2.sandbox import SandboxedEnvironment

from isis_report_lib.errors import TemplateError
from isis_report_lib.sanitize import sanitize_html

_envs: dict[str | None, SandboxedEnvironment] = {}


def _templates_dir() -> str:
    # importlib.resources.files works with an installed package (wheel/sdist).
    return str(resources.files("isis_report_lib") / "templates")


def text_align(value: str | None) -> str:
    """Map physical ``left``/``right`` alignment to logical ``start``/``end``."""
    return {"left": "start", "right": "end"}.get(value or "", value or "")


def get_jinja_env(template_dir: str | Path | None = None) -> SandboxedEnvironment:
    """Return a Jinja2 environment, optionally layered over a custom template dir.

    Raises:
        ValueError: if ``template_dir`` does not exist.
    """
    key = str(template_dir) if template_dir is not None else None
    if key not in _envs:
        if template_dir is not None and not Path(template_dir).is_dir():
            raise TemplateError(f"Template directory not found: {template_dir!r}")
        searchpath = [str(template_dir), _templates_dir()] if template_dir is not None else [_templates_dir()]
        # Autoescape is ON and the environment is sandboxed: report data is untrusted
        # and templates must not reach Python internals (defense in depth for SSTI).
        # Charts/sparklines return Markup (pre-built safe SVG).
        from jinja2.sandbox import SandboxedEnvironment

        env = SandboxedEnvironment(loader=FileSystemLoader(searchpath=searchpath), autoescape=True)
        env.globals["text_align"] = text_align
        _envs[key] = env
    return _envs[key]


async def arender_report_html(
    dataset: dict[str, Any],
    layout: dict[str, Any],
    meta: dict[str, Any],
    template_name: str = "tabular.jinja",
    template_dir: str | Path | None = None,
    inline_css: bool = False,
    interactive: bool = False,
) -> str:
    """Render the report HTML (async for API parity; Jinja itself is sync).

    ``inline_css=True`` inlines the stylesheet into ``style`` attributes
    (email-client friendly; needs the ``email`` extra). ``interactive=True``
    adds the optional sort/filter script (HTML only - never used for PDF).
    """
    from jinja2.sandbox import SecurityError

    from isis_report_lib.formatting import cell_style, formatter_for, part_style, row_style

    env = get_jinja_env(template_dir)
    try:
        template = env.get_template(template_name)
        html = template.render(
            dataset=dataset,
            layout=layout,
            meta=meta,
            fmt=formatter_for(meta),
            cellstyle=cell_style,
            rowstyle=row_style,
            partstyle=lambda location: part_style(meta.get("style"), location),
            interactive=interactive,
            sanitize=sanitize_html,
            zip=zip,
        )
    except SecurityError as e:
        raise TemplateError(f"Template {template_name!r} uses blocked constructs: {e}") from e
    return _inline_css(html) if inline_css else html


def render_report_html(
    dataset: dict[str, Any],
    layout: dict[str, Any],
    meta: dict[str, Any],
    template_name: str = "tabular.jinja",
    template_dir: str | Path | None = None,
    inline_css: bool = False,
    interactive: bool = False,
) -> str:
    """Synchronous version of the HTML rendering (see :func:`arender_report_html`)."""
    from jinja2.sandbox import SecurityError

    from isis_report_lib.formatting import cell_style, formatter_for, part_style, row_style

    env = get_jinja_env(template_dir)
    try:
        template = env.get_template(template_name)
        html = template.render(
            dataset=dataset,
            layout=layout,
            meta=meta,
            fmt=formatter_for(meta),
            cellstyle=cell_style,
            rowstyle=row_style,
            partstyle=lambda location: part_style(meta.get("style"), location),
            interactive=interactive,
            sanitize=sanitize_html,
            zip=zip,
        )
    except SecurityError as e:
        raise TemplateError(f"Template {template_name!r} uses blocked constructs: {e}") from e
    return _inline_css(html) if inline_css else html


def _resolve_css_vars(html: str) -> str:
    """Replace ``var(--name[, fallback])`` with the ``:root`` value or fallback.

    Email clients (notably Outlook) ignore CSS variables, while the bundled
    templates style everything through them. Later ``:root`` blocks win, so a
    ``meta.accent_color`` override is honored.
    """
    variables: dict[str, str] = {}
    for block in re.findall(r":root\s*\{([^}]*)\}", html):
        for name, value in re.findall(r"--([\w-]+)\s*:\s*([^;]+);", block):
            variables[name] = value.strip()

    def _replace(match: re.Match[str]) -> str:
        name, fallback = match.group(1), match.group(2)
        if name in variables:
            return variables[name]
        return fallback.strip() if fallback is not None else match.group(0)

    return re.sub(r"var\(\s*--([\w-]+)\s*(?:,\s*([^)]*))?\)", _replace, html)


def _inline_css(html: str) -> str:
    """Inline a document's stylesheet (lazy optional dependency).

    External ``<link rel=stylesheet>`` tags are stripped first: email clients
    ignore them, and fetching them would turn report rendering into a
    server-side request forgery (SSRF) vector for attacker-controlled data.
    """
    try:
        import css_inline
    except ImportError as e:
        raise ImportError("Inline CSS requires the 'email' extra: pip install isis-report-lib[email]") from e
    no_links = re.sub(r"<link\b[^>]*>", "", html, flags=re.IGNORECASE)
    return css_inline.inline(_resolve_css_vars(no_links))


TEMPLATE_CONTEXT: tuple[str, ...] = (
    "dataset",
    "layout",
    "meta",
    "fmt",
    "cellstyle",
    "rowstyle",
    "partstyle",
    "interactive",
    "sanitize",
    "zip",
)


@dataclass(frozen=True)
class TemplateLint:
    """Result of :func:`lint_template`: sorted variables read and unknown ones."""

    variables: list[str]
    unknown_variables: list[str]


def _template_dependencies(ast: Any) -> set[str]:
    """Names of templates this one extends, includes or imports."""
    from jinja2 import nodes

    names: set[str] = set()
    for child in ast.find_all(nodes.Node):
        target = getattr(child, "template", None)
        if isinstance(child, (nodes.Extends, nodes.Include, nodes.Import, nodes.FromImport)) and isinstance(target, nodes.Const):
            names.add(str(target.value))
    return names


def _bound_template_names(ast: Any) -> set[str]:
    """Names bound by imports, set, macros and with blocks (Jinja meta misses some in blocks)."""
    from jinja2 import nodes

    bound: set[str] = set()
    for child in ast.find_all(nodes.Node):
        if isinstance(child, nodes.FromImport):
            for name in child.names:
                bound.add(name[0] if isinstance(name, tuple) else name)
        elif isinstance(child, nodes.Import):
            bound.add(child.target)
        elif isinstance(child, (nodes.Assign, nodes.AssignBlock)) and isinstance(child.target, nodes.Name):
            bound.add(child.target.name)
        elif isinstance(child, nodes.Macro):
            bound.add(child.name)
    return bound


def lint_template(
    template_name: str,
    template_dir: str | Path | None = None,
    meta: dict[str, Any] | None = None,
) -> TemplateLint:
    """Report the variables a template (and its dependencies) reads.

    ``variables`` are the sorted top-level names the template reads and
    ``unknown_variables`` the ones the rendering context does not provide
    (known context: ``dataset``, ``layout``, ``meta``, ``fmt``, ``cellstyle``,
    ``rowstyle``, ``partstyle``, ``interactive``, ``sanitize``, ``zip``, Jinja
    globals and imported macros). Syntax or resolution failures raise
    :class:`TemplateError`. ``meta`` is accepted for parity with rendering
    configuration (the payload metadata does not change the static context).
    """
    from jinja2 import TemplateNotFound, TemplateSyntaxError
    from jinja2 import meta as jinja_meta

    env = get_jinja_env(template_dir)
    seen: set[str] = set()
    variables: set[str] = set()

    def visit(name: str) -> None:
        if name in seen:
            return
        seen.add(name)
        loader = env.loader
        if loader is None:
            raise TemplateError(f"Template loader unavailable for {name!r}")
        try:
            source, _, _ = loader.get_source(env, name)
        except TemplateNotFound as error:
            raise TemplateError(f"Template {name!r} not found") from error
        try:
            ast = env.parse(source)
        except TemplateSyntaxError as error:
            raise TemplateError(f"Template {name!r} has a syntax error: {error}") from error
        names = set(jinja_meta.find_undeclared_variables(ast)) - _bound_template_names(ast)
        variables.update(names)
        for dependency in sorted(_template_dependencies(ast)):
            visit(dependency)

    visit(template_name)
    ordered = sorted(variables)
    known = set(TEMPLATE_CONTEXT) | set(env.globals)
    unknown = sorted(name for name in ordered if name.split(".", 1)[0] not in known)
    return TemplateLint(variables=ordered, unknown_variables=unknown)


class RenderOptions(TypedDict, total=False):
    """Options for the HTML render (``render_html(payload, **options)``).

    ``template_dir``/``template_name`` select a template and ``inline_css``
    produces email-friendly HTML.
    """

    template_dir: str
    template_name: str
    inline_css: bool
