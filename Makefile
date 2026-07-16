.PHONY: sync check-upstream regen-patches build bump-patch bump-minor

sync:
	./scripts/sync-upstream.sh

check-upstream:
	./scripts/sync-upstream.sh --check

regen-patches:
	./scripts/sync-upstream.sh --regen-patches

build:
	python3 -m build

bump-patch:
	./scripts/sync-upstream.sh --bump patch

# Sync a specific upstream ref, e.g. make sync-ref REF=v4.9.0
sync-ref:
	./scripts/sync-upstream.sh --ref "$(REF)"
