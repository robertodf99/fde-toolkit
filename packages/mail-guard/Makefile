.PHONY: test test-install test-browser
PYTHON ?= python3

test:
	$(PYTHON) -B -m unittest discover -s tests -p 'test_*.py'
	node --test tests/test_extension.mjs
	$(PYTHON) -m json.tool extension/manifest.json > /dev/null

test-install:
	bash tests/test-install.sh

# Set MAIL_GUARD_CHROME to the Chrome stable executable. Uses a disposable profile.
test-browser:
	node tests/browser-check.mjs
