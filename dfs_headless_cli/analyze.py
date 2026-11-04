from __future__ import annotations

import dataclasses
import json
import pathlib

import click

from dfs.core.cli_instrumentation import DfsGroup
from dfs.core.logging import get_logger
from dfs.core.output import console
from dfs.core.serialize import write_json
from dfs.modules.forensics.artifacts import parse_directory_as_aleapp
from dfs.modules.intelligence.ioc import detect_iocs
from dfs.modules.security.malware import scan_with_patterns


@click.group(help="Analyze extracted artifacts and local evidence.", cls=DfsGroup)
def analyze() -> None:
    pass


log = get_logger()


def _report_failed_files(failed_files: list[dict[str, str]]) -> None:
    """Name every candidate the registry could not decode, on stderr.

    ``dfs forensics parse`` prints its count on stdout ahead of a payload it
    also writes to a file. This command writes the payload itself to stdout, so
    the notice goes to stderr instead of interleaving with it.
    """
    if not failed_files:
        return
    named = "; ".join(
        f"{pathlib.Path(item.get('path') or '').name} "
        f"[{item.get('parser_id') or 'unknown'}] {item.get('error') or ''}".strip()
        for item in failed_files
    )
    click.echo(f"{len(failed_files)} failed file(s): {named}", err=True)


@analyze.command("evidence")
@click.option(
    "--dir", "input_dir", type=click.Path(file_okay=False, path_type=pathlib.Path), required=True
)
@click.option("--pattern", "patterns", multiple=True)
@click.option("--output", type=click.Path(dir_okay=False, path_type=pathlib.Path))
def evidence_cmd(
    input_dir: pathlib.Path, patterns: tuple[str, ...], output: pathlib.Path | None
) -> None:
    failed_files: list[dict[str, str]] = []
    artifacts = parse_directory_as_aleapp(input_dir, failed_files=failed_files)
    _report_failed_files(failed_files)
    all_records = []
    for a in artifacts:
        all_records.extend(a.records)
    iocs = [dataclasses.asdict(m) for m in detect_iocs(all_records)]
    pat_hits = []
    for p in input_dir.glob("*.dex"):
        try:
            pat_hits.append({"file": str(p), "hits": scan_with_patterns(list(patterns), p)})
        except Exception:
            log.debug("evidence_dex_scan_failed", exc_info=True, path=str(p))
            continue
    payload = {
        "artifacts": [dataclasses.asdict(a) for a in artifacts],
        "iocs": iocs,
        "pattern_hits": pat_hits,
        "failed_files": failed_files,
    }
    if output:
        write_json(output, payload)
        return
    console.print_json(json.dumps(payload))
