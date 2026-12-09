# Refactoring Checklist – product_generator.py (from Lab M1.05)

## Baseline (Step 1)
- Command: `python product_generator.py`
- Result: it worked. All 20 products got a listing in 122 seconds, and the run used 67,761 tokens.
  I got `generated_listings.json` and `generated_listings.csv` with 20 rows each.
  My test with a missing image gave an error message instead of a crash.
- Full output: [`baseline_run.log`](baseline_run.log)

So my code works when everything goes well. The problems I found are about what happens when
something goes wrong, and about how hard my code is to change and test.

## Issues Found

### Monolithic functions
- [x] My `generate_product_listing()` (lines 231–288) does 6 jobs at once: it builds the prompt, encodes
      the image, builds the messages, calls the API with retries, parses the JSON and builds the result.
- [x] My file is one long script with no `main()`. If I import it, it downloads the dataset and makes
      21 API calls. So I can't test one function on its own.

### Repeated code
- [x] I copy-pasted the `sample = products[N]` + `print` + `display` lines 4 times (lines 69–83).
- [x] I wrote the "does the prompt have everything" check twice, in cells 10 and 11 (lines 169–206).
- [x] I build the result dict in 5 places in `generate_product_listing()`
      (`{**result, "status": "error", ...}` on lines 250, 273, 283, 288, and the success dict on line 274).
- [x] I unpack the product field by field into `create_product_listing_prompt()` (lines 240–247)
      instead of just passing the product.

### Silent failures / weak error messages
- [x] **A crash that loses all my results:** if the model sends back a JSON list or an empty message,
      `parse_listing_json()` raises an `AttributeError`. I tested it and got
      `'list' object has no attribute 'keys'` and `'NoneType' object has no attribute 'strip'`.
      Line 272 only catches `JSONDecodeError` and `ValueError`, and the outer `try` only catches OpenAI
      errors. So the whole batch stops and nothing gets saved.
- [x] **A crash on bad product data:** line 238 reads `product["id"]` and `product["name"]` outside any `try`.
      I tested a product without a name: it raises `KeyError: 'name'` and stops the batch.
- [x] My `except Exception` on line 249 hides the real problem. A bug in my code and a missing file
      both just show up as "Input error".
- [x] Line 283 throws away the real error message. It only says `APIConnectionError after 3 attempts`.
- [x] None of my error messages say which function failed, where (file, line, product) or what to do.
- [x] If my API key is wrong (`AuthenticationError`), the run doesn't stop. All 20 products fail one by one.
- [x] `parse_listing_json()` only checks that the keys are there, not what type they are. I tested it:
      if `features` comes back as the text `"abc"`, my CSV gets `a | b | c` and nothing warns me.
- [x] `save_results()` (lines 328–342) has no error handling. If my CSV is open in Excel, the run
      crashes after I already paid for all the API calls.
- [x] The dataset download (line 37) and the image saving (line 49) have no error handling.

### Mixed concerns
- [x] I create `client` as a global on line 22 and use it inside `generate_product_listing()`.
      So the function only runs with a real API key, and I can't test it offline.
- [x] Downloading the data (Hugging Face + saving images) is in the same script as generating the listings.
      Every run downloads the dataset again before it can generate anything.
- [x] I never validate the product data (no Pydantic). Bad data only shows up deep inside the API function.
- [x] My demo and check code (cells 6, 8, 10, 11, 13, 15) runs together with the real batch.

### Hardcoded values
- [x] `N_PRODUCTS = 20` (line 34), the dataset name (line 37) and the `product_images` folder (line 43).
- [x] `MODEL = "gpt-4o-mini"` (line 213), `max_tokens=800` (line 267), `temperature=0.7` and
      `max_retries=3` (line 231), and `delay=0.5` (line 315).
- [x] The output file names `generated_listings.json` and `.csv` (line 328).

## My answers to the Step 2 questions
- **Where does my code fail silently?** A wrong `features` type goes into my CSV broken, with no warning.
  After 3 retries the real error message is lost. `except Exception` hides the real error type.
- **What logic is repeated?** Building the result dict, printing the samples, checking the prompt and
  unpacking the product fields.
- **What functions do multiple things?** `generate_product_listing()` (6 jobs) and `save_results()`
  (writes JSON and CSV).
- **Where is error handling missing?** When the reply has the wrong shape, when product data is bad,
  when saving files and when downloading the dataset.
- **What would break if I changed one part?** If I change the prompt or the parser, I have to touch the big
  API function. And I can only check it with real (paid) API calls, because of the global `client`.

## What I Learn
1. **Stop the crashes that lose all my results:** catch the parse `AttributeError` and the `KeyError` on
   line 238, and check the products with Pydantic before I call the API.
2. **Make my error messages show WHERE:** the function name, product id, file and line, the real error
   message and a tip for every error. Stop the batch when the API key is wrong.
3. **Split `generate_product_listing()`** into small helpers (prompt, image, messages, API call, parse,
   format) and pass `client` in as a parameter, so I can test them without the API.
4. Add error handling to `save_results()` and move my hardcoded values into constants at the top.
5. Separate loading the data from generating the listings, and remove the copy-pasted demo code.
