PY ?= python3
export PYTHONPATH := src

.PHONY: run test full demo docker
run:      ## build-free end-to-end run on sample data (<3 min): generate -> audit -> score -> benchmark -> reports/
	$(PY) -m voiceguard.cli run --calls 30000 --out reports
test:     ## unit + edge-case + invariant suite
	$(PY) -m pytest -q
full:     ## the 100,000-calls/day scale run
	$(PY) -m voiceguard.cli run --calls 100000 --out reports
demo:     ## live kill-switch demo
	$(PY) -m voiceguard.cli stream-demo
docker:
	docker build -t voiceguard . && docker run --rm -v $$(pwd)/reports:/app/reports voiceguard
