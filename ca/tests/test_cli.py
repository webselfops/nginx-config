from pathlib import Path

import pytest
from cryptography import x509

from wso_ca.cli import main


def test_init_issue_revoke_flow(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    assert main(["init"]) == 0
    assert (tmp_path / "private" / "ca.key").exists()
    assert (tmp_path / "certs" / "ca.crt").exists()

    assert main(["issue", "alice", "--password", "pw"]) == 0
    assert len(list((tmp_path / "issued").glob("alice-*.p12"))) == 1

    capsys.readouterr()
    assert main(["list"]) == 0
    listing = capsys.readouterr().out
    serial = listing.split()[0]
    assert "active" in listing

    assert main(["revoke", serial]) == 0
    crl = x509.load_pem_x509_crl((tmp_path / "crl" / "ca.crl").read_bytes())
    assert crl.get_revoked_certificate_by_serial_number(int(serial, 16))


def test_init_refuses_to_overwrite_an_existing_ca(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["init"]) == 0
    assert main(["init"]) == 1
    assert "refusing to overwrite" in capsys.readouterr().err


def test_issue_rejects_unsafe_names() -> None:
    assert main(["init"]) == 0
    assert main(["issue", "../evil"]) == 1


def test_revoke_unknown_serial_fails() -> None:
    assert main(["init"]) == 0
    assert main(["revoke", "deadbeef"]) == 1


def test_crl_number_increments() -> None:
    assert main(["init"]) == 0
    assert main(["crl"]) == 0
    crl = x509.load_pem_x509_crl(Path("crl/ca.crl").read_bytes())
    number = crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number
    assert number == 2
