# Refactoring Checklist – Analysis of `starter_code.py` (Path 2, Step 1)

## Answers to the analysis questions

| Question | What actually happens in the starter code |
|---|---|
| What if `products.json` doesn't exist? | Raw `FileNotFoundError` traceback. No hint which path was tried or what the current working directory is. |
| What if the JSON is invalid? | Raw `JSONDecodeError`. Line/column are buried in the traceback, the file name is not shown. |
| What if product validation fails? | **Silent failure.** The bare `except: pass` drops the product. Nobody knows which product was skipped or why. |
| What if the API call fails? | The whole run crashes. Because results are only saved at the very end, **all descriptions generated so far are lost**. |
| Which functions do multiple things? | `generate_product_descriptions()` does 6 jobs: load file, parse JSON, validate, build prompt, call API, save results. |
| Which code could be a helper function? | Prompt creation, response parsing, output formatting, JSON loading, validation of one product. |

## Issues found

- [ ] **Silent validation failure:** bare `except: pass` swallows every error (even `KeyboardInterrupt`) and hides invalid products
- [ ] **One API error kills the whole batch** and loses all previous results (save happens only at the end)
- [ ] **Hardcoded API key** in the source code (security risk, would end up on GitHub)
- [ ] **Monolithic function:** `generate_product_descriptions()` mixes file I/O, validation, API and output → impossible to test one part alone
- [ ] **No error context for file / JSON errors** (no file path, no working directory, no suggestion)
- [ ] **Missing `"products"` key is silent:** `data.get('products', [])` returns `[]` → program "succeeds" with 0 products and writes an empty `results.json`
- [ ] **Response parsing assumes success:** `response.choices[0].message.content` can be `None` or empty, nothing checks that
- [ ] **Hardcoded values:** model `"gpt-4"` (old + expensive), output path `results.json`, prompt text inline
- [ ] **No network error handling:** timeouts / connection errors are not caught
- [ ] **No summary:** the user never learns how many products succeeded, were skipped or failed
- [ ] **Deprecated Pydantic API:** `@validator` is Pydantic v1 style → use `@field_validator` (v2)

## Priority

1. Remove the silent validation failure (show WHICH product and WHICH field is invalid)
2. Make API errors per product: one failure must not kill the batch or lose results
3. Move the API key to `.env` (never in code)
4. Split the monolithic function into helper functions with one responsibility each
5. Add clear error messages (WHAT / WHERE / WHY) for file, JSON, API and network errors
