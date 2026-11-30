PROJ_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))

# Configuration of extension
EXT_NAME=chatlog
EXT_CONFIG=${PROJ_DIR}extension_config.cmake

# Include the Makefile from extension-ci-tools
include extension-ci-tools/makefiles/duckdb_extension.Makefile

# `make test` passes when `require chatlog` skips every file. This target fails
# instead, and prints the assertion count to report.
.PHONY: test-require
test-require:
	./build/release/test/unittest --require chatlog "$(TESTS_BASE_DIRECTORY)*"
