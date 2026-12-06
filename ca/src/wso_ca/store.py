"""On-disk layout of the CA, rooted at a single directory.

certs/ca.crt     public root certificate
private/ca.key   root private key (encrypted at rest by git-crypt)
crl/ca.crl       revocation list read by nginx
db/issued.json   registry of issued certificates (serials, revocations)
issued/          client .p12 bundles; gitignored, they hold private keys
"""

from __future__ import annotations

import datetime as dt
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


@dataclass
class Record:
    """One issued certificate. The serial is hex: JSON ints lose precision."""

    serial: str
    name: str
    not_after: str
    revoked_at: str | None = None

    @property
    def revoked(self) -> bool:
        return self.revoked_at is not None


def write_private(path: Path, data: bytes) -> None:
    """Write a file readable only by the current user."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)


class Store:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.cert_path = root / "certs" / "ca.crt"
        self.key_path = root / "private" / "ca.key"
        self.crl_path = root / "crl" / "ca.crl"
        self.db_path = root / "db" / "issued.json"
        self.issued_dir = root / "issued"

    def exists(self) -> bool:
        return self.key_path.exists() or self.cert_path.exists()

    def save_ca(self, cert_pem: bytes, key_pem: bytes) -> None:
        self.cert_path.parent.mkdir(parents=True, exist_ok=True)
        self.cert_path.write_bytes(cert_pem)
        write_private(self.key_path, key_pem)

    def load_ca(self) -> tuple[x509.Certificate, ec.EllipticCurvePrivateKey]:
        cert = x509.load_pem_x509_certificate(self.cert_path.read_bytes())
        key = serialization.load_pem_private_key(self.key_path.read_bytes(), None)
        if not isinstance(key, ec.EllipticCurvePrivateKey):
            msg = f"{self.key_path} is not an EC private key"
            raise TypeError(msg)
        return cert, key

    def save_crl(self, crl_pem: bytes) -> None:
        self.crl_path.parent.mkdir(parents=True, exist_ok=True)
        self.crl_path.write_bytes(crl_pem)

    def load_crl(self) -> x509.CertificateRevocationList | None:
        if not self.crl_path.exists():
            return None
        return x509.load_pem_x509_crl(self.crl_path.read_bytes())

    def load_records(self) -> list[Record]:
        if not self.db_path.exists():
            return []
        raw = json.loads(self.db_path.read_text())
        return [Record(**item) for item in raw]

    def save_records(self, records: list[Record]) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(record) for record in records]
        self.db_path.write_text(json.dumps(payload, indent=2) + "\n")

    def revoked(self) -> list[tuple[int, dt.datetime]]:
        return [
            (int(record.serial, 16), dt.datetime.fromisoformat(record.revoked_at))
            for record in self.load_records()
            if record.revoked_at is not None
        ]
