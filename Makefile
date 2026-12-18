# Toolkit entry point. Package-specific build settings live with each package.
.DEFAULT_GOAL := build
HOOK_ME_UP_TARGETS := build test app vsix dist signing-check selftest format lint logo install-dry-run install uninstall test-install editor-extension-check clean
.PHONY: $(HOOK_ME_UP_TARGETS) guides
RECORDINGS ?= $(HOME)/Desktop

$(HOOK_ME_UP_TARGETS):
	$(MAKE) -C packages/hook-me-up $@

# Guide videos for every package with docs/guides/*.json (recordings are never committed).
guides:
	python3 scripts/guide-video/render.py --recordings "$(RECORDINGS)" $(wildcard packages/*/docs/guides/*.json)

.PHONY: prd-twin-test prd-twin-test-install
prd-twin-test:
	$(MAKE) -C packages/prd-twin test
prd-twin-test-install:
	$(MAKE) -C packages/prd-twin test-install

.PHONY: mail-guard-test mail-guard-test-install
mail-guard-test:
	$(MAKE) -C packages/mail-guard test
mail-guard-test-install:
	$(MAKE) -C packages/mail-guard test-install
