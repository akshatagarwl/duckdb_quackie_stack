# Tests for quackie_stack

The `sql` directory holds [SQLLogicTests](https://duckdb.org/dev/sqllogictest/intro.html) that read the synthetic fixtures in `test/data`.
After `make release`, run them with `make test-require`. Unlike `make test`, it fails when a file is skipped.
The tests need network access: some install the `markdown` and `duck_block_utils` extensions from the community repository.
