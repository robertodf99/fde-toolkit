# Suggested PR validation

Suggest this workflow if the repository has no equivalent gate. Set
`<REVIEWED_TOOLKIT_COMMIT_SHA>` to the full reviewed toolkit commit containing
PRD Twin before using it. Keep the toolkit pinned; update that SHA in a reviewed
PR. Pin the commit SHA a reviewed `prd-twin-vX.Y.Z` release tag points to.
The SHA placeholder deliberately cannot resolve as a moving branch/tag.

Run on every PR, so code changes in any language and `.prd-twin/**` changes are
covered without maintaining a fragile extension/path allowlist. Add repo-specific
path exclusions only when the repository's required-check rules support skips.

```yaml
name: PRD Twin
on: [pull_request]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
          path: project
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          repository: robertodf99/fde-toolkit
          ref: <REVIEWED_TOOLKIT_COMMIT_SHA>
          persist-credentials: false
          path: toolkit
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
        with:
          version: '0.12.19'
          python-version: '3.14'
      - run: uv run --project toolkit/packages/prd-twin --locked prd-twin check --root project --strict
```

The gate validates the manifest and evidence paths. It does not infer a graph
from code or prove requirement implementation. Run the update skill during the
feature PR to keep semantic links current. No generated HTML/SQLite is required.
