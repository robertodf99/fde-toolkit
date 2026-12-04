.PHONY: test test-install check-example view-example export-example clean
EXAMPLE := examples/invoice-extraction

test:
	uv run --locked python -m unittest discover -s tests -v
test-install:
	bash tests/test-install.sh
check-example:
	uv run --locked prd-twin check --root $(EXAMPLE) --strict
view-example:
	uv run --locked prd-twin view --root $(EXAMPLE)
export-example:
	uv run --locked prd-twin export --mermaid --root $(EXAMPLE)
clean:
	rm -rf $(EXAMPLE)/.prd-twin/build
