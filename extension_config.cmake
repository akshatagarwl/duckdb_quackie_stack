# This file is included by DuckDB's build system. It specifies which extension to load

# The macros use JSON functions; link json so tests run without an install step.
duckdb_extension_load(json)

duckdb_extension_load(quackie_stack
    SOURCE_DIR ${CMAKE_CURRENT_LIST_DIR}
    LOAD_TESTS
)
