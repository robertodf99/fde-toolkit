# Toolkit entry point. Tool-specific build settings live with each tool.
.DEFAULT_GOAL := build
HOOK_ME_UP_TARGETS := build test app vsix dist signing-check selftest format lint logo install-dry-run install uninstall test-install editor-extension-check clean
.PHONY: $(HOOK_ME_UP_TARGETS) guides
RECORDINGS ?= $(HOME)/Desktop

$(HOOK_ME_UP_TARGETS):
	$(MAKE) -C tools/hook-me-up $@

# Guide videos for every module with docs/guides/*.json (recordings are never committed).
guides:
	python3 scripts/guide-video/render.py --recordings "$(RECORDINGS)" $(wildcard tools/*/docs/guides/*.json methodology/*/docs/guides/*.json)

.PHONY: prd-twin-test prd-twin-test-install prd-twin-check
prd-twin-test:
	$(MAKE) -C tools/prd-twin test
prd-twin-test-install:
	$(MAKE) -C tools/prd-twin test-install
prd-twin-check:
	$(MAKE) -C tools/prd-twin check-example
