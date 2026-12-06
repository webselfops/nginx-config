# CA project. Normally run through the root Makefile (make -C ca ...).
# Every recipe is a single simple command so it behaves the same under sh,
# cmd and PowerShell.

RUN := uv run --frozen --no-sync

.DEFAULT_GOAL := check
.PHONY: setup check check-format check-ruff check-pyright check-pytest \
        fix fix-ruff fix-format init issue revoke crl list

setup: ; uv sync

check: check-format check-ruff check-pyright check-pytest
check-format: ; $(RUN) ruff format --check .
check-ruff: ; $(RUN) ruff check .
check-pyright: ; $(RUN) pyright --warnings
check-pytest: ; $(RUN) pytest

# fix-format must run after fix-ruff: ruff's fixes can leave code unformatted.
fix: fix-format
fix-ruff: ; $(RUN) ruff check --fix .
fix-format: fix-ruff ; $(RUN) ruff format .

init: ; $(RUN) wso-ca init
issue: ; $(if $(NAME),,$(error NAME is required: make ca-issue NAME=alice)) $(RUN) wso-ca issue $(NAME)
revoke: ; $(if $(SERIAL),,$(error SERIAL is required: see make ca-list)) $(RUN) wso-ca revoke $(SERIAL)
crl: ; $(RUN) wso-ca crl
list: ; $(RUN) wso-ca list
