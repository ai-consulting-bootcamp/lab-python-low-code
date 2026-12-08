# Lab Proof: From hacky script to "we could ship this" (M2.02)

Path chosen: **Path 2, refactor the provided starter code** (`starter_code.py`).

Supporting files in this folder:
- [refactoring_checklist.md](refactoring_checklist.md): Step 1 analysis (6 questions, 9 issues, top 3 priorities)
- [starter_code.py](starter_code.py): the original "hacky" script
- [product_generator_refactored.py](product_generator_refactored.py): refactored script (helpers, Pydantic validation, clear errors, logging)
- [openai_wrapper.py](openai_wrapper.py): reusable API wrapper with retry + exponential backoff
- [test_scenarios.py](test_scenarios.py) and [test_output.txt](test_output.txt): 6 error scenarios and their output
- [test_product_generator.py](test_product_generator.py) and [pytest_output.txt](pytest_output.txt): 8 automated tests
- [product_generator.log](product_generator.log): timestamped log of the full test run
- [results.json](results.json) and [results_invalid.json](results_invalid.json): final outputs

## Deliverables checklist
- [x] Refactored code: `product_generator_refactored.py` (+ `openai_wrapper.py`)
- [x] Before/after: `starter_code.py` (before) vs `product_generator_refactored.py` (after), analysis in `refactoring_checklist.md`
- [x] Sample JSON files: `products.json`, `invalid_products.json`, `malformed.json` (see below)
- [x] Run trace: `test_output.txt`, `product_generator.log`, `pytest_output.txt`
- [x] Output records: `results.json`, `results_invalid.json`
- [x] This proof file

## Sample JSON files (test data)
| File | Purpose | Content |
|---|---|---|
| [products.json](products.json) | Valid input, exactly the structure from the instructions | P001 Wireless Bluetooth Headphones 99.99, P002 Smart Watch 249.99, P003 Laptop Stand 49.99 |
| [invalid_products.json](invalid_products.json) | Validation errors | P101 negative price (-15), P102 missing `name`, P103 valid Desk Mat 19.99 |
| [malformed.json](malformed.json) | Invalid JSON syntax | missing comma on line 6 |
| `missing.json` (does not exist on purpose) | Missing-file test | used in scenario 2 |

## 1. Goal and artifact
**Goal:** turn a one-function script that hides errors (`except: pass`), hardcodes the API key and crashes or fails silently, into code a teammate could maintain and ship.

**Artifact:** `product_generator_refactored.py` + `openai_wrapper.py`.
- **Helper functions, one job each:** `load_json_file`, `validate_product_data`, `create_product_prompt`, `parse_api_response`, `format_output`.
- **Orchestration:** `main()` only calls `load_and_validate_products`, `process_products`, `save_results`.
- **Validation:** Pydantic `Product` model (`price: float = Field(gt=0)`) rejects bad rows and reports which field and why.
- **Errors:** every error says WHAT (exception type), WHERE (function, file, line/column, product ID) and WHY plus a suggestion. No silent `except: pass`.
- **Security:** API key read from `.env` (git-ignored), never hardcoded. Model changed from `gpt-4` to `gpt-4o-mini`.
- **Wrapper:** `OpenAIWrapper.chat()` retries rate-limit, timeout and network errors with backoff (1s, 2s, 4s) and does **not** retry permanent errors such as a wrong key (401).
- **Logging:** `logging` writes to the screen and to `product_generator.log` with timestamps and levels.

## 2. One run and its evidence
Command: `python test_scenarios.py | tee test_output.txt` (full output in `test_output.txt`, timestamps in `product_generator.log`).

| # | Scenario | What the code reported |
|---|---|---|
| 1 | Valid `products.json` | Loaded 3 valid of 3, saved 3 results |
| 2 | Missing file | `FileNotFoundError` in `load_json_file()`, shows file name and current directory |
| 3 | Malformed JSON | `JSONDecodeError`, file `malformed.json`, **line 6, column 7**, "Expecting ',' delimiter" |
| 4 | Invalid data | P101 `price: Input should be greater than 0`, P102 `name: Field required`; loaded 1 of 3, saved P103 only |
| 5 | Wrong API key | `AuthenticationError`, status 401, log: `not retrying` |
| 6 | No server (network) | `APIConnectionError`, log: retry in 1s, retry in 2s, `gave up after 3 attempts` |

Automated tests: `pytest -v` gives **8 passed** (see `pytest_output.txt`).

## 3. Final output
`results.json` holds 3 generated descriptions (P001 Wireless Bluetooth Headphones, P002 Smart Watch, P003 Laptop Stand), each as `{product_id, name, description}`. Example (P003):

> Elevate your workspace with our sleek Laptop Stand, meticulously designed for comfort and functionality. Crafted from durable aluminum, this adjustable height stand not only enhances your posture but also features smart cable management to keep your area tidy. [...]

`results_invalid.json` shows the program keeps going when some rows are bad: only the valid P103 Valid Desk Mat was generated.

## 4. Failure or limitation
- **Failure seen and fixed:** the original starter code used `except: pass`, so a bad product or a failed API call produced nothing and no message. Now each failure is printed/logged and the loop continues with the next product.
- **Limitations:**
  - Descriptions are not checked for quality or length (the model sometimes writes 3+ sentences).
  - The wrapper retries only within one run; there is no cache, so re-running costs API calls again.
  - Prices are put into the prompt, so the model sometimes repeats the price in the text.
  - The pytest wrapper test waits for real retries (~1s), so the test suite is not instant.

## 5. Reusable rule for my next lab
**Never write `except: pass`.** Every `except` must say WHAT failed, WHERE (function, file, line, record ID) and WHAT TO DO, then either skip that one item on purpose or re-raise. Retry only temporary errors (rate limit, timeout, network) with backoff, never permanent ones like a wrong key. Keep the API key in a git-ignored `.env`.

**First failure I would monitor daily:** `AuthenticationError` / `APIConnectionError` in `product_generator.log` (ERROR lines from `openai_wrapper`), because if the API key expires or the network fails, no descriptions are produced at all.

**Main challenge:** making errors visible without stopping the whole run: bad products are skipped and reported, while a broken input file stops loudly.
**What I learned:** good error messages answer WHAT, WHERE and WHY, and a small wrapper class is the right place for retry logic.
