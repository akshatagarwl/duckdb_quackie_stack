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
# read_session needs two community extensions. The test runner has an empty home, so
# the tests load them from this folder.
CHATLOG_DEPS ?= $(HOME)/.duckdb/extensions/v2.0.1/linux_amd64

test-require:
	CHATLOG_DEPS=$(CHATLOG_DEPS) ./build/release/test/unittest --require quackie_stack "$(TESTS_BASE_DIRECTORY)*"
