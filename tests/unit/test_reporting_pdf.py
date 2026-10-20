import pathlib
import types

import pytest

from dfs.modules.reporting.pdf_report import (
    PdfReportError,
    pdf_backend_status,
    render_pdf_report,
    write_pdf_report,
)


def test_print_safe_html_strips_web_only_chrome() -> None:
    """xhtml2pdf output must not carry browser-only nav/buttons/style."""
    from dfs.modules.reporting.pdf_report import _print_safe_html

    html = (
        "<html><head><style>body { color: red; }</style></head><body>"
        '<nav class="tabs-nav" aria-label="Report navigation"><button>Overview</button></nav>'
        '<div class="card metric" data-print-remove="true">'
        "<div><h3>Export Technical Report</h3></div>"
        '<div class="report-actions"><button>Save as PDF</button></div>'
        "</div>"
        "<h1>Case Title</h1>"
        "</body></html>"
    )

    out = _print_safe_html(html)

    assert "tabs-nav" not in out
    assert "report-actions" not in out
    assert "data-print-remove" not in out
    assert "Save as PDF" not in out
    assert "<h1>Case Title</h1>" in out
    assert out.count("<style>") == 1
    assert "color: red" not in out


@pytest.mark.skipif(
    not pdf_backend_status()["available"],
    reason="No PDF backend installed; install weasyprint or xhtml2pdf",
)
def test_render_pdf_report_if_backend_available(tmp_path: pathlib.Path) -> None:

    tpl = tmp_path / "t.html"
    tpl.write_text("<h1>{{ case_id }}</h1>", encoding="utf-8")
    pdf = render_pdf_report(tpl, {"case_id": "X"})
    assert isinstance(pdf, (bytes, bytearray))
    assert len(pdf) > 50


def test_write_pdf_report_falls_back_to_html_when_backend_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    tpl = tmp_path / "t.html"
    tpl.write_text("<h1>{{ case_id }}</h1>", encoding="utf-8")

    def _boom(_template: pathlib.Path, _context: dict[str, object]) -> bytes:
        raise PdfReportError("backend missing")

    monkeypatch.setattr("dfs.modules.reporting.pdf_report.render_pdf_report", _boom)

    out = write_pdf_report(
        tpl,
        {"case_id": "X"},
        tmp_path / "report.pdf",
        fallback_html_path=tmp_path / "report.html",
    )

    assert out["degraded"] is True
    assert out["format"] == "html"
    assert (tmp_path / "report.html").exists()


def test_pdf_backend_status_detects_available_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    import dfs.modules.reporting.pdf_report as pdf_mod

    monkeypatch.setattr(pdf_mod, "_load_weasyprint_html", lambda: object())
    monkeypatch.setattr(
        pdf_mod, "_load_xhtml2pdf_pisa", lambda: (_ for _ in ()).throw(ImportError("missing"))
    )

    status = pdf_backend_status()
    assert status["available"] is True
    assert status["preferred"] == "weasyprint"
    assert status["backends"]["weasyprint"] is True


def test_render_pdf_report_falls_back_to_xhtml2pdf_when_weasyprint_render_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    import dfs.modules.reporting.pdf_report as pdf_mod

    tpl = tmp_path / "t.html"
    tpl.write_text("<h1>{{ case_id }}</h1>", encoding="utf-8")

    class _BrokenHtml:
        def __init__(self, string: str, base_url: str) -> None:
            self.string = string
            self.base_url = base_url

        def write_pdf(self) -> bytes:
            raise RuntimeError("render failed")

    monkeypatch.setattr(pdf_mod, "_load_weasyprint_html", lambda: _BrokenHtml)
    monkeypatch.setattr(
        pdf_mod,
        "_load_xhtml2pdf_pisa",
        lambda: types.SimpleNamespace(
            CreatePDF=lambda _src, dest, link_callback=None: (
                dest.write(b"pdf-bytes"),
                types.SimpleNamespace(err=False),
            )[1]
        ),
    )

    assert render_pdf_report(tpl, {"case_id": "X"}) == b"pdf-bytes"


def test_render_pdf_report_raises_when_no_pdf_backend_available(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    import dfs.modules.reporting.pdf_report as pdf_mod

    tpl = tmp_path / "t.html"
    tpl.write_text("<h1>{{ case_id }}</h1>", encoding="utf-8")
    monkeypatch.setattr(
        pdf_mod, "_load_weasyprint_html", lambda: (_ for _ in ()).throw(ImportError("missing"))
    )
    monkeypatch.setattr(
        pdf_mod, "_load_xhtml2pdf_pisa", lambda: (_ for _ in ()).throw(ImportError("missing"))
    )

    with pytest.raises(PdfReportError, match="requires weasyprint or xhtml2pdf"):
        render_pdf_report(tpl, {"case_id": "X"})
