"""Command line interface: a thin layer over `core` and `store`."""

from __future__ import annotations

import argparse
import re
import secrets
import sys
from collections.abc import Sequence
from pathlib import Path

from cryptography import x509

from . import core
from .store import Record, Store, write_private

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class CliError(Exception):
    pass


def _write_crl(store: Store) -> None:
    ca_cert, ca_key = store.load_ca()
    previous = store.load_crl()
    number = 1
    if previous is not None:
        existing = previous.extensions.get_extension_for_class(x509.CRLNumber)
        number = existing.value.crl_number + 1
    crl = core.build_crl(ca_cert, ca_key, store.revoked(), crl_number=number)
    store.save_crl(core.crl_pem(crl))
    print(f"CRL #{number} written to {store.crl_path}")
    print(f"CRL expires {crl.next_update_utc:%Y-%m-%d}: regenerate and redeploy first")


def cmd_init(store: Store, args: argparse.Namespace) -> None:
    if store.exists():
        msg = f"a CA already exists under {store.root}; refusing to overwrite it"
        raise CliError(msg)
    cert, key = core.create_root(args.cn, days=args.days)
    store.save_ca(core.cert_pem(cert), core.key_pem(key))
    store.save_records([])
    print(f"Root CA '{args.cn}' created: {store.cert_path}")
    _write_crl(store)


def cmd_issue(store: Store, args: argparse.Namespace) -> None:
    name: str = args.name
    if not _NAME_RE.match(name):
        msg = "name may only contain letters, digits, '.', '_' and '-'"
        raise CliError(msg)
    ca_cert, ca_key = store.load_ca()
    cert, key = core.issue_client(ca_cert, ca_key, name, days=args.days)
    serial = format(cert.serial_number, "x")
    password: str = args.password or secrets.token_urlsafe(16)
    bundle = core.export_pkcs12(name, key, cert, ca_cert, password)
    target = store.issued_dir / f"{name}-{serial[:8]}.p12"
    write_private(target, bundle)
    records = store.load_records()
    records.append(
        Record(serial, name, cert.not_valid_after_utc.date().isoformat()),
    )
    store.save_records(records)
    print(f"Issued '{name}' (serial {serial}), valid {args.days} days")
    print(f"Bundle:   {target}")
    print(f"Password: {password}")


def cmd_revoke(store: Store, args: argparse.Namespace) -> None:
    serial = args.serial.lower().removeprefix("0x")
    records = store.load_records()
    match = next((r for r in records if r.serial == serial), None)
    if match is None:
        msg = f"no issued certificate with serial {serial}"
        raise CliError(msg)
    if match.revoked:
        msg = f"serial {serial} was already revoked at {match.revoked_at}"
        raise CliError(msg)
    match.revoked_at = core.utcnow().isoformat()
    store.save_records(records)
    print(f"Revoked '{match.name}' (serial {serial})")
    _write_crl(store)


def cmd_crl(store: Store, _args: argparse.Namespace) -> None:
    _write_crl(store)


def cmd_list(store: Store, _args: argparse.Namespace) -> None:
    for record in store.load_records():
        state = f"REVOKED {record.revoked_at}" if record.revoked else "active"
        print(f"{record.serial}  {record.name}  expires {record.not_after}  {state}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wso-ca", description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(), help="CA directory (default: cwd)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="create the root CA and an empty CRL")
    init.add_argument("--cn", default="WebSelfOps Root CA")
    init.add_argument("--days", type=int, default=3650)
    init.set_defaults(func=cmd_init)

    issue = sub.add_parser("issue", help="issue a client certificate (.p12)")
    issue.add_argument("name")
    issue.add_argument("--days", type=int, default=365)
    issue.add_argument("--password", help="bundle password (default: random)")
    issue.set_defaults(func=cmd_issue)

    revoke = sub.add_parser("revoke", help="revoke a certificate by serial (hex)")
    revoke.add_argument("serial")
    revoke.set_defaults(func=cmd_revoke)

    sub.add_parser("crl", help="regenerate the CRL").set_defaults(func=cmd_crl)
    sub.add_parser("list", help="list issued certificates").set_defaults(func=cmd_list)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        args.func(Store(args.root), args)
    except CliError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0
