# Refactoring Opportunities

Reviewed `product_generator_refactored.ipynb` as it currently exists. The notebook already has focused helpers for prompt creation, image encoding, response validation, API requests, persistence, and display. The shared `generate_listing()` path also removes the earlier duplicated request logic. The items below are the remaining issues worth fixing.

## Issues Found

### Monolithic functions

- [x] `load_products()` in cell 4 delegates remote loading, normalization, and fallback selection. `_validate_positive_int()` now shares limit checks with `process_products()`.

### Repeated code

- No major duplicated API or response-processing logic remains. The batch uses `generate_listing()` for each product. Avoid splitting helpers further unless a new repeated pattern appears.

### Silent or unclear failures

- [x] Remote fetching and normalization now run together in `_load_remote_products()`. A fetch or schema/normalization failure is logged and uses the local fallback.
- [ ] When remote loading fails, `load_products()` logs a warning and returns fallback rows, but does not return the selected source or original warning with the data. Preserve source metadata so later output makes it clear whether results came from the remote dataset or local fallback.

### Mixed concerns

- [x] Source selection is now isolated in `_load_products_with_fallback()`, separate from the remote and local loaders.

### Hardcoded values

- [ ] `create_openai_client()` embeds the 30-second timeout and two retries. Move these to named configuration values if they need to vary by environment.
- [ ] `FALLBACK_PRODUCTS` includes a fixed sample record and `images/product1.jpg`. Make the fallback path configurable or document that this is a local demonstration fixture; it currently depends on the notebook's working directory.
- [ ] `DATASET_LIMIT` is 100 while `BATCH_SIZE` is 3, so the notebook may load more remote rows than it processes. Align the limits or explain why the larger sample is needed.

### Persistence and validation

- [x] `save_results()` now refuses an empty batch, preserving the existing output, and uses a temporary file plus atomic replacement for successful writes.
- [x] `_validate_saved_results()` now validates exact record fields and the nested listing with the same rules used for API responses.

## Priority

1. **Expose data source in the output.** The warning identifies remote failures, but the returned dataframe does not record whether remote or fallback data was selected.
2. **Make runtime settings easier to configure.** Expose timeout, retry count, fallback image path, and dataset/batch limits as named settings rather than values embedded in functions or a fixed sample record.
3. **Add focused checks for the boundaries.** Test malformed model JSON, invalid listing fields, remote schema mismatch, missing fallback image, all-failed batches, and unreadable or malformed result files.
