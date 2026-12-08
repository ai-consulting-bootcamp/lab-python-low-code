# Lab Proof: From hacky script to "we could ship this"

## 1. Goal and artifact

**Goal:** Refactor my product listing generator (`product_listing_generator.ipynb` from the ChatGPT vision lab) from one notebook flow into small, testable functions. The new version shows clear errors that say what failed, where, and why, and it does not stop the whole run because of one bad image.

**Artifact:**
- `product_generator_refactored.py`: the refactored script
- `test_product_generator.py`: 16 tests
- `error_demo.py` and `error_demo_output.txt`: a demo of 6 error cases
- `refactoring_checklist.md`: the issues I found in the original
- `listings_original.json`: output of the original notebook (the "before")
- `listings.json` and `failures.json`: output of the refactored script (the "after")

**What changed:** The script is split into functions that each do one job: `find_images`, `encode_image`, `call_vision_api`, `parse_listing_json`, `validate_listing`, `save_json`. The OpenAI call is in one function only (`call_vision_api`), so everything else can be tested without the API. Each error uses one format: function name, error type, location, where it was raised, message, suggestion. Listing data is checked with a Pydantic `Listing` model.

## 2. One input, one run, and evidence

**Input:** The `product_images/` folder (10 product images) and the command:

```
python product_generator_refactored.py --limit 3
python product_generator_refactored.py
```

**Evidence (terminal output):**

```
Processing product_1.jpg ...
Processing product_10.jpg ...
Processing product_2.jpg ...

Done: 3 succeeded, 0 failed. Files: listings.json, failures.json
```

Then the full run:

```
Done: 10 succeeded, 0 failed. Files: listings.json, failures.json
```

**Tests:** `python -m pytest -q` gave `16 passed in 0.34s`. None of the tests calls the real API. They use fake clients to check retry, backoff, auth errors, and one bad image not stopping the run.

**Error demo (`error_demo_output.txt`):** All 6 cases show the standard format:

| Case | Error | Shown by |
|---|---|---|
| 1. Missing image file | FileNotFoundError | `encode_image()` |
| 2. Missing image folder | FileNotFoundError | `find_images()` |
| 3. Invalid JSON from the model | JSONDecodeError (line 1, column 49) | `parse_listing_json()` |
| 4. Invalid listing data | ValidationError (3 invalid fields named) | `validate_listing()` |
| 5. Wrong API key | AuthenticationError (HTTP status 401) | `call_vision_api()` |
| 6. No network | APIConnectionError, retried once with backoff | `call_vision_api()` |

Example from case 4:

```
ERROR in validate_listing(): ValidationError
  Location: item 'demo.jpg'
  Invalid fields:
    - product_name: String should have at least 1 character
    - description: String should have at least 10 characters
    - keywords: List should have at least 1 item after validation, not 0
```

## 3. Final output

The refactored script processed all 10 images with 0 failures and wrote `listings.json` (the listings) and `failures.json` (an empty list, since nothing failed). The original notebook's output is saved in `listings_original.json`, so I can compare before and after. The wording differs between runs because the model is random, but the same images succeed with the same fields.

I also checked with `git check-ignore -v .env` that `.env` is ignored, so my API key is not committed.

## 4. One failure, limitation, or unanswered question

**Failure I hit:** Setup problems. `python -m pytest` first failed with `No module named pytest`, then with `ModuleNotFoundError: No module named 'httpx'` when the tests were collected. I fixed both with `pip install pytest` and `pip install httpx` in my `Day1` environment. I also ran `--limit` without a number once and got an argparse error, which taught me that the flag needs a value (`--limit 3`).

**Limitation:** In error demo case 2 (missing folder) there is no `Raised at:` line. That error is reported before it is raised, so it has no traceback yet. The message still names the function and the folder, but the line number is missing.

**Unanswered question:** The tests prove that the retry and error code behave correctly with fake errors. I have not proven how it behaves under a real rate limit (HTTP 429) from OpenAI, because I could not trigger one safely.

## 5. One reusable rule

**Keep the API call at the edge, in one function, and never fail silently.** Isolating the external call lets every other function be tested without it, and every error handler must print what, where, and why before re-raising. Retry only temporary problems (rate limit, network, 5xx) and never wrong-key or bad-request errors.