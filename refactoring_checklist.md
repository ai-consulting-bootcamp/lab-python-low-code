# Step 1: Analysis of the starter code (`starter_code.py`)

## Analysis questions
1. **What happens if `products.json` doesn't exist?** `open()` raises a raw `FileNotFoundError` traceback. No message says which file or where to look.
2. **What happens if the JSON is invalid?** `json.load()` raises a cryptic `JSONDecodeError`, with no friendly hint about which line to fix.
3. **What happens if product validation fails?** `except: pass` swallows it. The product silently disappears and nobody knows why (**silent failure**).
4. **What happens if the API call fails?** No try/except at all. One failed product crashes the whole run, and every result so far is lost (nothing gets saved).
5. **What functions do multiple things?** `generate_product_descriptions()` does everything: load file, validate, build prompt, call API, parse response, save results.
6. **Where is code repeated or should be a helper?** Prompt building, response parsing, output formatting and file loading/saving are all inline and can't be reused or tested.

## Issues found
- [ ] `generate_product_descriptions()` does too much (load + validate + prompt + API + parse + save)
- [ ] Bare `except: pass` hides validation errors (silent failure)
- [ ] No error message when the file is missing
- [ ] No helpful message when the JSON is malformed
- [ ] No error handling around the API call (no retry, no context, crash loses all work)
- [ ] API key hardcoded as `"your-api-key-here"` (should come from `.env`)
- [ ] Hardcoded model (`gpt-4`), prompt and output path `results.json`
- [ ] Uses deprecated Pydantic v1 `@validator` (we have Pydantic 2.14, should be `@field_validator` or `Field(gt=0)`)
- [ ] No tests, no logging

## Priority
1. Remove the silent failure: show WHAT, WHERE and WHY for every error.
2. Split the one big function into single-job helpers.
3. Move the key, model and paths out of the code (`.env` and constants).
