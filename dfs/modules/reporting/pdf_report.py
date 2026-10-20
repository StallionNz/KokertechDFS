from __future__ import annotations

import contextlib
import io
import logging
import pathlib
import re
from typing import Any, cast

from dfs.core.exceptions import DfsError
from dfs.core.logging import get_logger
from dfs.modules.reporting.html_report import render_html_report, write_html_report

log = get_logger()

# xhtml2pdf's CSS parser is CSS1-era: modern layout rules (grid, flexbox,
# media queries, custom properties) in the report templates trigger
# pathological re-parsing that can stall rendering for minutes. Feeding it a
# minimal print-oriented stylesheet keeps the render fast and deterministic.
# (weasyprint implements modern CSS, so it renders the real stylesheet.)
_PRINT_CSS = """
body { font-family: Helvetica; font-size: 9pt; color: #1a1a1a; }
h1 { font-size: 18pt; color: #0d3b2e; }
h2 { font-size: 13pt; color: #0d3b2e; }
h3 { font-size: 11pt; color: #14532d; }
table { border: 0.5pt solid #999; }
th { background-color: #e8f0eb; font-size: 8pt; }
td { font-size: 8pt; }
"""


def _print_safe_html(html: str) -> str:
    """Prepare the rendered document for the xhtml2pdf engine.

    Replaces the screen stylesheet with print-safe CSS and strips web-only
    chrome (tab navigation, export buttons, cards marked data-print-remove)
    that has no meaning on paper.
    """
    # Drop elements explicitly flagged as screen-only (balanced-div removal,
    # tolerant of nesting inside the flagged card). Rendered templates always
    # quote attributes with double quotes, so no quote-class gymnastics needed.
    html = re.sub(
        r'<\w+\b[^>]*data-print-remove="[^"]*"[^>]*>.*?</div>\s*(?=<)',
        "",
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )
    # Tab navigation bar (web-only page switcher).
    html = re.sub(
        r'<nav\b[^>]*class="[^"]*tabs-nav[^"]*"[^>]*>.*?</nav>', "", html, flags=re.DOTALL
    )
    # Export action buttons (browser-only interactions).
    html = re.sub(
        r'<div\b[^>]*class="[^"]*report-actions[^"]*"[^>]*>.*?</div>', "", html, flags=re.DOTALL
    )
    return re.sub(
        r"<style\b[^>]*>.*?</style>",
        f"<style>{_PRINT_CSS}</style>",
        html,
        flags=re.DOTALL,
    )


@contextlib.contextmanager
def _quiet_xhtml2pdf():
    """Silence xhtml2pdf's per-rule CSS warnings for unparseable modern CSS."""
    logger = logging.getLogger("xhtml2pdf")
    old_level, old_propagate = logger.level, logger.propagate
    logger.setLevel(logging.CRITICAL)
    logger.propagate = False
    try:
        yield
    finally:
        logger.setLevel(old_level)
        logger.propagate = old_propagate


class PdfReportError(DfsError):
    pass


def _load_weasyprint_html() -> Any:
    from weasyprint import HTML

    return HTML


def _load_xhtml2pdf_pisa() -> Any:
    from xhtml2pdf import pisa

    return pisa


def pdf_backend_status() -> dict[str, Any]:
    weasyprint_available = False
    xhtml2pdf_available = False
    try:
        _load_weasyprint_html()
        weasyprint_available = True
    except (ImportError, OSError):
        weasyprint_available = False
    try:
        _load_xhtml2pdf_pisa()
        xhtml2pdf_available = True
    except (ImportError, OSError):
        xhtml2pdf_available = False
    return {
        "available": weasyprint_available or xhtml2pdf_available,
        "preferred": "weasyprint"
        if weasyprint_available
        else ("xhtml2pdf" if xhtml2pdf_available else None),
        "backends": {"weasyprint": weasyprint_available, "xhtml2pdf": xhtml2pdf_available},
    }


def render_pdf_report(template_path: pathlib.Path, context: dict[str, Any]) -> bytes:
    html = render_html_report(template_path, context)
    try:
        html_cls = _load_weasyprint_html()
    except (ImportError, OSError):
        html_cls = None

    if html_cls is not None:
        try:
            return cast(
                bytes, html_cls(string=html, base_url=str(template_path.parent)).write_pdf()
            )
        except (AttributeError, OSError, RuntimeError, TypeError, ValueError):
            log.warning("pdf_render_weasyprint_failed", exc_info=True)

    try:
        pisa = _load_xhtml2pdf_pisa()
        buf = io.BytesIO()
        with _quiet_xhtml2pdf():
            status = pisa.CreatePDF(
                io.StringIO(_print_safe_html(html)), dest=buf, link_callback=None
            )
        if status.err:
            raise PdfReportError("PDF rendering failed (xhtml2pdf)")
        return buf.getvalue()
    except PdfReportError:
        raise
    except Exception as e:
        status = pdf_backend_status()
        raise PdfReportError(
            "PDF rendering requires weasyprint or xhtml2pdf. "
            f"Backend status: {status['backends']}. Use HTML output or install a supported backend."
        ) from e


def write_pdf_report(
    template_path: pathlib.Path,
    context: dict[str, Any],
    output_path: pathlib.Path,
    *,
    fallback_html_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        pdf = render_pdf_report(template_path, context)
        output_path.write_bytes(pdf)
        return {
            "format": "pdf",
            "output": str(output_path),
            "degraded": False,
            "pdf_backend_status": pdf_backend_status(),
        }
    except PdfReportError as exc:
        if fallback_html_path is None:
            raise
        write_html_report(template_path, context, fallback_html_path)
        return {
            "format": "html",
            "requested_format": "pdf",
            "output": str(fallback_html_path),
            "requested_output": str(output_path),
            "degraded": True,
            "reason": str(exc),
            "pdf_backend_status": pdf_backend_status(),
        }
