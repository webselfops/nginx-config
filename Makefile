# Root Makefile. Needs GNU make 4.0+ (macOS: brew install make, then use gmake).
#
# Portable by construction: every recipe is one simple command, with no pipes,
# &&, $(shell) or env-var syntax, so it runs the same under sh, cmd and
# PowerShell. Sub-projects are driven with $(MAKE) -C.
# Run targets in parallel with -j, e.g. `make -j check`.

ifneq ($(filter 1.% 2.% 3.%,$(MAKE_VERSION)),)
$(error GNU make 4.0 or newer is required, found $(MAKE_VERSION). On macOS: brew install make, then use gmake)
endif

MAKEFLAGS += --output-sync=target

# --output-sync sends each target's output through a temporary file, so the
# tools no longer see a terminal and drop their colors. make records in
# MAKE_TERMOUT whether its own output is a terminal; if so, force colors back
# on. CI sets FORCE_COLOR itself. NO_COLOR=1 (https://no-color.org) opts out.
ifneq ($(MAKE_TERMOUT),)
FORCE_COLOR ?= 1
endif
ifneq ($(FORCE_COLOR),)
ifeq ($(NO_COLOR),)
export FORCE_COLOR
export PY_COLORS := 1
export ANSIBLE_FORCE_COLOR := 1
endif
endif

.DEFAULT_GOAL := help

define HELP
Usage: make <target> [VAR=value]     (add -j to run independent steps in parallel)

Development
  make setup                          Install dependencies for ca/ and deploy/ (uv sync)
  make check                          Format check, ruff, pyright, tests, ansible-lint, syntax check
  make fix                            Apply ruff fixes and formatting, ansible-lint --fix
  make doctor                         Verify uv, git-crypt and gpg are installed

Private CA (mTLS client certificates)
  make ca-init                        Create the root CA and empty CRL (one time only)
  make ca-issue NAME=alice            Issue a client certificate; writes ca/issued/*.p12
  make ca-list                        List issued certificates and their serials
  make ca-revoke SERIAL=<hex>         Revoke a certificate and regenerate the CRL
  make ca-crl                         Regenerate the CRL (it expires after 365 days)

Deployment (needs Linux, macOS or WSL as the Ansible control node)
  make deploy HOST=user@ip            Run the playbook on that host (user@ optional, as with ssh)
  make deploy HOST=user@ip ARGS="--check --diff"   Dry run
  make deploy HOST=user@ip WSO_DOMAIN=<domain> WSO_CERTBOT_EMAIL=<email>
                                      Override the defaults in deploy/Makefile

git-crypt (the CA private key is encrypted; `git-crypt init` was run once already)
  make unlock                         Unlock after cloning (needs your GPG key and a clean tree)
  make lock                           Lock the repository again
  make git-crypt-status               Show which files are encrypted
  make git-crypt-add-user GPG_ID=<id> Grant a collaborator access; creates a commit
  make git-crypt-export-key KEY_FILE=<path>
                                      Export the symmetric key for backup. Keep it OUT of the repo
  make git-crypt-unlock-key KEY_FILE=<path>
                                      Unlock with an exported key instead of GPG
endef

.PHONY: help setup setup-ca setup-deploy check check-ca check-deploy \
        fix fix-ca fix-deploy doctor doctor-uv doctor-git-crypt doctor-gpg \
        ca-init ca-issue ca-list ca-revoke ca-crl deploy \
        unlock lock git-crypt-unlock git-crypt-lock git-crypt-status \
        git-crypt-add-user git-crypt-export-key git-crypt-unlock-key

help: ; $(info $(HELP))

setup: setup-ca setup-deploy
setup-ca: ; $(MAKE) -C ca setup
setup-deploy: ; $(MAKE) -C deploy setup

check: check-ca check-deploy
check-ca: ; $(MAKE) -C ca check
check-deploy: ; $(MAKE) -C deploy check

fix: fix-ca fix-deploy
fix-ca: ; $(MAKE) -C ca fix
fix-deploy: ; $(MAKE) -C deploy fix

doctor: doctor-uv doctor-git-crypt doctor-gpg
doctor-uv: ; uv --version
doctor-git-crypt: ; git-crypt --version
doctor-gpg: ; gpg --version

ca-init: ; $(MAKE) -C ca init
ca-issue: ; $(MAKE) -C ca issue
ca-list: ; $(MAKE) -C ca list
ca-revoke: ; $(MAKE) -C ca revoke
ca-crl: ; $(MAKE) -C ca crl

# deploy/ never reads from ca/: the CA's public files are copied into the nginx
# role first. $(file) copies inside make itself (both files are PEM text), so no
# shell command is involved and it works the same under sh, cmd and PowerShell.
# The copies are gitignored and refreshed whenever the CA's files change.
DEPLOY_CA_FILES := deploy/roles/nginx/files/ca.crt deploy/roles/nginx/files/ca.crl
deploy/roles/nginx/files/ca.crt: ca/certs/ca.crt ; $(file >$@,$(file <$<))$(info Copied $< to $@)
deploy/roles/nginx/files/ca.crl: ca/crl/ca.crl ; $(file >$@,$(file <$<))$(info Copied $< to $@)

deploy: $(DEPLOY_CA_FILES) ; $(MAKE) -C deploy deploy

unlock: git-crypt-unlock
lock: git-crypt-lock
git-crypt-unlock: ; git-crypt unlock
git-crypt-lock: ; git-crypt lock
git-crypt-status: ; git-crypt status
git-crypt-add-user: ; $(if $(GPG_ID),,$(error GPG_ID is required: make git-crypt-add-user GPG_ID=<key id>)) git-crypt add-gpg-user $(GPG_ID)
git-crypt-export-key: ; $(if $(KEY_FILE),,$(error KEY_FILE is required: make git-crypt-export-key KEY_FILE=<path>)) git-crypt export-key $(KEY_FILE)
git-crypt-unlock-key: ; $(if $(KEY_FILE),,$(error KEY_FILE is required: make git-crypt-unlock-key KEY_FILE=<path>)) git-crypt unlock $(KEY_FILE)
