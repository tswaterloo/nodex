PYTHON ?= python3
export PYTHONPATH := src

.PHONY: all study serve refresh build test grid
all: study test

study:
	$(PYTHON) -m nodex.study

serve:
	$(PYTHON) -m http.server 8765 --bind 127.0.0.1 --directory docs

refresh:
	$(PYTHON) -m nodex.nyiso

build:
	cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
	cmake --build build -j

test: build
	$(PYTHON) -m unittest discover -s tests -v

grid: build
	$(PYTHON) -m nodex.grid_lab

.PHONY: note
note:
	$(PYTHON) scripts/market_note.py
