# Deploy project. Normally run through the root Makefile (make -C deploy ...).
# Every recipe is a single simple command so it behaves the same under sh,
# cmd and PowerShell.

RUN := uv run --frozen --no-sync

.DEFAULT_GOAL := check
.PHONY: setup check check-lint check-syntax fix deploy

setup: ; uv sync

check: check-lint check-syntax

# Python warnings fail the checks.
check-lint check-syntax: export PYTHONWARNINGS := error

# ansible-lint runs `ansible-config dump`, which makes ansible-core warn that its
# own bundled callbacks (oneline, tree) are deprecated even though nothing here
# uses them. ansible-lint's deprecated-* rules still flag deprecations in our code.
check-lint: export ANSIBLE_DEPRECATION_WARNINGS := False
check-lint: ; $(RUN) ansible-lint --strict

# The inventory only silences "no inventory" warnings; nothing connects to it.
check-syntax: ; $(RUN) ansible-playbook --syntax-check -i localhost, site.yml

fix: ; $(RUN) ansible-lint --fix

# Usage: make deploy HOST=user@ip   (the user@ part is optional, as with ssh)
# Extra ansible-playbook flags: make deploy HOST=user@ip ARGS="--check --diff"

# Defaults for this deployment; override on the command line, e.g.
# make deploy HOST=user@ip WSO_DOMAIN=proxy.example.com WSO_CERTBOT_EMAIL=you@example.com
WSO_DOMAIN ?= webselfops.soare.io
WSO_CERTBOT_EMAIL ?= soaremihai2006@gmail.com

HOST_PARTS := $(subst @, ,$(HOST))
HOST_ADDR := $(lastword $(HOST_PARTS))
HOST_USER := $(if $(word 2,$(HOST_PARTS)),$(word 1,$(HOST_PARTS)))

deploy: ; $(if $(wildcard roles/nginx/files/ca.crt roles/nginx/files/ca.crl),,$(error The CA certificate and CRL are missing from roles/nginx/files: run make deploy from the repository root, which copies them)) $(if $(HOST),,$(error HOST is required: make deploy HOST=user@ip)) $(RUN) ansible-playbook site.yml -i $(HOST_ADDR), $(if $(HOST_USER),-u $(HOST_USER)) -e wso_domain=$(WSO_DOMAIN) -e wso_certbot_email=$(WSO_CERTBOT_EMAIL) $(ARGS)
