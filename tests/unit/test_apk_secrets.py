import pathlib
import zipfile

from dfs.modules.apk.secrets import (
    mask_secret,
    scan_archive_for_secrets,
    scan_text_for_secrets,
    shannon_entropy,
)
from dfs.modules.security.mitre import mitre_mobile_summary


def test_shannon_entropy() -> None:
    assert shannon_entropy("") == 0.0
    assert shannon_entropy("aaaaaa") == 0.0
    # High entropy string
    ent = shannon_entropy("aB9#kL2$zX8!pQ5^")
    assert ent > 3.5


def test_mask_secret() -> None:
    assert mask_secret("short") == "****"
    assert mask_secret("AKIAIOSFODNN7EXAMPLE") == "AKIA...MPLE"


def test_scan_text_for_secrets() -> None:
    sample_text = """
    # Configuration
    AWS_KEY=AKIAIOSFODNN7EXAMPLE
    FIREBASE_KEY=AIzaSyA8_EXAMPLE_API_KEY_1234567890
    GITHUB=ghp_1234567890abcdefghijklmnopqrstuvwx
    STRIPE=sk_live_1234567890abcdefghijklmn
    SLACK_BOT=xoxb-123456789012-1234567890123-abcdefghijklmnopqrstuvwx
    SLACK_WEBHOOK=https://hooks.slack.com/services/T12345678/B12345678/abcdefghijklmnopqrstuvwx
    PRIVATE=-----BEGIN RSA PRIVATE KEY-----
    MIIEowIBAAKCAQEA0
    -----END RSA PRIVATE KEY-----
    """
    matches = scan_text_for_secrets(sample_text, filename="config.properties")
    providers = {m.provider for m in matches}
    assert "aws" in providers
    assert "google_api" in providers
    assert "github_token" in providers
    assert "stripe_key" in providers
    assert "slack_token" in providers
    assert "slack_webhook" in providers
    assert "private_key" in providers


def test_scan_archive_for_secrets(tmp_path: pathlib.Path) -> None:
    apk_file = tmp_path / "mock.apk"
    with zipfile.ZipFile(apk_file, "w") as z:
        z.writestr(
            "assets/keys.json",
            '{"google": "AIzaSyA8_EXAMPLE_API_KEY_1234567890", "aws": "AKIAIOSFODNN7EXAMPLE"}',
        )

    matches = scan_archive_for_secrets(apk_file)
    assert len(matches) >= 2
    providers = {m.provider for m in matches}
    assert {"aws", "google_api"}.issubset(providers)


def test_mitre_mobile_summary() -> None:
    findings = [
        {"id": "debuggable", "title": "App is debuggable"},
        {"id": "cleartext", "title": "Uses cleartext traffic"},
        {"id": "allow_backup", "title": "AllowBackup enabled"},
        {"id": "secret_aws", "title": "Hardcoded AWS Access Key"},
    ]
    summary = mitre_mobile_summary(findings)
    assert summary["technique_count"] >= 3
    assert summary["tactic_count"] >= 2
    tech_ids = {t["technique_id"] for t in summary["techniques"]}
    assert "T1407" in tech_ids  # debuggable
    assert "T1409" in tech_ids  # allow_backup
    assert "T1410" in tech_ids  # secret
