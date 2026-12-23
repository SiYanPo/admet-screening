.PHONY: help check tables full hashes clean deps test test-fast image-build

help:
	@echo "admet-screening - reproducibility entry points"
	@echo ""
	@echo "  make check     environment, dependencies, data and artefacts (seconds)"
	@echo "  make tables    regenerate Tables 1, 2b, 2c, 3 and verify checksums (under 1 min)"
	@echo "  make full      also retrain all five endpoints (about 1.5 h)"
	@echo "  make hashes    rewrite deposit/EXPECTED_SHA256.json after an intentional change"

check:
	./reproduce.sh --check

tables:
	./reproduce.sh

full:
	./reproduce.sh --full

hashes:
	python tools/verify_table_hashes.py --update

# `make tables` is the default so that a bare `make` does the cheap, useful thing.
default: tables

# A1 依赖预检门（2026-12-08）：先查依赖再跑测试。
# 缺依赖时 pytest 会静默挂起，曾被误诊为性能问题两轮——这里让它第一行就报错。
deps:
	@python -c "import importlib,sys; m=[x for x in ('rdkit','numpy','pandas','scipy','requests','sklearn','yaml') if not __import__('importlib').util.find_spec(x)]; sys.exit('missing required dependency: '+', '.join(m)) if m else print('deps ok')"

test: deps
	python -m pytest tests/ -q --no-header -p no:cacheprovider

test-fast: deps
	python -m pytest tests/ -q --no-header -p no:cacheprovider -x

image-build:
	docker build -f docker/Dockerfile.repro -t admet-screening:2026-12-08 .
	docker inspect --format='{{.Id}}' admet-screening:2026-12-08
