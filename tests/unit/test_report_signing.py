import pathlib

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
