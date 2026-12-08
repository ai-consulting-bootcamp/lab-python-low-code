# Refactoring Checklist: `starter_code.py`

## Issues found

- [ ] **Missing file:** `open(json_file)` raises a raw `FileNotFoundError`. Nothing says which function failed or what to check.
- [ ] **Invalid JSON:** `json.load` raises a raw `JSONDecodeError`. There's no helpful message and no hint about where the syntax is wrong.
- [ ] **Silent validation failure:** a bare `except: pass` drops invalid products without saying which product failed or why. In `invalid_products.json`, 3 of the 4 products would vanish.
- [ ] **Results lost on API failure:** `results.json` is only written after the loop finishes. If the API fails on product 3, the descriptions for products 1 and 2 are never saved. The API call also has no error handling at all: auth errors, rate limits and network errors all crash it.
- [ ] **Monolithic function:** `generate_product_descriptions()` does eight jobs: load the file, parse the JSON, validate, create the client, build the prompt, call the API, parse the response, and save.
- [ ] **Hardcoded values:**
  - the API key is in the code instead of `.env`;
  - the model (`"gpt-4"`), the prompt template and the output path (`results.json`) can't be changed without editing the code.
- [ ] **Unchecked response:** `response.choices[0].message.content` is assumed to exist and be non-empty.
- [ ] **Silent empty input:** `data.get('products', [])` returns nothing if the `products` key is missing or misspelled, with no warning.
- [ ] **No run summary:** the script never reports how many products succeeded, were skipped, or failed.
- [ ] **Outdated or unused code:** `@validator` is Pydantic v1 syntax (deprecated in v2), and `Field` and `os` are imported but never used.

## Priority

1. Remove the silent failures: show where and why the validation, file and JSON errors happen.
2. Split the monolithic function into helpers, one job each.
3. Handle API and network errors, and keep the results that succeeded.
4. Move the API key and model to `.env`, and make the prompt and output path parameters.
5. Clean up: switch to Pydantic v2 validators, remove unused imports, print a run summary.
