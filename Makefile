PROJ_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))

# Configuration of extension
EXT_NAME=quackie_stack
EXT_CONFIG=${PROJ_DIR}extension_config.cmake

# Include the Makefile from extension-ci-tools
# DuckDB reports a dev version unless told the tag. A local build must match the v2.0.1 CLI
# that loads it. Change this with the duckdb submodule.
OVERRIDE_GIT_DESCRIBE ?= v2.0.1

include extension-ci-tools/makefiles/duckdb_extension.Makefile

# `make test` passes when `require quackie_stack` skips every file. This target fails
# instead, and prints the assertion count to report.
.PHONY: test-require
# The tests that need markdown and duck_block_utils install them from the community repository.
test-require:
	./build/release/test/unittest --require quackie_stack "$(TESTS_BASE_DIRECTORY)*"
