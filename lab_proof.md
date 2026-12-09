# Lab Proof: Python for Low-Code Refactoring

## Goal and changed artifact

I refactored the product listing generator in
[product_generator_refactored.ipynb](./product_generator_refactored.ipynb). It
separates dataset loading, image encoding, prompt creation, API requests,
response validation, batch processing, persistence, and display into focused
helpers. The notebook is the implementation and includes its recorded run
output.

## Run input and evidence

I ran the notebook with the `ashraq/fashion-product-images-small` dataset,
`DATASET_LIMIT = 100`, `BATCH_SIZE = 3`, and model `gpt-4o`. The notebook output
records 100 prepared products, an encoded image of 2,388 Base64 characters,
and three successful HTTP responses. The batch report records zero successful
listings and three rejected responses: 100, 93, and 91 description words.

The notebook's recorded errors say descriptions must have 150–200 words, but
its current source sets `MIN_DESCRIPTION_WORDS = 50`. The saved execution
output is therefore from a different validation setting and does not verify
the current source configuration.

I also captured focused negative checks in
[test_evidence.txt](./test_evidence.txt). The checks cover malformed model
JSON, invalid listing fields, a remote schema mismatch, a missing fallback
image, malformed saved JSON, and the empty-batch persistence guard. The test
script is [test_product_generator.py](./test_product_generator.py); run it from
this folder with:

```bash
python3 test_product_generator.py
```

## Final output

The recorded batch produced no listings. Its empty-batch guard left
[product_listings.json](./product_listings.json) unchanged. That file currently
contains three listings from an earlier run; they are not the output of the
recorded failed batch.

## Failure or limitation

Although all three API requests returned HTTP 200, the captured run rejected
every response because the descriptions were shorter than the recorded
150-word minimum. The notebook source now has a 50-word minimum, so a fresh
execution is needed to establish the result with the current code. The dataset
was fetched without a Hugging Face token, but the recorded run still prepared
100 rows.

## Reusable rule

Keep prompt requirements, validators, tests, and saved execution evidence in
sync. Rerun the workflow after changing validation rules, and preserve prior
results when a batch has no valid output.
