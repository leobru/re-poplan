SHELL := /bin/sh

BUILD_DIR := build
IMAGE := $(BUILD_DIR)/poplan.bin
TRACE := $(BUILD_DIR)/trace.quine
OUTPUT := $(BUILD_DIR)/quine.out
COVERAGE := $(BUILD_DIR)/quine.cov
LISTING := $(BUILD_DIR)/poplan.lst
CALLS := $(BUILD_DIR)/calls.md
DICTIONARY := $(BUILD_DIR)/dictionary.md
CPP_BUILD_DIR := $(BUILD_DIR)/cpp
CPP_ZONE1224_OUTPUT := $(BUILD_DIR)/cpp-zone1224.out
CPP_ZONE1224_INTERPRETED := $(BUILD_DIR)/cpp-zone1224-interpreted.out
CPP_ZONE1224_NORMALIZED := $(BUILD_DIR)/cpp-zone1224.normalized
CPP_ZONE1224_INTERPRETED_NORMALIZED := $(BUILD_DIR)/cpp-zone1224-interpreted.normalized
DISPAK_RUNNER ?= ./tools/run-dispak.sh
ZONE_INPUTS := $(wildcard zone*.pop2)
ZONE_COVERAGES := $(patsubst %.pop2,$(BUILD_DIR)/%.cov,$(ZONE_INPUTS))
COVERAGE_CORPUS := docs/reports/coverage-corpus.md

.PHONY: all image trace listing calls dictionary coverage-corpus cpp cpp-test cpp-run cpp-trivial cpp-quine cpp-zone1224 test clean

all: listing calls dictionary

image: $(IMAGE)

trace: $(TRACE)

listing: $(LISTING)

calls: $(CALLS)

dictionary: $(DICTIONARY)

coverage-corpus: $(COVERAGE_CORPUS)

.PHONY: coverage-expansion
coverage-expansion: cpp image listing coverage-corpus
	python3 tools/coverage-expansion.py --historical

cpp:
	cmake -S . -B $(CPP_BUILD_DIR) -DCMAKE_BUILD_TYPE=Debug
	cmake --build $(CPP_BUILD_DIR)

cpp-test: cpp image
	ctest --test-dir $(CPP_BUILD_DIR) --output-on-failure
	echo '2+2=>' | $(CPP_BUILD_DIR)/poplan > $(BUILD_DIR)/cpp-trivial.out
	./tools/normalize-output.py $(BUILD_DIR)/cpp-trivial.out \
		> $(BUILD_DIR)/cpp-trivial.normalized
	printf '%s\n' '** 4' | diff -u - $(BUILD_DIR)/cpp-trivial.normalized

cpp-run: cpp image
	$(CPP_BUILD_DIR)/poplan

cpp-trivial: cpp image
	echo '2+2=>' | $(CPP_BUILD_DIR)/poplan > $(BUILD_DIR)/cpp-trivial.out
	./tools/normalize-output.py $(BUILD_DIR)/cpp-trivial.out \
		> $(BUILD_DIR)/cpp-trivial.normalized
	printf '%s\n' '** 4' | diff -u - $(BUILD_DIR)/cpp-trivial.normalized

cpp-quine: cpp image
	$(CPP_BUILD_DIR)/poplan --image $(IMAGE) < quine.pop2 \
		> $(BUILD_DIR)/cpp-quine.out
	./tools/normalize-output.py $(BUILD_DIR)/cpp-quine.out \
		> $(BUILD_DIR)/cpp-quine.normalized
	diff -u tests/expected/quine.out $(BUILD_DIR)/cpp-quine.normalized

cpp-zone1224: cpp image
	$(CPP_BUILD_DIR)/poplan --image $(IMAGE) < zone1224.pop2 \
		> $(CPP_ZONE1224_OUTPUT)
	POPLAN_INTERPRET_ONLY=1 $(CPP_BUILD_DIR)/poplan --image $(IMAGE) \
		< zone1224.pop2 > $(CPP_ZONE1224_INTERPRETED)
	./tools/normalize-output.py $(CPP_ZONE1224_OUTPUT) \
		> $(CPP_ZONE1224_NORMALIZED)
	./tools/normalize-output.py $(CPP_ZONE1224_INTERPRETED) \
		> $(CPP_ZONE1224_INTERPRETED_NORMALIZED)
	diff -u $(CPP_ZONE1224_INTERPRETED_NORMALIZED) \
		$(CPP_ZONE1224_NORMALIZED)

test: image
	./tests/run.sh

$(IMAGE): tools/extract-image.sh
	./tools/extract-image.sh $@

$(TRACE) $(COVERAGE) $(OUTPUT) &: tools/run-trace.sh poplan.b6 quine.pop2 | $(BUILD_DIR)
	./tools/run-trace.sh quine.pop2 $(OUTPUT) $(TRACE) $(COVERAGE)

$(LISTING): $(IMAGE) $(TRACE) poplan.sym tools/disassemble.sh
	./tools/disassemble.sh $(IMAGE) $(TRACE) > $@

$(CALLS): $(TRACE) tools/analyze-trace.py
	./tools/analyze-trace.py $(TRACE) > $@

$(DICTIONARY): $(LISTING) $(IMAGE) tools/extract-dictionary.py
	./tools/extract-dictionary.py --image $(IMAGE) $(LISTING) > $@

$(BUILD_DIR)/zone%.cov: zone%.pop2 poplan.b6 | $(BUILD_DIR)
	timeout 10 $(DISPAK_RUNNER) --bootstrap --coverage=$@ poplan.b6 \
		< $< > $(BUILD_DIR)/zone$*.out

$(COVERAGE_CORPUS): $(COVERAGE) $(ZONE_COVERAGES) tools/summarize-coverage.py
	mkdir -p $(dir $@)
	./tools/summarize-coverage.py $(COVERAGE) $(ZONE_COVERAGES) > $@

$(BUILD_DIR):
	mkdir -p $@

clean:
	rm -rf $(BUILD_DIR)

.PHONY: size-optimized size-optimized-test
size-optimized: $(BUILD_DIR)/poplan-size.bin $(BUILD_DIR)/poplan-size.map.json $(BUILD_DIR)/poplan-size.checks

$(BUILD_DIR)/poplan-size.bin $(BUILD_DIR)/poplan-size.map.json $(BUILD_DIR)/poplan-size.checks &: $(IMAGE) $(LISTING) poplan.sym tools/peephole.py tools/optimize-image.py
	python3 tools/optimize-image.py $(IMAGE) $(BUILD_DIR)/poplan-size.bin --listing $(LISTING) --symbols poplan.sym

size-optimized-test: cpp size-optimized
	$(CPP_BUILD_DIR)/poplan_core_tests --optimized-image $(IMAGE) $(BUILD_DIR)/poplan-size.bin $(BUILD_DIR)/poplan-size.checks
	python3 tests/size-optimized.py --executable $(CPP_BUILD_DIR)/poplan --image $(BUILD_DIR)/poplan-size.bin --output artifacts/size-optimized --historical

.PHONY: closure-packing-test
closure-packing-test: cpp
	python3 tests/closure-packing.py --executable $(CPP_BUILD_DIR)/poplan_native_guard --output artifacts/packed-closures

.PHONY: packed-image packed-image-test
packed-image: $(BUILD_DIR)/poplan-packed.bin $(BUILD_DIR)/poplan-packed.map.json $(BUILD_DIR)/poplan-packed.symbols

$(BUILD_DIR)/poplan-packed.bin $(BUILD_DIR)/poplan-packed.map.json $(BUILD_DIR)/poplan-packed.symbols &: $(IMAGE) tools/packed-image.py tools/make-poplib.py
	python3 tools/packed-image.py $(IMAGE) $(BUILD_DIR)/poplan-packed.bin

packed-image-test: cpp packed-image
	python3 tests/packed-image.py --executable $(CPP_BUILD_DIR)/poplan --probe $(CPP_BUILD_DIR)/poplan_core_tests --historical

.PHONY: stack-closure-image stack-closure-test
stack-closure-image: $(BUILD_DIR)/poplan-stack-closures.bin $(BUILD_DIR)/poplan-stack-closures.map.json $(BUILD_DIR)/poplan-stack-closures.symbols

$(BUILD_DIR)/poplan-stack-closures.bin $(BUILD_DIR)/poplan-stack-closures.map.json $(BUILD_DIR)/poplan-stack-closures.symbols &: $(IMAGE) tools/stack-closure-image.py tools/packed-image.py tools/make-poplib.py
	python3 tools/stack-closure-image.py $(IMAGE) $(BUILD_DIR)/poplan-stack-closures.bin

stack-closure-test: cpp stack-closure-image
	python3 tests/stack-closure-image.py --executable $(CPP_BUILD_DIR)/poplan --probe $(CPP_BUILD_DIR)/poplan_core_tests --historical

# Independent modern interpreter; this target does not depend on image extraction.
.PHONY: standalone standalone-test standalone-sanitize
standalone:
	cmake -S standalone -B $(BUILD_DIR)/standalone -DCMAKE_BUILD_TYPE=Debug
	cmake --build $(BUILD_DIR)/standalone

standalone-test: standalone
	ctest --test-dir $(BUILD_DIR)/standalone --output-on-failure

standalone-sanitize:
	cmake -S standalone -B $(BUILD_DIR)/standalone-sanitize -DCMAKE_BUILD_TYPE=Debug -DPOPLAN_SANITIZERS=ON
	cmake --build $(BUILD_DIR)/standalone-sanitize
	ASAN_OPTIONS=detect_leaks=0 ctest --test-dir $(BUILD_DIR)/standalone-sanitize --output-on-failure
