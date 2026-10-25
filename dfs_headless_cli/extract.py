from __future__ import annotations

import sys

import click

from dfs.core.case import (
    register_case_artifact,  # noqa: F401 — re-exported for sys.modules consumption
    register_case_artifacts,  # noqa: F401 — re-exported for sys.modules consumption
)
from dfs.core.cli_instrumentation import DfsGroup
from dfs.core.logging import get_logger
from dfs.core.output import console  # noqa: F401 — re-exported for sys.modules consumption
from dfs.core.serialize import (  # noqa: F401 — re-exported for sys.modules consumption
    write_csv,
    write_json,
)
from dfs.modules.extraction._browser_extract_chrome import (  # noqa: F401 — re-exported for sys.modules consumption
    extract_chrome_bookmarks,
    extract_chrome_cookies,
    extract_chrome_downloads,
    extract_chrome_history,
    extract_chrome_saved_logins,
)
from dfs.modules.extraction._browser_extract_firefox import (  # noqa: F401 — re-exported for sys.modules consumption
    extract_firefox_bookmarks,
    extract_firefox_history,
    extract_firefox_saved_logins,
)
from dfs.modules.extraction.call_logs import (
    extract_call_logs,  # noqa: F401 — re-exported for sys.modules consumption
)
from dfs.modules.extraction.contacts import (
    extract_contacts,  # noqa: F401 — re-exported for sys.modules consumption
)
from dfs.modules.extraction.location import (  # noqa: F401 — re-exported for sys.modules consumption
    extract_location_artifacts,
    extract_location_snapshot,
)
from dfs.modules.extraction.media import (
    extract_media_with_exif,  # noqa: F401 — re-exported for sys.modules consumption
)
from dfs.modules.extraction.messaging import (  # noqa: F401 — re-exported for sys.modules consumption
    extract_signal_artifacts,
    extract_signal_messages,
    extract_telegram_artifacts,
    extract_telegram_messages,
    extract_whatsapp_artifacts,
    extract_whatsapp_messages,
)
from dfs.modules.extraction.sms import (
    extract_sms,  # noqa: F401 — re-exported for sys.modules consumption
)
from dfs_headless_cli._extract_all import register as _register_all
from dfs_headless_cli._extract_basic import register as _register_basic
from dfs_headless_cli._extract_browser import register as _register_browser
from dfs_headless_cli._extract_helpers import (  # noqa: F401 — re-exported for sys.modules consumption
    _register_output,
    _resolve_case_output,
)
from dfs_headless_cli._extract_messaging import register as _register_messaging
from dfs_headless_cli._extract_misc import register as _register_misc


@click.group(help="Extract high-value artifacts from a connected Android device.", cls=DfsGroup)
def extract() -> None:
    pass


log = get_logger()


_module = sys.modules[__name__]
for _register in (
    _register_basic,
    _register_all,
    _register_browser,
    _register_messaging,
    _register_misc,
):
    _register(extract, _module)
del _register, _module
