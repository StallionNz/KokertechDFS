import os
import pathlib
import stat

from dfs.modules.reporting.chain_of_custody import (
    generate_examiner_keypair,
    sign_file_with_rsa,
    sign_report_file,
    verify_report_signature,
)


def test_rsa_report_signing_and_verification(tmp_path: pathlib.Path) -> None:
    # 1. Generate keys
    priv_path, pub_path = generate_examiner_keypair(tmp_path, key_name="test_examiner")
    assert priv_path.exists()
    assert pub_path.exists()

    # 2. Sign file
    report_file = tmp_path / "forensic_report.html"
    report_file.write_text("<h1>Forensic Evidence Summary</h1>", encoding="utf-8")
    sig_file = sign_file_with_rsa(report_file, priv_path)
    assert sig_file.exists()

    # 3. Verify signature
    res = verify_report_signature(report_file, sig_file, public_key_path=pub_path)
    assert res["status"] == "verified"
    assert res["algorithm"] == "RSA-PSS-SHA256"

    # 4. Tamper with report
    report_file.write_text("<h1>Altered Content by Attacker</h1>", encoding="utf-8")
    res_tampered = verify_report_signature(report_file, sig_file, public_key_path=pub_path)
    assert res_tampered["status"] == "invalid"


def test_sign_report_file_with_private_key(tmp_path: pathlib.Path) -> None:
    priv_path, _ = generate_examiner_keypair(tmp_path, key_name="examiner2")
    report = tmp_path / "report.pdf"
    report.write_bytes(b"%PDF-1.4 sample content")

    res = sign_report_file(report, private_key_path=priv_path)
    assert res["status"] == "signed"
    assert res["algorithm"] == "RSA-PSS-SHA256"
    assert pathlib.Path(res["signature_path"]).exists()


def test_the_examiner_key_is_created_owner_only(monkeypatch, tmp_path: pathlib.Path) -> None:
    """``write_bytes`` leaves the private key at the umask, 0644 under the usual 022.

    The key authenticates every signed report and certification, so it must exist
    with ``0600`` from the moment it is created - a later ``chmod`` leaves the
    window open, which is the reasoning `dfs/modules/forensics/snapshot.py:46`
    already documents for the snapshot key.
    """
    opened: list[tuple[str, int, int]] = []
    real_open = os.open

    def recording_open(path, flags, mode=0o777, *, dir_fd=None):  # type: ignore[no-untyped-def]
        opened.append((str(path), flags, mode))
        if dir_fd is None:
            return real_open(path, flags, mode)
        return real_open(path, flags, mode, dir_fd=dir_fd)

    monkeypatch.setattr(os, "open", recording_open)

    priv_path, pub_path = generate_examiner_keypair(tmp_path / "keys", key_name="unit")

    key_calls = [entry for entry in opened if entry[0].endswith("unit_private.pem")]
    assert key_calls, "the private key was written without os.open, so it carries no mode"
    assert len(key_calls) == 1, opened
    _, flags, mode = key_calls[0]
    assert mode == 0o600, f"private key created with mode {oct(mode)}"
    assert flags & os.O_CREAT and flags & os.O_WRONLY
    assert priv_path.is_file() and pub_path.is_file()
    # Windows has no POSIX mode bits to narrow; the mode argument is the assertion
    # that holds on every platform.
    if os.name == "posix":
        assert stat.S_IMODE(priv_path.stat().st_mode) & 0o077 == 0


def test_a_private_key_left_wider_is_narrowed(tmp_path: pathlib.Path) -> None:
    """``O_TRUNC`` keeps an existing file's mode, so the second control is a chmod."""
    keys = tmp_path / "keys"
    keys.mkdir()
    stale = keys / "unit_private.pem"
    stale.write_bytes(b"old key material")
    if os.name == "posix":
        os.chmod(stale, 0o644)
        assert stat.S_IMODE(stale.stat().st_mode) == 0o644

    priv_path, _ = generate_examiner_keypair(keys, key_name="unit")

    assert priv_path.is_file()
    if os.name == "posix":
        assert stat.S_IMODE(priv_path.stat().st_mode) & 0o077 == 0


def test_a_private_key_signature_is_binary_and_says_so(tmp_path: pathlib.Path) -> None:
    """A ``.asc`` is armoured by convention; these bytes are raw RSA-PSS.

    ``armor`` defaults to true and used to name a raw PSS signature ``<report>.asc``
    while returning ``"armor": True``, so a verifier that treats the suffix as
    armour (gpg does) rejected a signature that is cryptographically valid.
    """
    priv_path, pub_path = generate_examiner_keypair(tmp_path / "keys", key_name="unit")
    report = tmp_path / "report.html"
    report.write_text("<h1>Forensic Evidence Summary</h1>", encoding="utf-8")

    res = sign_report_file(report, private_key_path=priv_path)

    assert res["status"] == "signed"
    sig_path = pathlib.Path(res["signature_path"])
    assert res["armor"] is False
    assert sig_path.suffix == ".sig"
    assert not sig_path.read_bytes().startswith(b"-"), "binary PSS is not armour"
    verdict = verify_report_signature(report, sig_path, public_key_path=pub_path)
    assert verdict["status"] == "verified"

    explicit = sign_report_file(report, private_key_path=priv_path, armor=False)
    assert explicit["armor"] is False
    assert pathlib.Path(explicit["signature_path"]).suffix == ".sig"
