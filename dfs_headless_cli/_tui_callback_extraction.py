"""Extraction action handlers for the TUI callback.

Each ``_handle_*`` function corresponds to one or more ``extraction.*`` actions.
The top-level :func:`handle` dispatches and is kept intentionally thin.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _parse_extraction_params(
    params: dict[str, Any],
    *,
    cb: Any,
    filename: str,
    default_limit: int = 200,
) -> tuple[str, int, str, str, Any, Any, Any]:
    """Common extraction parameter parsing.

    Returns (serial, limit, ext, out_format, case_dir, output, _derived).
    """
    _require = cb._require
    _path_param = cb._path_param
    _resolve_case_output = cb._resolve_case_output
    serial = _require(params, "serial")
    limit = int(params.get("limit") or default_limit)
    out_format = str(params.get("format") or "json").lower()
    ext = "csv" if out_format == "csv" else "json"
    case_dir = _path_param(params.get("case_dir"))
    output, _derived = _resolve_case_output(
        _path_param(params.get("output")),
        case_dir,
        area="evidence",
        filename=filename,
    )
    return serial, limit, ext, out_format, case_dir, output, _derived


def _write_and_register(
    rows: list[Any],
    *,
    cb: Any,
    case_dir: Any,
    ext: str,
    serial: str,
    limit: int,
    category: str,
    source_command: str,
    noun: str,
    label: str,
    output: Any,
    extra_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Write rows to file, register case output, return success response."""
    _ok = cast(Callable[[Any, str], dict[str, Any]], cb._ok)
    _register_case_output = cb._register_case_output
    write_csv = cb.write_csv
    write_json = cb.write_json
    metadata: dict[str, Any] = {"format": ext, "limit": limit}
    if extra_metadata:
        metadata.update(extra_metadata)
    if output is not None:
        if ext == "csv":
            write_csv(output, rows)
        else:
            write_json(output, rows)
        _register_case_output(
            case_dir,
            path=output,
            category=category,
            source_command=source_command,
            device_serial=serial,
            metadata=metadata,
        )
        return _ok(rows, f"Extracted {len(rows)} {noun} to {output}")
    return _ok(rows, f"Extracted {len(rows)} {label}")


# ---------------------------------------------------------------------------
# Individual action handlers
# ---------------------------------------------------------------------------


def _handle_sms(app: Any, params: dict[str, Any], *, cb: Any) -> dict[str, Any]:
    """extraction.sms — extract SMS messages from device."""
    serial, limit, ext, _, case_dir, output, _ = _parse_extraction_params(
        params,
        cb=cb,
        filename=f"sms.{'csv' if str(params.get('format') or 'json').lower() == 'csv' else 'json'}",
    )
    rows = [cb.dataclasses.asdict(r) for r in cb.extract_sms(app.devices, serial, limit=limit)]
    return _write_and_register(
        rows,
        cb=cb,
        case_dir=case_dir,
        ext=ext,
        serial=serial,
        limit=limit,
        category="extract-sms",
        source_command="extract sms",
        noun="SMS messages",
        label="SMS messages",
        output=output,
    )


def _handle_contacts(app: Any, params: dict[str, Any], *, cb: Any) -> dict[str, Any]:
    """extraction.contacts — extract contacts from device."""
    serial, limit, ext, _, case_dir, output, _ = _parse_extraction_params(
        params,
        cb=cb,
        filename=f"contacts.{'csv' if str(params.get('format') or 'json').lower() == 'csv' else 'json'}",
    )
    rows = [cb.dataclasses.asdict(r) for r in cb.extract_contacts(app.devices, serial, limit=limit)]
    return _write_and_register(
        rows,
        cb=cb,
        case_dir=case_dir,
        ext=ext,
        serial=serial,
        limit=limit,
        category="extract-contacts",
        source_command="extract contacts",
        noun="contacts",
        label="contacts",
        output=output,
    )


def _handle_call_logs(app: Any, params: dict[str, Any], *, cb: Any) -> dict[str, Any]:
    """extraction.call_logs — extract call logs from device."""
    serial, limit, ext, _, case_dir, output, _ = _parse_extraction_params(
        params,
        cb=cb,
        filename=f"call_logs.{'csv' if str(params.get('format') or 'json').lower() == 'csv' else 'json'}",
    )
    rows = [
        cb.dataclasses.asdict(r) for r in cb.extract_call_logs(app.devices, serial, limit=limit)
    ]
    return _write_and_register(
        rows,
        cb=cb,
        case_dir=case_dir,
        ext=ext,
        serial=serial,
        limit=limit,
        category="extract-call-logs",
        source_command="extract call-logs",
        noun="call logs",
        label="call logs",
        output=output,
    )


def _handle_media(app: Any, params: dict[str, Any], *, cb: Any) -> dict[str, Any]:
    """extraction.media — extract media with EXIF from device."""
    serial, limit, ext, _, case_dir, output, _ = _parse_extraction_params(
        params,
        cb=cb,
        default_limit=20,
        filename=f"media.{'csv' if str(params.get('format') or 'json').lower() == 'csv' else 'json'}",
    )
    rows = [
        cb.dataclasses.asdict(r)
        for r in cb.extract_media_with_exif(app.devices, serial, limit=limit)
    ]
    return _write_and_register(
        rows,
        cb=cb,
        case_dir=case_dir,
        ext=ext,
        serial=serial,
        limit=limit,
        category="extract-media",
        source_command="extract media",
        noun="media records",
        label="media records",
        output=output,
    )


def _handle_browser(app: Any, params: dict[str, Any], *, cb: Any) -> dict[str, Any]:
    """extraction.browser — extract browser data (history, bookmarks, etc.)."""
    serial = cb._require(params, "serial")
    app_name = str(params.get("app") or "chrome").lower()
    kind = str(params.get("kind") or "history").lower()
    limit = int(params.get("limit") or 200)
    out_format = str(params.get("format") or "json").lower()
    ext = "csv" if out_format == "csv" else "json"
    if kind == "all" and ext != "json":
        raise ValueError("CSV is not supported when browser kind is 'all'")

    case_dir = cb._path_param(params.get("case_dir"))
    browser_filename = (
        f"browser_{app_name}.{ext}" if kind == "all" else f"browser_{app_name}_{kind}.{ext}"
    )
    output, _derived = cb._resolve_case_output(
        cb._path_param(params.get("output")),
        case_dir,
        area="evidence",
        filename=browser_filename,
    )

    if kind == "all":
        return _handle_browser_all(
            app,
            app_name,
            serial,
            limit,
            ext,
            case_dir,
            output,
            cb,
        )

    return _handle_browser_single(
        app,
        app_name,
        kind,
        serial,
        limit,
        ext,
        case_dir,
        output,
        cb,
    )


def _handle_browser_all(
    app: Any,
    app_name: str,
    serial: str,
    limit: int,
    ext: str,
    case_dir: Any,
    output: Any,
    cb: Any,
) -> dict[str, Any]:
    """Handle browser kind='all' — extract all browser data types at once."""
    _ok = cast(Callable[[Any, str], dict[str, Any]], cb._ok)
    _register_case_output = cb._register_case_output
    write_json = cb.write_json
    d = cb.dataclasses

    if app_name == "firefox":
        payload = {
            "app": "firefox",
            "history": [
                d.asdict(r) for r in cb.extract_firefox_history(app.devices, serial, limit=limit)
            ],
            "bookmarks": [
                d.asdict(r) for r in cb.extract_firefox_bookmarks(app.devices, serial, limit=limit)
            ],
            "passwords": [
                d.asdict(r)
                for r in cb.extract_firefox_saved_logins(app.devices, serial, limit=limit)
            ],
        }
    else:
        kw = {"devices": app.devices, "serial": serial, "limit": limit, "browser": app_name}
        payload = {
            "app": app_name,
            "history": [d.asdict(r) for r in cb.extract_chrome_history(**kw)],
            "bookmarks": [d.asdict(r) for r in cb.extract_chrome_bookmarks(**kw)],
            "downloads": [d.asdict(r) for r in cb.extract_chrome_downloads(**kw)],
            "cookies": [d.asdict(r) for r in cb.extract_chrome_cookies(**kw)],
            "passwords": [d.asdict(r) for r in cb.extract_chrome_saved_logins(**kw)],
        }

    if output is not None:
        write_json(output, payload)
        _register_case_output(
            case_dir,
            path=output,
            category="extract-browser",
            source_command="extract browser",
            device_serial=serial,
            metadata={"app": app_name, "kind": "all", "format": ext, "limit": limit},
        )
        return _ok(payload, f"Extracted browser records to {output}")
    return _ok(payload, "Extracted browser records")


def _handle_browser_single(
    app: Any,
    app_name: str,
    kind: str,
    serial: str,
    limit: int,
    ext: str,
    case_dir: Any,
    output: Any,
    cb: Any,
) -> dict[str, Any]:
    """Handle browser with a single kind (history, bookmarks, etc.)."""
    _ok = cast(Callable[[Any, str], dict[str, Any]], cb._ok)
    _register_case_output = cb._register_case_output
    write_csv = cb.write_csv
    write_json = cb.write_json
    d = cb.dataclasses

    rows: list[Any] = []
    if app_name == "firefox":
        _extend_firefox(rows, kind, app.devices, serial, limit, d, cb)
    else:
        _extend_chrome(rows, kind, app.devices, serial, limit, app_name, d, cb)

    if output is not None:
        if ext == "csv":
            write_csv(output, rows)
        else:
            write_json(output, rows)
        _register_case_output(
            case_dir,
            path=output,
            category="extract-browser",
            source_command="extract browser",
            device_serial=serial,
            metadata={"app": app_name, "kind": kind, "format": ext, "limit": limit},
        )
        return _ok(rows, f"Extracted {len(rows)} browser records to {output}")
    return _ok(rows, f"Extracted {len(rows)} browser records")


def _extend_firefox(
    rows: list[Any],
    kind: str,
    devices: Any,
    serial: str,
    limit: int,
    d: Any,
    cb: Any,
) -> None:
    """Append matching Firefox browser rows."""
    if kind in {"bookmarks", "all"}:
        rows.extend(d.asdict(r) for r in cb.extract_firefox_bookmarks(devices, serial, limit=limit))
    if kind in {"passwords", "all"}:
        rows.extend(
            d.asdict(r) for r in cb.extract_firefox_saved_logins(devices, serial, limit=limit)
        )
    if kind in {"history", "all"}:
        rows.extend(d.asdict(r) for r in cb.extract_firefox_history(devices, serial, limit=limit))


def _extend_chrome(
    rows: list[Any],
    kind: str,
    devices: Any,
    serial: str,
    limit: int,
    app_name: str,
    d: Any,
    cb: Any,
) -> None:
    """Append matching Chrome browser rows."""
    kw = {"devices": devices, "serial": serial, "limit": limit, "browser": app_name}
    if kind in {"bookmarks", "all"}:
        rows.extend(d.asdict(r) for r in cb.extract_chrome_bookmarks(**kw))
    if kind in {"downloads", "all"}:
        rows.extend(d.asdict(r) for r in cb.extract_chrome_downloads(**kw))
    if kind in {"cookies", "all"}:
        rows.extend(d.asdict(r) for r in cb.extract_chrome_cookies(**kw))
    if kind in {"passwords", "all"}:
        rows.extend(d.asdict(r) for r in cb.extract_chrome_saved_logins(**kw))
    if kind in {"history", "all"}:
        rows.extend(d.asdict(r) for r in cb.extract_chrome_history(**kw))


def _handle_messaging(app: Any, params: dict[str, Any], *, cb: Any) -> dict[str, Any]:
    """extraction.messaging — extract messages or artifacts from messaging apps."""
    _ok = cast(Callable[[Any, str], dict[str, Any]], cb._ok)
    _register_case_output = cb._register_case_output
    write_csv = cb.write_csv
    write_json = cb.write_json
    d = cb.dataclasses

    serial = cb._require(params, "serial")
    app_name = str(params.get("app") or "whatsapp").lower()
    mode = str(params.get("mode") or "messages").lower()
    limit = int(params.get("limit") or 200)
    out_format = str(params.get("format") or "json").lower()
    ext = "csv" if out_format == "csv" else "json"
    if mode == "artifacts" and ext != "json":
        raise ValueError("CSV is not supported when messaging mode is 'artifacts'")

    case_dir = cb._path_param(params.get("case_dir"))
    output, _derived = cb._resolve_case_output(
        cb._path_param(params.get("output")),
        case_dir,
        area="evidence",
        filename=f"messaging_{app_name}_{mode}.{ext}",
    )

    if mode == "artifacts":
        return _handle_messaging_artifacts(
            app,
            app_name,
            serial,
            ext,
            case_dir,
            output,
            cb,
        )

    rows = _extract_messaging_messages(app, app_name, serial, limit, d, cb)

    if output is not None:
        if ext == "csv":
            write_csv(output, rows)
        else:
            write_json(output, rows)
        _register_case_output(
            case_dir,
            path=output,
            category="extract-messaging",
            source_command="extract messaging",
            device_serial=serial,
            metadata={"app": app_name, "mode": mode, "format": ext, "limit": limit},
        )
        return _ok(rows, f"Extracted {len(rows)} messages to {output}")
    return _ok(rows, f"Extracted {len(rows)} messages")


def _handle_messaging_artifacts(
    app: Any,
    app_name: str,
    serial: str,
    ext: str,
    case_dir: Any,
    output: Any,
    cb: Any,
) -> dict[str, Any]:
    """Handle messaging mode='artifacts'."""
    _ok = cast(Callable[[Any, str], dict[str, Any]], cb._ok)
    _register_case_output = cb._register_case_output
    write_json = cb.write_json
    d = cb.dataclasses

    extractors = {
        "telegram": cb.extract_telegram_artifacts,
        "signal": cb.extract_signal_artifacts,
    }
    extractor = extractors.get(app_name, cb.extract_whatsapp_artifacts)
    payload = d.asdict(extractor(app.devices, serial))

    if output is not None:
        write_json(output, payload)
        _register_case_output(
            case_dir,
            path=output,
            category="extract-messaging",
            source_command="extract messaging",
            device_serial=serial,
            metadata={"app": app_name, "mode": "artifacts", "format": ext, "limit": 0},
        )
        return _ok(payload, f"Extracted messaging artifacts to {output}")
    return _ok(payload, "Extracted messaging artifacts")


def _extract_messaging_messages(
    app: Any,
    app_name: str,
    serial: str,
    limit: int,
    d: Any,
    cb: Any,
) -> list[Any]:
    """Extract message rows for a specific messaging app."""
    extractors = {
        "telegram": cb.extract_telegram_messages,
        "signal": cb.extract_signal_messages,
    }
    extractor = extractors.get(app_name, cb.extract_whatsapp_messages)
    return [d.asdict(r) for r in extractor(app.devices, serial, limit=limit)]


def _handle_location(app: Any, params: dict[str, Any], *, cb: Any) -> dict[str, Any]:
    """extraction.location — extract location artifacts or snapshot."""
    _ok = cast(Callable[[Any, str], dict[str, Any]], cb._ok)
    _register_case_output = cb._register_case_output
    write_json = cb.write_json
    d = cb.dataclasses

    serial = cb._require(params, "serial")
    mode = str(params.get("mode") or "artifacts").lower()
    case_dir = cb._path_param(params.get("case_dir"))
    output, _derived = cb._resolve_case_output(
        cb._path_param(params.get("output")),
        case_dir,
        area="evidence",
        filename=f"location_{mode}.json",
    )

    if mode == "snapshot":
        payload = d.asdict(cb.extract_location_snapshot(app.devices, serial))
    else:
        payload = d.asdict(cb.extract_location_artifacts(app.devices, serial))

    if output is not None:
        write_json(output, payload)
        _register_case_output(
            case_dir,
            path=output,
            category="extract-location",
            source_command="extract location",
            device_serial=serial,
            metadata={"mode": mode, "format": "json"},
        )
        return _ok(payload, f"Location artifacts saved to {output}")
    return _ok(payload, "Location artifacts extracted")


def _handle_all(app: Any, params: dict[str, Any], *, cb: Any) -> dict[str, Any]:
    """extraction.all — bulk extract all artifact categories."""
    _ok = cast(Callable[[Any, str], dict[str, Any]], cb._ok)
    d = cb.dataclasses

    serial = cb._require(params, "serial")
    limit = int(params.get("limit") or 200)
    out_format = str(params.get("format") or "json").lower()
    case_dir = cb._path_param(params.get("case_dir"))
    output_dir = cb._path_param(params.get("output_dir"))
    ext = "csv" if out_format == "csv" else "json"

    results: dict[str, Any] = {"serial": serial, "artifacts": {}}
    artifact_ids: list[str] = []

    _bulk_extract(
        "sms",
        results,
        artifact_ids,
        cb,
        serial,
        limit,
        ext,
        case_dir,
        output_dir,
        lambda: [d.asdict(r) for r in cb.extract_sms(app.devices, serial, limit=limit)],
        source_command="extract all",
        category="extract-sms",
    )
    _bulk_extract(
        "contacts",
        results,
        artifact_ids,
        cb,
        serial,
        limit,
        ext,
        case_dir,
        output_dir,
        lambda: [d.asdict(r) for r in cb.extract_contacts(app.devices, serial, limit=limit)],
        source_command="extract all",
        category="extract-contacts",
    )
    _bulk_extract(
        "call_logs",
        results,
        artifact_ids,
        cb,
        serial,
        limit,
        ext,
        case_dir,
        output_dir,
        lambda: [d.asdict(r) for r in cb.extract_call_logs(app.devices, serial, limit=limit)],
        source_command="extract all",
        category="extract-call-logs",
    )
    _bulk_extract(
        "chrome_history",
        results,
        artifact_ids,
        cb,
        serial,
        limit,
        ext,
        case_dir,
        output_dir,
        lambda: [d.asdict(r) for r in cb.extract_chrome_history(app.devices, serial, limit=limit)],
        source_command="extract all",
        category="extract-browser",
        extra_metadata={"app": "chrome", "kind": "history"},
    )
    _bulk_extract(
        "media",
        results,
        artifact_ids,
        cb,
        serial,
        limit,
        ext,
        case_dir,
        output_dir,
        lambda: [d.asdict(r) for r in cb.extract_media_with_exif(app.devices, serial, limit=limit)],
        source_command="extract all",
        category="extract-media",
    )
    _bulk_extract_location(
        results,
        artifact_ids,
        cb,
        serial,
        ext,
        case_dir,
        output_dir,
        app,
    )

    total_count = sum(
        v.get("count", 0)
        for v in results["artifacts"].values()
        if isinstance(v, dict) and "count" in v
    )
    results["total_count"] = total_count
    results["artifact_ids"] = artifact_ids

    return _ok(
        results,
        f"Extracted {total_count} total artifacts across {len(results['artifacts'])} categories",
    )


def _bulk_extract(
    key: str,
    results: dict[str, Any],
    artifact_ids: list[str],
    cb: Any,
    serial: str,
    limit: int,
    ext: str,
    case_dir: Any,
    output_dir: Any,
    extractor: Callable[[], list[Any]],
    *,
    source_command: str,
    category: str,
    extra_metadata: dict[str, Any] | None = None,
) -> None:
    """Run one extraction category for extraction.all, storing results and writing files."""
    try:
        rows = extractor()
        results["artifacts"][key] = {"count": len(rows), "rows": rows}
        if output_dir is not None and case_dir is not None:
            path = output_dir / f"{key}.{ext}"
            if ext == "csv":
                cb.write_csv(path, rows)
            else:
                cb.write_json(path, rows)
            metadata: dict[str, Any] = {"format": ext, "limit": limit}
            if extra_metadata:
                metadata.update(extra_metadata)
            aid = cb._register_case_output(
                case_dir,
                path=path,
                category=category,
                source_command=source_command,
                device_serial=serial,
                metadata=metadata,
            )
            if aid:
                artifact_ids.append(aid)
    except Exception as e:
        results["artifacts"][key] = {"error": str(e)}


def _bulk_extract_location(
    results: dict[str, Any],
    artifact_ids: list[str],
    cb: Any,
    serial: str,
    ext: str,
    case_dir: Any,
    output_dir: Any,
    app: Any,
) -> None:
    """Run location extraction for extraction.all."""
    try:
        location = cb.dataclasses.asdict(cb.extract_location_artifacts(app.devices, serial))
        results["artifacts"]["location"] = location
        if output_dir is not None and case_dir is not None:
            location_path = output_dir / "location.json"
            cb.write_json(location_path, location)
            aid = cb._register_case_output(
                case_dir,
                path=location_path,
                category="extract-location",
                source_command="extract all",
                device_serial=serial,
                metadata={"format": "json"},
            )
            if aid:
                artifact_ids.append(aid)
    except Exception as e:
        results["artifacts"]["location"] = {"error": str(e)}


def handle(app: Any, action: str, params: dict[str, Any], *, cb: Any) -> dict[str, Any] | None:
    """Dispatch an extraction action to the appropriate handler.

    The ``if action == ...`` branches are required for the action-registry
    source scanner (``_extract_handler_action_ids``) to discover which actions
    this module handles.  Each branch delegates immediately to a focused
    helper function above.
    """
    if action == "extraction.sms":
        return _handle_sms(app, params, cb=cb)
    if action == "extraction.contacts":
        return _handle_contacts(app, params, cb=cb)
    if action == "extraction.call_logs":
        return _handle_call_logs(app, params, cb=cb)
    if action == "extraction.browser":
        return _handle_browser(app, params, cb=cb)
    if action == "extraction.messaging":
        return _handle_messaging(app, params, cb=cb)
    if action == "extraction.media":
        return _handle_media(app, params, cb=cb)
    if action == "extraction.location":
        return _handle_location(app, params, cb=cb)
    if action == "extraction.all":
        return _handle_all(app, params, cb=cb)
    return None
