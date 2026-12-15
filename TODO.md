# TODO

## Refactor `moduleRules._process_sources`

The method is roughly 100 lines long and currently combines:

- Resolving the configured service.
- Initializing and configuring the service API.
- Discovering supported source methods.
- Selecting the source method for the requested post type.
- Updating source and metadata collections.

Consider extracting helpers such as `_resolve_source_service`,
`_initialize_source_api`, `_find_source_method`, and `_register_source`.
