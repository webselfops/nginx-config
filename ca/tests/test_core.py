import datetime as dt

from cryptography import x509
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import ExtendedKeyUsageOID

from wso_ca import core


def test_root_is_a_constrained_self_signed_ca() -> None:
    cert, _ = core.create_root("Test CA")
    constraints = cert.extensions.get_extension_for_class(x509.BasicConstraints)
    assert constraints.value.ca is True
    assert constraints.value.path_length == 0
    assert cert.subject == cert.issuer
    cert.verify_directly_issued_by(cert)


def test_client_cert_is_signed_by_ca_and_limited_to_client_auth() -> None:
    ca_cert, ca_key = core.create_root("Test CA")
    cert, _ = core.issue_client(ca_cert, ca_key, "alice")
    cert.verify_directly_issued_by(ca_cert)
    eku = cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage)
    assert list(eku.value) == [ExtendedKeyUsageOID.CLIENT_AUTH]
    constraints = cert.extensions.get_extension_for_class(x509.BasicConstraints)
    assert constraints.value.ca is False


def test_crl_lists_revoked_serials_and_is_signed() -> None:
    ca_cert, ca_key = core.create_root("Test CA")
    cert, _ = core.issue_client(ca_cert, ca_key, "alice")
    other, _ = core.issue_client(ca_cert, ca_key, "bob")
    crl = core.build_crl(ca_cert, ca_key, [(cert.serial_number, core.utcnow())])
    assert crl.is_signature_valid(ca_key.public_key())
    assert crl.get_revoked_certificate_by_serial_number(cert.serial_number)
    assert crl.get_revoked_certificate_by_serial_number(other.serial_number) is None


def test_crl_expiry_is_in_the_future() -> None:
    ca_cert, ca_key = core.create_root("Test CA")
    crl = core.build_crl(ca_cert, ca_key, [], days=30)
    assert crl.next_update_utc is not None
    assert crl.next_update_utc > core.utcnow() + dt.timedelta(days=29)


def test_pkcs12_round_trips() -> None:
    ca_cert, ca_key = core.create_root("Test CA")
    cert, key = core.issue_client(ca_cert, ca_key, "alice")
    bundle = core.export_pkcs12("alice", key, cert, ca_cert, "secret")
    loaded_key, loaded_cert, _ = pkcs12.load_key_and_certificates(bundle, b"secret")
    assert loaded_cert == cert
    assert loaded_key is not None
