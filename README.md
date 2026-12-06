# WebSelfOps nginx config

nginx server for WebSelfOps, with HTTPS and mTLS.

- HTTPS with a Let's Encrypt certificate.
- Clients authenticate with mTLS using certificates from our own private CA.
  Without a certificate nginx answers HTTP 401; with a revoked, expired or
  foreign one, HTTP 403.
- `GET /` greets the authenticated client; every other path is HTTP 404.

| Directory | What |
|---|---|
| `ca/` | uv project: private CA library and `wso-ca` CLI |
| `deploy/` | uv project: Ansible playbook and roles (nginx, certbot) |

Run `make` to see every command.

## Prerequisites

GNU make 4.0+, [uv](https://docs.astral.sh/uv/), git-crypt and GnuPG.

| OS | Install |
|---|---|
| macOS | `brew install uv git-crypt gnupg make` (macOS ships make 3.81: use `gmake`, or put `/opt/homebrew/opt/make/libexec/gnubin` on PATH) |
| Ubuntu | `sudo apt install git-crypt gnupg make` and install uv |
| Windows | `winget install astral-sh.uv GnuWin32.Make`; git-crypt and gpg via WSL or Gpg4win. Ansible needs WSL |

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

After revoking, or at least yearly, redeploy so nginx gets the new CRL:
**nginx rejects every client once the CRL has expired.** The CRL's expiry is
printed by `make ca-crl`. Issued `.p12` files in `ca/issued/` are gitignored
because they contain client private keys. Hand them over through a secure
channel, with the password sent separately.

## Deployment

The target is Ubuntu. Ansible needs Linux, macOS or WSL as the control node and
SSH access to the host. The target is given on the command line, as for ssh.

```
make deploy HOST=user@203.0.113.10 ARGS="--check --diff"   # dry run
make deploy HOST=user@203.0.113.10
make deploy HOST=user@203.0.113.10 WSO_DOMAIN=<domain> WSO_CERTBOT_EMAIL=<email>
```

`make deploy` first copies `ca/certs/ca.crt` and `ca/crl/ca.crl` into
`deploy/roles/nginx/files/` (gitignored), so `deploy/` never reads from `ca/`.
The playbook installs nginx and certbot, copies the CA certificate and CRL to
the server (never the CA key), obtains the Let's Encrypt certificate through
nginx's port 80 (ACME webroot), then enables the HTTPS server and restarts
nginx.
Re-running is safe. Certbot's systemd timer handles renewal and reloads nginx.

The domain and the Let's Encrypt contact address default to `WSO_DOMAIN` and
`WSO_CERTBOT_EMAIL` in `deploy/Makefile`; override them on the command line.

## Verifying a deployment

```
curl https://<domain>/                                         # HTTP 401: no client certificate
curl --cert-type P12 --cert alice.p12:PASSWORD https://<domain>/  # greeting
```

A revoked certificate gets HTTP 403.
