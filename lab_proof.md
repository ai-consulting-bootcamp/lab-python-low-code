# Lab Proof – Python for Low Code: Refactoring with AI

I chose **Path 2** and refactored the provided starter code (`starter_code.py`) of the product
description generator. My own code from lab M1.05 generated listings from images, so it did not fit
the JSON product setup of this lab.

Setup: Python 3.14 (conda env `ironhack`), openai 3.46.0, pydantic 2.14.3, python-dotenv,
model `gpt-4o-mini`. The API key is stored in `.env`, which is ignored by git.

## Code

- [`starter_code.py`](starter_code.py) – original code, unchanged (the "before" version)
- [`refactoring_checklist.md`](refactoring_checklist.md) – analysis of the starter code (Step 1)
- [`product_generator_refactored.py`](product_generator_refactored.py) – refactored program
- [`openai_wrapper.py`](openai_wrapper.py) – API wrapper with retry logic (optional Step 6)
- [`test_helpers.py`](test_helpers.py) and [`test_errors.py`](test_errors.py) – tests without real API calls
- [`data/`](data/) – test data: valid products, invalid products, malformed JSON

What I changed: The one big function was split into small helper functions (load JSON, validate one
product, build prompt, parse response, format output) and modular functions with one job each (load
and validate, generate one description, process all products, save results). `main()` now only calls
these steps in order. Hardcoded values (model, paths, prompt) are constants at the top of the file.

Every error is now shown with WHAT went wrong, WHERE (function, file, line or product ID) and a
suggestion what to do. This covers missing files, invalid JSON, Pydantic validation errors, OpenAI
API errors (401, 404, 429, 5xx) and network errors (connection, timeout). One failed product no
longer stops the whole run, and results are saved even if some products fail. As optional steps I
added an `OpenAIWrapper` class with retry and exponential backoff (only for temporary errors) and
logging with one log file per run.

## One run: input, evidence, output

**Command**

```
python product_generator_refactored.py data/invalid_products.json results_invalid.json
```

**Input:** [`data/invalid_products.json`](data/invalid_products.json) with 4 products. One is valid
(P101, desk lamp). The other three are broken on purpose: negative price (P102), missing name (P103)
and a price given as text (P104). The starter code would have dropped these three silently because
of its `except: pass`.

**Evidence:** The console shows one error message per broken product, for example:

```
ERROR in validate_product_data(): ValidationError
  Location: Product ID: P103
  Message: Invalid fields:
    - name: Field required
  Suggestion: Fix the invalid fields above in the input JSON. This product is skipped.
```

followed by `Validation: 1 valid, 3 skipped` and `Summary: 1 succeeded, 0 failed`. The log file of
this run ([`evidence/step7_example_run.log`](evidence/step7_example_run.log)) also contains the full
prompt, the word count of the result and the token usage (99 prompt / 92 completion tokens).
Full console output: [`evidence/step7_logging_output.txt`](evidence/step7_logging_output.txt).

**Final output:** [`evidence/step7_results_invalid.json`](evidence/step7_results_invalid.json)

```json
{
  "product_id": "P101",
  "name": "Valid Desk Lamp",
  "description": "Illuminate your space with the Valid Desk Lamp, a perfect addition to any home. Priced at just $29.99, this sleek LED lamp offers adjustable brightness with its dimmable feature, ..."
}
```

Further tests (missing file, malformed JSON, simulated API errors, a real 401 with a wrong key) are
in the [`evidence/`](evidence/) folder.

## Failure and limitation

**Failure:** With the original prompt from the starter code, the descriptions were very long
(223–314 words) and full of Markdown, and the model invented details that were not in the input
(e.g. "plush ear cushions and an adjustable headband" for the headphones). I added rules to the
prompt (60–90 words, plain text, use only the given information). After that all descriptions were
69–87 words without Markdown and without invented features. Comparison:
[`evidence/prompt_comparison.md`](evidence/prompt_comparison.md).

**Limitation:** The model still writes marketing claims that cannot be checked (e.g. "unparalleled
sound quality", or "energy-efficient" for a lamp where only "LED" was given), and it copies input
names without judgement (the test name "Valid Desk Lamp" appears in the text). The word limit is
only checked manually, not enforced in the code. So the output still needs a human review before it
goes into a real shop.
