PYTHON ?= python3
BUILD_DIR := build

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

fetch-nyiso:
	PYTHONPATH=src $(PYTHON) -m nodex.iso_connector --fetch-range $(START) $(END)

clean:
	rm -rf $(BUILD_DIR) artifacts/*.csv
