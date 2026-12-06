# WebSelfOps nginx config

Private certificate authority for the mTLS client certificates of the
WebSelfOps reverse proxy.

| Directory | What |
|---|---|
| `ca/` | uv project: private CA library and `wso-ca` CLI |

Run `make` to see every command.

## Prerequisites

GNU make 4.0+, [uv](https://docs.astral.sh/uv/), git-crypt and GnuPG.

| OS | Install |
|---|---|
| macOS | `brew install uv git-crypt gnupg make` (macOS ships make 3.81: use `gmake`, or put `/opt/homebrew/opt/make/libexec/gnubin` on PATH) |
| Ubuntu | `sudo apt install git-crypt gnupg make` and install uv |
| Windows | `winget install astral-sh.uv GnuWin32.Make`; git-crypt and gpg via WSL or Gpg4win |

## First-time setup (after cloning)

```
make unlock     # needs your GPG key to be added by a collaborator, see below
make setup
make check
```

`git-crypt init` was run once when the repository was created, so there is
no make target for it. `make setup` does not touch git-crypt, so it works
without the key; `make check` never needs the CA private key either, which is
why CI runs without it.

## git-crypt

`ca/private/**` is encrypted at rest. To add a collaborator: they send you their
public key, you `gpg --import` it, then run `make git-crypt-add-user GPG_ID=<id>`
and push the commit it creates. Back up the symmetric key with
`make git-crypt-export-key KEY_FILE=...` and store it **outside** the repo.

## Private CA

```
make ca-init                 # once; already done, certs/ca.crt is committed
make ca-issue NAME=alice     # prints the .p12 password once
make ca-list
make ca-revoke SERIAL=<hex>
```

Regenerate the CRL at least yearly:
**nginx rejects every client once the CRL has expired.** The CRL's expiry is
printed by `make ca-crl`. Issued `.p12` files in `ca/issued/` are gitignored
because they contain client private keys. Hand them over through a secure
channel, with the password sent separately.
