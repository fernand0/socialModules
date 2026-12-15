# TODO

## Remove `moduleRules` parser wrappers

Configuration parsing now lives in `RuleConfigParser`, but `moduleRules`
still exposes compatibility wrappers for the extracted private methods.

Remove the wrappers, including `_process_sources()`, after:

- Migrating direct tests to `RuleConfigParser`.
- Confirming there are no external callers of the private methods.
- Removing the remaining compatibility wrappers and their tests.
