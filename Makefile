PYTHON ?= python3
BUILD_DIR := build
START ?= 20260701
END ?= 20260831

.PHONY: all build test bench serve fetch-nyiso clean

build:
	cmake -S . -B $(BUILD_DIR) -DCMAKE_BUILD_TYPE=Release
	cmake --build $(BUILD_DIR) -j

test: build
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v

bench: build
	./$(BUILD_DIR)/nodex_bench

all: build test
	PYTHONPATH=src $(PYTHON) -m nodex.run_pipeline

serve:
	$(PYTHON) -m http.server 8765 --directory docs

fetch-nyiso: build
	PYTHONPATH=src $(PYTHON) -m nodex.iso_connector --fetch-range $(START) $(END) --out-dir artifacts
	PYTHONPATH=src $(PYTHON) -m nodex.run_pipeline --nyiso-da artifacts/nyiso_live_damlbmp.csv --nyiso-rt artifacts/nyiso_live_rtlbmp.csv --nyiso-label $(START)..$(END)

clean:
	rm -rf $(BUILD_DIR) artifacts/*.csv
