# Lab Proof: M2.02 - Python for Low Code: Refactoring with AI

I chose **Path 1: refactor my own code**. I used my product listing generator from Lab M1.05.

## 1. What I did

My M1.05 code worked, but it was one long notebook. When something went wrong, it either crashed or failed
without telling me. In this lab I cleaned it up: I split it into small functions that each do one thing,
and I made every error tell me what went wrong, where it happened and what to do about it.

My files:
- [`product_generator.py`](product_generator.py): my **original** M1.05 code, exported from the notebook. I didn't change it, so I can compare.
- [`product_generator_refactored.py`](product_generator_refactored.py): the **refactored** version. I marked every change with `# Step 3:`, `# Step 4:` or `# Step 5:`.
- [`refactoring_checklist.md`](refactoring_checklist.md): the problems I found in my code (Step 2). I ticked each one when I fixed it.
- [`test_helpers.py`](test_helpers.py): 15 tests that run for free. They use a fake OpenAI client, so no API key and no API calls.
- [`test_data/`](test_data/): files with mistakes in them on purpose, for testing (Step 6).
- The outputs of my runs: [`baseline_run.log`](baseline_run.log) (before), [`step5_run.log`](step5_run.log) (after) and [`step6_run.log`](step6_run.log) (tests).

What I did in each step:

| Step | What I did |
|---|---|
| 1. Select my code | I exported my notebook to `product_generator.py` and ran it first, so I knew what "working" looks like: 20 of 20 listings and 67,761 tokens. |
| 2. Analyze | I went through my code and found 22 problems. I tested the worst ones myself. If the model replied with a JSON list or an empty message, the whole batch crashed and I lost all my results. |
| 3. Helper functions | I put all the hardcoded values (model name, file names and so on) at the top as constants. I added Pydantic checks for the products and the replies, and small helpers for code I had copy-pasted (once 4 times, once 5 times). |
| 4. Modularize | `generate_product_listing()` did 6 different jobs, so I split it up. The API call is now its own function, and I pass the client in instead of using a global. Loading, saving and the demo prints are separate functions too. `main()` just calls everything in order. |
| 5. Error handling | I wrote one function, `report_error()`, that prints every error the same way. I replaced my `except Exception` with one `except` for each kind of error. If one product has a problem, it gets skipped and the rest keep going. If something breaks everything, like a wrong API key or a broken file, the run stops. |
| 6. Test | I tested 7 situations with the real program (section 4), and I ran my 15 free tests. |

I did not do the optional steps (the API wrapper class and logging).

## 2. One run: input and evidence

**Input:** the first 20 products of the Hugging Face dataset
[`ashraq/fashion-product-images-small`](https://huggingface.co/datasets/ashraq/fashion-product-images-small),
with their images in [`product_images/`](product_images/). The first run saves them to
[`products.json`](products.json), so the next runs don't have to download them again.

**Command:** `python product_generator_refactored.py`

This is what it printed (full output in [`step5_run.log`](step5_run.log)):
```
✅ OpenAI client initialized
✅ Key works. Vision-capable model available: True
✓ Loaded 20 products
✓ 20 of 20 products are valid
✓ Saved 20 products to 'products.json' (the next run will use this file)
[ 1/20] ✓ Turtle Check Men Navy Blue Shirt
...
[20/20] ✓ Baggit Women Brown Handbag

Processed 20 products in 113s: 20 succeeded, 0 failed
Total tokens: 67642
EXIT CODE: 0
```

I got the same result as with my original code, so the refactoring didn't break anything:

| | Original | Refactored |
|---|---|---|
| Listings | 20 of 20 | 20 of 20 |
| Tokens | 67,761 | 67,642 |
| Tests without the API | not possible | 15 of 15 pass |

## 3. Final output

All 20 listings are saved in [`generated_listings.json`](generated_listings.json) and
[`generated_listings.csv`](generated_listings.csv). This is the one for the shirt:

> **TITLE:** Stylish Turtle Check Navy Blue Shirt for Men
>
> **DESCRIPTION:** Elevate your casual wardrobe with our Turtle Check Men Navy Blue Shirt, perfect for the fall season. This stylish shirt features a classic checkered pattern that seamlessly blends sophistication with comfort, making it ideal for any casual outing. ...
>
> **FEATURES:** Classic checkered pattern for a stylish look · Breathable fabric for all-day comfort · Elegant navy blue color suitable for various occasions · Short sleeves for a relaxed, casual fit · ...
>
> **KEYWORDS:** navy blue shirt, men's casual shirt, checkered shirt, fall apparel, short sleeve shirt, ...

## 4. Testing my errors (Step 6)

Now every error looks the same. This is what I get when a JSON file has a missing comma:
```
ERROR in load_json_file(): JSONDecodeError
  Location: File 'test_data/malformed.json', line 6, column 7
  Code: product_generator_refactored.py, line 142
  Message: Expecting ',' delimiter: line 6 column 7 (char 98)
  Suggestion: Check the JSON syntax at line 6 (missing comma, quote or bracket?)

Run stopped because of JSONDecodeError - see the ERROR block above for where and why.
```
The comma is missing at the end of line 5, but Python only notices at line 6, so the message points there.

I ran each test file with `python product_generator_refactored.py test_data/<file>`
(full output in [`step6_run.log`](step6_run.log)):

| # | What I tested | What happened | Exit code |
|---|---|---|---|
| 1 | The normal run (20 products) | 20 of 20 worked | 0 |
| 2 | [`valid_products.json`](test_data/valid_products.json): 3 good products | 3 of 3 worked | 0 |
| 3 | `missing.json`: a file that doesn't exist | It told me the file wasn't found, showed the path, and stopped | 1 |
| 4 | [`malformed.json`](test_data/malformed.json): a missing comma | It showed me line 6, column 7, and stopped | 1 |
| 5 | [`invalid_products.json`](test_data/invalid_products.json): 1 good and 3 bad products | It named each bad field (no `name`, empty `category`, `colour` was a number, and one item wasn't a product at all), skipped them, and the good one still worked | 0 |
| 6 | [`missing_image.json`](test_data/missing_image.json): one image doesn't exist | The shirt worked, the tote bag failed with a clear error, and the run kept going | 2 |
| 7 | A wrong API key | It stopped at the key check, before trying any product | 1 |

My free tests in [`test_helpers.py`](test_helpers.py) cover the errors that are hard to cause for real:
no internet, a wrong key in the middle of a batch, broken or empty replies from the model, a missing API key,
and a CSV that can't be saved.

### My code before and after

| What goes wrong | Before | After |
|---|---|---|
| The model replies with a JSON list or nothing | **Crash**, and I lose all my results | That product fails, the rest keep going |
| A product has no name | **Crash** with `KeyError: 'name'` | It says which field is missing and skips the product |
| The model sends `features` as text | **No error at all**: my CSV gets `a \| b \| c` | It says `features: Input should be a valid list` |
| An image is missing | `Input error: FileNotFoundError: ...` | It shows the function, the product, the line of code and a tip |
| No internet after 3 tries | `APIConnectionError after 3 attempts`, without the real message | The real message and a tip |
| My API key is wrong | All 20 products fail one by one | It stops at the key check, before any product |
| My CSV is open in Excel | Crash, after I already paid for all the calls | A clear error, and my results are already safe in the JSON |
| Testing a function | Only with real, paid API calls | For free, with a fake client |

## 5. Problems and limitations

- **The API key is checked before the file is loaded.** So if my products file is missing or broken
  (tests 3 and 4), I only see the error after one API call. That call is free, but it would make more sense
  to load the file first.
- **Every run overwrites my results.** The output file names are always `generated_listings.json` and
  `.csv`, so a test run replaces my real results. In Step 6 I had to back them up and put them back.
- **`generate_product_listing()` is still long (66 lines).** It doesn't do the work itself anymore, it only
  calls the helpers. But every kind of error now has its own `except` with its own message, and that takes space.
- **Saving my file at the wrong moment cost me work.** I had the file open in two places and saved an older
  version over my newer one. I had to redo Step 4. Now I keep only one tab of a file open.

## 6. What I'll do next time

**Catch each error in the place that knows the most about it, and say what went wrong, where, and what to do.**
Then decide: skip just this one item, or stop everything. Don't use `except Exception` to hide errors.
And pass things like the API client in as a parameter, so I can test my code for free with a fake one.
