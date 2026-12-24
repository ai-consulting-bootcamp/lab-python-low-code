# Lab Proof — Python Refactoring Lab

## Goal and artifact

This lab refactors a product-description generator into focused, testable
functions with explicit error handling. The main artifact is
[`product_generator_refactored.py`](./product_generator_refactored.py).

## Input and command

The input is [`products.json`](./products.json). Run the workflow with:

```bash
source "/Users/skanthaliya/Desktop/Development Area/Ironhack/lab-api-calling-chatgpt/.venv/bin/activate"
python product_generator_refactored.py
```

The local `.env` file is loaded automatically and is Git-ignored.

## Evidence

The script prints `Step 1 complete` through `Step 8 complete`.

It also tests a missing file, malformed JSON, and invalid Pydantic data. Each
failure reports the function name, error type, location, context, and a fix
suggestion.

## Final output

- [`product_descriptions_output.json`](./product_descriptions_output.json)
- [`product_generator.log`](./product_generator.log)

## Limitation

The retry wrapper can retry transient API failures, but it cannot repair an
invalid API key, unavailable network, or unsupported model. These failures are
reported with the attempt number, status, message, and suggestion.

## Reusable rule

Keep external calls at the edge of the program. Keep loading, validation,
prompt creation, parsing, and formatting in small functions that can be tested
without an API request.
