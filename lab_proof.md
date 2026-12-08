
# LAB | From Hacky Script to "We Could Ship This"

**Author:** Ha Son Phuong
**Date:** December 8, 2026
**Path:** Path 1 — Refactor Your Own Code

## 1. Lab Goal

The goal of this lab was to refactor my original
AI-powered product description generator from Day 4
into a more modular, maintainable and reliable
Python application.

I focused on reusable helper functions, separation
of concerns, Pydantic validation, contextual error
handling and automated testing.

## 2. Code and Supporting Files

- [Original notebook](product_generator_original.ipynb)
- [Original Python script](product_generator_original.py)
- [Refactored Python script](product_generator_refactored.py)
- [Reusable helper functions](product_helpers.py)
- [Refactoring checklist and reflection](refactoring_checklist.md)
- [Helper function tests](test_product_helpers.py)
- [Application tests](test_product_generator.py)
- [Comparison script](compare_results.py)
- [Python dependencies](requirements.txt)

## 3. Input and Execution

I reused the original product from my Day 4 lab:

- Product: Turtle Check Men Navy Blue Shirt
- Category: Apparel
- Additional information: Navy Blue, Casual, Men

Input files:

- [Product data](products.json)
- [Product image](product_images/15970.jpg)
- [Original generated listing](sample_listing.json)

To install the required dependencies:

    python -m pip install -r requirements.txt

The application requires a valid OPENAI_API_KEY
environment variable or a local .env file.

To execute the application:

    python product_generator_refactored.py

To run the automated tests:

    python -m pytest -v

To compare the original and refactored results:

    python compare_results.py

## 4. Execution Evidence

All 21 automated tests passed in 0.61 seconds.

The tests cover:

- JSON loading, saving and parsing
- Product input validation
- Generated listing validation
- Application integration
- Simulated API failures
- Central application error handling
- Validation-based automatic correction

During the final live experiment, the first API
response contained only 121 description words.

The application detected the validation error and
automatically requested one correction. The second
response contained 156 words and passed all
implemented validation requirements.

The application successfully saved the listing
and returned exit code 0.

## 5. Final Output

- [Validated product listing](output/refactored_listing.json)
- [Before-and-after comparison](output/before_after_comparison.json)

| Metric | Original | Refactored |
|---|---:|---:|
| Title characters | 41 | 41 |
| Description words | 103 | 156 |
| Product features | 6 | 7 |
| SEO keywords | 10 | 15 |
| Validation passed | No | Yes |

The refactored application preserves the core
single-product generation workflow while enforcing
the defined business requirements.

## 6. Failure and Limitations

The original product generator accepted a description
of 103 words, despite requiring 150-200 words.

Improving the prompt alone did not reliably resolve
this problem. The next live response contained
133 words.

I therefore introduced an automatic correction
mechanism with a maximum of one additional
generation attempt.

Although the final experiment succeeded, structural
validation does not guarantee factual accuracy or
editorial quality. The application also currently
processes one product per execution.

## 7. Learning Reflection and Reusable Rule

From an e-commerce perspective, this exercise
showed me that receiving a successful API response
does not necessarily mean that the business
requirements have been fulfilled. AI-generated
content still needs independent validation.

My reusable rule for future AI projects is to
separate generation from validation, test each
component independently and ensure that failures
clearly explain what went wrong and where.

## Completion Status

All mandatory steps of Path 1 have been completed.
The optional advanced exercises were not included.
