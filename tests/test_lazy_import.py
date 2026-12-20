"""Lazy package root: `import isis_report_lib` stays lean, exports resolve on demand."""

import subprocess
import sys

import pytest


def test_package_import_is_lazy():
    code = (
        "import sys; import isis_report_lib; "
        "loaded = {'babel', 'pydantic', 'jinja2', 'playwright'} & set(sys.modules); "
        "assert not loaded, sorted(loaded); "
        "assert 'generate_pdf' in dir(isis_report_lib)"
    )
    result = subprocess.run(  # noqa: S603 - fixed argv, local interpreter
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def test_lazy_export_registry_matches_public_names_and_caches():
    import isis_report_lib as package

    assert set(package._EXPORTS) == set(package.__all__) - {"__version__"}
    assert package.__version__
    value = package.generate_csv
    assert package.generate_csv is value
    assert "generate_csv" in dir(package)


def test_lazy_missing_attribute_raises_attribute_error():
    import isis_report_lib as package

    name = "not_a_real_export"
    with pytest.raises(AttributeError, match="no attribute"):
        getattr(package, name)
