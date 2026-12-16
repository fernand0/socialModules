# TODO

## Remove `moduleRules` parser wrappers

Configuration parsing now lives in `RuleConfigParser`, but `moduleRules`
still exposes compatibility wrappers for the extracted private methods.

Remove the wrappers, including `_process_sources()`, after:

- Migrating direct tests to `RuleConfigParser`.
- Confirming there are no external callers of the private methods.
- Removing the remaining compatibility wrappers and their tests.

## Make publication IDs collision-resistant

`PublicationCache.add_publication()` currently builds IDs from the service
name and the current Unix timestamp in seconds. Two simultaneous publications
to the same service can therefore receive the same ID and overwrite one
another.

Use a UUID or include a higher-resolution timestamp when generating IDs.
