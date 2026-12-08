# Lab Proof: From hacky script to "we could ship this"

Entry point for the reviewer. Supporting files sit next to this file. Path 1: refactor my own M1.05 code.

- Notebook (work, with my observations): [lab-python-low-code.ipynb](lab-python-low-code.ipynb)
- Baseline (untouched original M1.05): [baseline_m105_apicalling_chatgpt.ipynb](baseline_m105_apicalling_chatgpt.ipynb)
- Input for the refactored run: [products_m105.json](products_m105.json) and [product_images/](product_images/) (the 20 products from M1.05)
- Output of the run: [listings_refactored.json](listings_refactored.json), [failures_refactored.json](failures_refactored.json)
- Other test data: [products.json](products.json), [invalid_products.json](invalid_products.json), [malformed.json](malformed.json) (not yet adapted to the M1.05 fields)
- Refactored module and pytest file: [product_generator_refactored.py](product_generator_refactored.py), [test_product_generator.py](test_product_generator.py) (57 offline tests, run with `python -m pytest test_product_generator.py -v`)
- Instructions / rubric: [instructions.md](instructions.md), [rubric.md](rubric.md)

## 1. Lab goal and artifact changed
**Goal:** refactor my M1.05 product listing generator (image + product data in, JSON listing out) from a messy notebook into helper functions and modular functions, with error handling that shows WHAT failed, WHERE and WHY, and with tests that cost nothing to run.

**Artifact changed:** the code of `baseline_m105_apicalling_chatgpt.ipynb` (before) became the functions in `lab-python-low-code.ipynb` (after).

## 2. Plan and progress (20-minute blocks)
| Step | What | Status |
|---|---|---|
| 0 | Setup: imports, constants, data files | Done |
| 1 | Select code, keep the baseline | Done. I did not re-run the baseline (every run calls the API); its saved outputs are my baseline |
| 2 | Analyze: refactoring checklist with 5+ issues | Done: 9 issues, 4 priorities (section 3) |
| 3 | Helper functions, each tested alone | Done: 7 helpers, 8 offline tests (section 3b) |
| 4 | Modularize into 7 functions | Done: all tested offline (section 3c) |
| 5 | Error handling: WHAT, WHERE, WHY | Done: missing input file, malformed JSON, invalid products, missing image, API/timeout errors, broken model answers, rules not met, save errors (sections 3d and 5). Not covered: `PermissionError` and non-UTF-8 files in `load_json_file` |
| 6 | Test the refactored code: scenario runs, baseline comparison, module and pytest file | Done: first run of 3 products (section 4), offline scenario table (section 5), before/after comparison (section 4b). The code is exported to [product_generator_refactored.py](product_generator_refactored.py) (run with `python product_generator_refactored.py --limit 3`) and the tests to [test_product_generator.py](test_product_generator.py): 57 passed in pytest, offline, with a fake client (screenshot: [proof_images/step6_pytest.png](proof_images/step6_pytest.png)) |
| 7 | Optional: `OpenAIWrapper` with retry and backoff | Done: retries temporary errors with doubling waits, one standard `ApiCallFailed` error, 6 offline tests (section 10) |
| 8 | Optional: logging | Done: file and console handlers, progress, API calls and retries logged, 5 offline tests (section 10) |

## 3. Refactoring checklist (issues found in the M1.05 code)
Line numbers refer to the baseline notebook file.

**Error handling**
- Step 6 handler loses context: it saves the product ID, `str(e)` and the raw text, but no traceback, so the failing function and line are unknown (near line 832).
- Exhausted retries fail silently: `generate_checked` prints the problems, then returns the last listing in the same shape as a passing one (lines 1351, 1424).
- `parse_listing` does not check the structure: a missing key gives a bare `KeyError` in `check_listing` (lines 753, 1110).
- Only quality failures are retried: no handling, backoff or separate message for API errors, timeouts and rate limits (line 1351).

**Responsibilities, duplication and state**
- `generate_checked` does six jobs: request, parse, validate, retry and return choice, update the global `bonus_tokens`, print diagnostics (line 1351).
- The Step 6 loop is repeated 3 times, and `results`, `failures` and `total_tokens` live at notebook level (line 802).
- `generate_checked` is defined 4 times and `generate_listing` twice, so the result depends on cell execution order.
- Hardcoded values: the absolute `.env` path (twice), `gpt-4o`, `image/jpeg`, and the output file names.
- The listing limits are written in the prompt, in `check_listing` and in the retry text, so they can drift apart.

**Priority:** (1) keep product ID, failed operation and traceback; (2) split `generate_checked` and return an explicit outcome; (3) one set of constants; (4) merge duplicated setup, loops and definitions.

## 3b. Step 3 evidence: helper functions and their tests
Notebook section 3. All tests run offline, with no API calls and no cost.

| Helper | What the test checks |
|---|---|
| `format_error` | message has `ERROR in fn(): Type`, the product ID, and the function name and line where the error was raised |
| `validate_product_data` | an invalid product prints every bad field with the rule and the value received, then returns `None`; a valid product returns a `Product` |
| `encode_image_to_base64` | Base64 decodes back to the original bytes; a missing file raises `FileNotFoundError` naming the path |
| `parse_api_response` | plain JSON, a ```json fence and a plain ``` fence all parse; broken JSON raises `JSONDecodeError`; a missing key raises `ValidationError` |
| `create_product_listing_prompt` | name and category are in the prompt; extra guidance appears only when given; all 7 limit constants appear |
| `format_output` | result has exactly `id`, `name`, `title`, `description`, `features`, `keywords` |

Output of the test cell:
```
tests passed
all helper tests passed
```

Screenshot of the test cell run in the notebook:

![Step 3 helper tests passing](proof_images/step3_helpers_test.png)

Example of the improved validation error (from `validate_product_data`):
```
ERROR in validate_product_data(): ValidationError
  Product ID: abc
  Location: products.json, item 3
  Raised in: validate_product_data(), line 46
  Message: 3 invalid field(s) for '':
    - id: Input should be a valid integer, unable to parse string as an integer [int_parsing], got 'abc'
    - name: String should have at least 1 character [string_too_short], got ''
    - image_path: Field required [missing]
  Suggestion: Required: id (int), name, category, image_path (non-empty text). Fix the fields listed above in the source file.
```

Deliberate change compared with the baseline: the prompt no longer says "expert e-commerce copywriter" and now says to include only claims supported by the product details and the image. The listing limits come from one set of constants.

## 3c. Step 4 evidence: modular functions
| Function | One job | Tests (all offline, fake client) |
|---|---|---|
| `load_and_validate_products` | read the file, keep valid products, report invalid ones | 4 |
| `generate_listing` | the only function that calls the API; client passed in | 3 |
| `check_listing` | return the list of rule problems, using the shared constants | 5 |
| `generate_checked` | generate, parse, check, retry; returns `CheckedListing` (listing, problems, tokens, attempts); no global, no prints | 6 |
| `process_products` | run all products; record expected failures with product ID, function and line, and traceback; bugs are not caught | 5 |
| `save_results` | convert to JSON first, then write; clear errors | 3 |
| `main` | orchestrate and print a summary; `limit` keeps runs cheap | 4 |

Test output lines printed by the notebook:
```
loader tests passed
generate_listing tests passed
check_listing tests passed
generate_checked tests passed
process_products and save_results tests passed
main tests passed
```

Screenshot of the `main` tests (cell [38], last lines of the test code and `main tests passed`):

![Step 4 main tests passing](proof_images/step4_main_test.png)

Failure records produced by the test fixtures (fake client, no API):
```
ERROR in process_products(): FileNotFoundError
  Product ID: 2
  Location: product 2 (Product 2)
  Raised in: encode_image_to_base64(), line 11
  Message: Product image not found at missing/nope.jpg. Check the product's image_path.
  Suggestion: Check the image_path of this product and that the file exists
```
```
ERROR in process_products(): APITimeoutError
  Product ID: 1
  Location: product 1 (Product 1)
  Raised in: _create(), line 14
  Message: Request timed out.
  Suggestion: The request timed out; try again, or raise the client timeout
```
(`_create` is the fake client; with the real library the last line of my own code is `generate_listing`.)
```
ERROR in process_products(): ListingRulesNotMet
  Product ID: 1
  Location: product 1 (Product 1)
  Message: still broken after 2 attempt(s): description has 100 words (need 150-200)
  Suggestion: Review the last listing kept in this record, or allow more attempts
```

## 3d. Step 5 evidence: error handling
Notebook section 5 (demo cell) and section 6 (scenario cell). Everything runs offline; nothing calls the API.

Screenshot of the demo cell (notebook section 5):

![Step 5 input errors](proof_images/step5_load_errors.png)

Real messages (the current folder is shortened in the text below):
```
--- load_json_file('missing.json') raised FileNotFoundError
ERROR in load_json_file(): FileNotFoundError
  Location: file 'missing.json'
  Raised in: load_json_file(), line 17
  Message: no such file (current folder: <lab folder>)
  Suggestion: Check the path and the file name

--- load_json_file('malformed.json') raised InputJSONError
ERROR in load_json_file(): JSONDecodeError
  Location: file 'malformed.json', line 7, column 7
  Raised in: load_json_file(), line 18
  Message: Expecting ',' delimiter; line 7 reads: '"price": 10.0,'
  Suggestion: Check the JSON syntax at line 7; a missing comma or quote just before it is common
```
`malformed.json` has a missing comma at the end of line 6. The decoder gives up at the start of line 7, so the message names line 7 and shows that line.

```
=== model answer is not JSON
ERROR in process_products(): ListingRulesNotMet
  Product ID: 1
  Location: product 1 (Product 1)
  Message: still broken after 2 attempt(s): answer could not be parsed: not valid JSON (line 1, column 1: Expecting value)
  Suggestion: Review the last listing kept in this record, or allow more attempts

=== model answer has the wrong structure
ERROR in process_products(): ListingRulesNotMet
  Product ID: 1
  Location: product 1 (Product 1)
  Message: still broken after 2 attempt(s): answer could not be parsed: listing has the wrong structure (keywords: Field required)
  Suggestion: Review the last listing kept in this record, or allow more attempts
```
A failure record also keeps the last raw answer (`raw_answer`, up to 1,000 characters).

Changes made during step 5:
- `format_error` first reported `raw_decode(), line 361` (inside Python's `json` module). It now skips standard-library frames as well as installed packages, so it reports a line of my own code.
- Python appends `: line 7 column 7 (char 119)` to every `JSONDecodeError` text. A small subclass, `InputJSONError`, prints only my report.
- Tests: 5 new tests for `load_json_file` and `describe_parse_error` ("step 5 helper tests passed"), 2 new tests for `generate_checked`, 1 for the loader, and one new assertion for the failure record.

## 4. Run with input and evidence
- **Command (notebook cell):** `batch = main(limit=3)` with `MODEL = "gpt-4o-mini"`.
- **Input:** [products_m105.json](products_m105.json), 20 products with images in `product_images/`; the first 3 were processed.
- **Printed output:**
```
Validated 20 of 20 products from products_m105.json
Done: 3 listings saved to listings_refactored.json, 0 failed (details in failures_refactored.json), 53469 tokens
```
- **Screenshot of the run** (cell [39]):

![Step 4 run of main(limit=3)](proof_images/step4_batch_test.png)

- **Token check** (one call per model, same product):
```
gpt-4o-mini 8855
gpt-4o 624
```
`gpt-4o-mini` counts the image as many more tokens, but costs much less per token; the run cost about 1 cent. 53,469 divided by 8,855 is about 6 calls, so each product probably needed 2 attempts (my inference; attempts were not logged).
- **Baseline for comparison:** 20 listings and 15,105 tokens in Step 6 (0 of 20 descriptions at 150 to 200 words); 18 of 20 passing every check and 32,068 tokens in Challenge 4. The baseline used `gpt-4o`, so token totals are not directly comparable.

## 4b. Before vs after on the same 3 products
Notebook section 6 (comparison cell, offline) and section 7 (observations). The baseline result files are copied next to this file: [baseline_listings.json](baseline_listings.json) (Step 6, first attempt) and [baseline_listings_improved.json](baseline_listings_improved.json) (Challenge 4, with retry).

| ID | Baseline first attempt | Baseline with retry | Refactored run |
|---|---|---|---|
| 15970 | 111 words, fails | 166 words, passes | 160 words, passes |
| 39386 | 117 words, fails | 158 words, passes | 161 words, passes |
| 59263 | 126 words, fails | 165 words, passes | 155 words, passes |

Over all 20 baseline products, 0 pass the same checks on the first attempt and 18 pass with the retry. The refactored code was run on 3 products only.

This is not a fair test of the prompt: the baseline used `gpt-4o`, the refactored run used `gpt-4o-mini`, the prompt changed, and I did not log how many attempts each product needed. What is better is the code: failures carry product ID, function, line and traceback, a failed listing cannot look like a passed one, the limits are written once, and every function is testable without the API.

## 5. Error scenarios
| Scenario | Input | Result | Evidence |
|---|---|---|---|
| Invalid product | product with bad `id` and empty `name` | all invalid fields listed with value and source | section 3b |
| Missing image | product with a wrong `image_path` | recorded in failures with function and line; the batch continues; no API call is sent | section 3c, test `test_process_products_missing_image...` |
| API timeout | fake client raises `APITimeoutError` | recorded with a specific hint; the next product still runs | section 3c |
| Rules not met after retries | answers with 100-word descriptions | recorded as `ListingRulesNotMet`; last listing kept | section 3c |
| Bug in my own code | fake client raises `ValueError` | not caught; stops the run | test `test_process_products_does_not_hide_bugs` |
| Bad save path or value | no folder, or a set in the data | `OSError`/`TypeError` naming the function and path; nothing written for a bad value | test `test_save_results_...` |
| Missing input file | `missing.json` | `FileNotFoundError` with function, path and current folder | section 3d |
| Malformed JSON | `malformed.json` | `JSONDecodeError` with line 7, column 7 and the text of that line | section 3d |
| Model answer is not JSON | fake answer `not json` | retried; failure says `not valid JSON (line 1, column 1)` with the product ID; raw answer kept | section 3d |
| Model answer has the wrong structure | fake answer without `keywords` | failure names the missing field; raw answer kept | section 3d |

### Network error (no connection)
A client that always raises `APIConnectionError`, run through `OpenAIWrapper(max_retries=1)` and `process_products` (offline). The wrapper tries twice, then the failure record says:
```
ERROR in process_products(): ApiCallFailed
  Product ID: 3
  Location: product 3 (Product 3)
  Raised in: create_response(), line 594
  Message: APIConnectionError after 2 attempt(s): Connection error.
  Suggestion: Could not reach the API; check the internet connection and try again
```
The same case is checked in `test_process_products_records_an_exhausted_retry_with_the_original_hint` in [test_product_generator.py](test_product_generator.py).

## 6. Test result and scenario run
Screenshot of the scenario cell (notebook section 6; the output is scrollable, this view shows the first scenarios: invalid product, missing image, API timeout; the other three are listed in section 3d):

![Step 6 failure scenarios](proof_images/step6_scenarios.png)

All tests are in the notebook and print their `passed` lines (sections 3b and 3c). They need no API key and cost nothing. Run with Restart, then Run All.

Screenshots: Step 3 tests (section 3b), Step 4 `main` tests (section 3c) and the `main(limit=3)` run (section 4).

## 7. Final output
[listings_refactored.json](listings_refactored.json) holds 3 listings. All pass every rule:

| ID | Product | Title | Description | Features | Keywords |
|---|---|---|---|---|---|
| 15970 | Turtle Check Men Navy Blue Shirt | 32 chars | 160 words | 7 | 10 |
| 39386 | Peter England Men Party Blue Jeans | 34 chars | 161 words | 7 | 13 |
| 59263 | Titan Women Silver Watch | 47 chars | 155 words | 7 | 10 |

[failures_refactored.json](failures_refactored.json) is `[]`.

## 8. One failure, limitation, or open question
- **Limitation:** the first attempt probably still breaks the 150 to 200 word rule for every product, as in the baseline, so each product needs a retry and about twice the tokens. Asking for more words in the first prompt would save calls (open question: by how much).
- **Limitation:** the descriptions still contain claims that cannot be known from a 60 x 80 pixel image and the product data, such as "high-quality fabric" and "available in diverse sizes".
- **Limitation:** my `Product` model is made for the M1.05 data (integer `id`, `image_path`). The sample `products.json` from the instructions (ids like `"P001"`, no image, with `price` and `features`) is rejected: all 3 products are reported as invalid with the reasons, and none is sent to the API. Supporting it would need a text-only mode.
- **Known gap:** `load_json_file` has no custom message for `PermissionError` or a file that is not UTF-8; Python's own error is raised.
- **Known gap:** if the second attempt for a product raises an API error, the tokens of the first attempt are not counted.
- **Failure I hit:** my tests first failed with `NameError` because I ran cells out of order, and the API error test could not use `httpx` because my `openai` version uses `httpx2`.

## 9. One reusable rule for the next lab
Pass the API client into the function instead of creating it inside, so the tests can use a fake client and run for free.

Evidence: 57 tests run in about 2 seconds and cost nothing. The one real run (3 products) cost about 1 cent. The wrapper in step 7 also needed no change to the API call in `generate_listing` or to any existing test, because it has the same `responses.create` call. (`process_products`, `suggest_fix` and `main` did change a little, to handle `ApiCallFailed` and to use the wrapper by default.)

## 10. Optional extras (steps 7 and 8)

**Step 7, `OpenAIWrapper`** (in the notebook before `main()`, and in the module):
- It has the same `responses.create(...)` call as the OpenAI client, so `generate_listing` and the existing tests did not change. `main()` uses it by default.
- It retries only temporary errors (timeout, connection, rate limit, server error) and waits 1 s, 2 s, 4 s between tries. Other API errors (wrong model, bad request) are not retried.
- Both outcomes end in one error type, `ApiCallFailed`, with the number of tries and the original error. `process_products` records it in `failures_refactored.json` with the hint of the original error.
- There is no `api_key` parameter: the key is read from the environment, as in my other code. The library's own retries are switched off (`max_retries=0`) so only the wrapper retries.
- Evidence: the demo in notebook section 7 (waits `[1.0, 2.0]`, then "gave up after 3 attempt(s)") and 6 offline tests.

**Step 8, logging** (`setup_logging()` in the notebook section 8 and the module):
- The file `product_generator.log` gets everything (debug and up), the console only warnings and errors. `*.log` is in `.gitignore`.
- It logs file loading, validation counts, each API call and reply (product ID, model, tokens), retries, progress "product 2 of 20" and failures. It never logs the key, the prompt or the image data (tests check this, also for file paths: they show `~` instead of the home folder).
- `setup_logging()` runs only in the script and in the notebook demo, so the tests do not create log files.
- Evidence: the log lines printed by the demo cell in notebook section 8 and 5 offline tests.

**Not done:** refactor of another earlier lab (M1.06).

## 11. Rubric self-check (Path 1)
Rows 1 to 21 of [rubric.md](rubric.md) apply to Path 1. Rows 22 to 29 are the Path 2 steps; I did not take Path 2.

| Rubric rows | Criterion | Evidence | Status |
|---|---|---|---|
| 1, 8, 16 | Helper functions | Section 3b: 7 helpers, each tested alone | Done |
| 2, 9, 17 | Modular, separate concerns | Section 3c: load, generate (the only API call), check, retry, process, save, main | Done |
| 3, 10, 18 | Errors show WHERE | Sections 3d and 5: product ID, function, line, message, suggestion | Done |
| 4 | Principles of the lesson | "Extract one behavior" and "keep external calls at the edge" (instructions, tips 1 and 2): `format_error`, `generate_listing` with an injected client | Done |
| 11 | All error types handled | FileNotFoundError, JSONDecodeError, ValidationError, APIError and timeout: section 5. Network error: output shown under section 5 and tested | Done |
| 12 | Works with the provided JSON data | Works with my M1.05 data (20 validated, 3 run end to end). The sample `products.json` is rejected (section 8) | Partly |
| 14, 15 | Steps 1 and 2 | Sections 1 to 3: baseline kept, 9 issues, 4 priorities | Done |
| 19 | Step 6: test | [test_product_generator.py](test_product_generator.py): 57 passed ([screenshot](proof_images/step6_pytest.png)), scenario table, before/after | Done |
| 5, 13, 20 | Optional: API wrapper | Section 10, step 7 | Done |
| 6, 13, 21 | Optional: logging | Section 10, step 8 | Done |
| 7 | Optional: refactor a previous lab | Not done | Not done |

## 12. Learning reflection
1. **Refactoring:** Code is easier to maintain when a change happens in one place. The limits (60 characters, 150 to 200 words, 5 to 7 features) are constants used by both the prompt and `check_listing`, so they cannot drift apart.
2. **Helper functions:** `format_error` is used by every error in the code, so every message has the same shape. Each helper has its own test, so I know which one broke.
3. **Error handling:** In a batch of 20 products, "file not found" is not enough. The message names the product (`Product ID: 2`), the function and line (`encode_image_to_base64(), line 11`) and a next step. I skip the library's own frames, so the line points to my code.
4. **Modularity:** Only `generate_listing` calls the API. One failing product no longer stops the others. In step 7, the retry wrapper fitted in without changing the API call in `generate_listing` or any existing test, because the wrapper has the same `responses.create` call.
5. **Testing:** With a fake client, 57 tests run in about 2 seconds and cost nothing. The real run cost about 1 cent for 3 products, so I could not afford to test every case that way.

## Checklist before PR
- [x] Export the code to `product_generator_refactored.py` and add pytest tests (step 6)
- [x] No API keys or secrets in any file or output (searched all files for key patterns, none found)
- [x] Notebook saved with outputs; all links above work (21 links checked, none missing)
