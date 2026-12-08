# Lab Proof: Refactoring the Product Description Generator

## 1. Goal and artifact changed
My goal was to turn a messy script into clean code that tells me what went wrong, where, and what to try. I used the starter code from the lab (Path 2). The old code was one big function. It hid bad products with a silent `except: pass`, and it had the API key written in the code.

The artifact I changed is `product_generator_refactored.py`. I split it into small functions: loading, checking a product, building the prompt, calling the AI, reading the answer, formatting, and saving. One helper, `report_error`, prints every error in the same four lines: what, where, message, suggestion. I tested it in `refactor_lab.ipynb`. The API key now comes from my `.env` file.

## 2. One input or run and the evidence
Input: `invalid_products.json`. It has three products. P001 is good. P002 has a negative price. P003 has no name. The old code would have dropped both bad products without saying anything. The new code says why:

    ERROR in validate_product_data(): ValidationError
      Location: Product ID: P002
      Message: price: Input should be greater than 0
      Suggestion: Fix the invalid fields in the JSON file
    ERROR in validate_product_data(): ValidationError
      Location: Product ID: P003
      Message: name: Field required
      Suggestion: Fix the invalid fields in the JSON file
    Loaded 1 valid products, skipped 2 invalid ones

I also tested three other problems on purpose:
- A missing file gave `FileNotFoundError` with the file name and my current folder.
- `malformed.json` gave `JSONDecodeError` at line 4, column 5. That is the missing comma.
- A wrong API key gave `AuthenticationError`, status 401, with the product name. This test cost nothing.

## 3. Final output
I ran the main function on `products.json` with 3 products:

    Loaded 3 valid products, skipped 0 invalid ones
    Done: 3 descriptions, 0 failed
    Saved 3 results to results.json

`results.json` has one entry for each product, with its ID, name and description. One bad product no longer stops the run. It is reported and skipped, and the others continue.

## 4. Failure, limitation, or unanswered question
My `products.json` failed twice. First it was empty, because I had not saved it. The code said line 1, column 1. Then I pasted the content twice by mistake. The code said line 10, column 1. Both times the message gave me the file, the line and the column, so I fixed it in a few minutes. My `invalid_products.json` also held the wrong content at first. It gave the same JSON error as `malformed.json` instead of the validation errors.

A limit of my code: it does not try again when the AI call fails. A failed product is listed and skipped. The messages only go to the screen, not to a log file. I skipped the optional retry wrapper and the logging. I also saw that the descriptions are long and full of bold markdown, because my prompt has no length or format rule. I did not change that in this lab.

## 5. One reusable rule
Every error message should say what went wrong, where, and what to try. Then test with bad input on purpose, and check that your test files hold the right content before you blame the code.