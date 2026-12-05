.PHONY: test test-install check-fixture view-fixture export-fixture clean
FIXTURE := tests/fixtures/sample

test:
	uv run --locked python -m unittest discover -s tests -v
test-install:
	bash tests/test-install.sh
check-fixture:
	uv run --locked prd-twin check --root $(FIXTURE) --strict
view-fixture:
	uv run --locked prd-twin view --root $(FIXTURE)
export-fixture:
	uv run --locked prd-twin export --mermaid --root $(FIXTURE)
clean:
	rm -rf $(FIXTURE)/.prd-twin/build
