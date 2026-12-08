
# Refactoring Checklist

**Author:** Ha Son Phuong
**Date:** December 8, 2026
**Lab:** From Hacky Script to "We Could Ship This"
**Selected path:** Path 1 — Refactor Your Own Code

## Step 1: Original Implementation

I selected my Day 4 API Calling ChatGPT lab, which
generates e-commerce product listings using product
images and the OpenAI API.

I preserved the original notebook, product images
and generated results.

I adapted the original generation functions into a
standalone Python script and successfully generated
a product listing using the original first product.

### Baseline Evidence

- Original notebook: product_generator_original.ipynb
- Original script: product_generator_original.py
- Working copy: product_generator_refactored.py
- Previous results: baseline/generated_listings.json
- New baseline: baseline/day7_sample_listing.json

## Step 2: Analyze Your Code

### Existing Strengths

- The image encoding logic is already a reusable function.
- Prompt creation is separated from the generation function.
- The API key is loaded through environment variables.
- The API is instructed to return JSON.
- The original notebook records failed products.
- The standalone baseline script works successfully.


### Issues Found

- [x] The generate_product_listing() function combines
  image encoding, prompt creation, API communication
  and response parsing.

- [x] Product input data is not explicitly validated
  before making an API request.

- [x] Generated JSON is parsed but not validated against
  the required product listing schema.

- [x] Business requirements such as description length,
  title length and number of features are not enforced.

- [x] File operations lack contextual error messages
  and helpful suggestions.

- [x] API errors are not handled explicitly.

- [ ] The original batch-processing error handler
  records the exception type but not its detailed
  message or operation context.
  (Batch processing is outside the current refactoring scope.)

- [x] The OpenAI client is initialized globally,
  making independent testing more difficult.

- [x] Model settings, product information and output
  paths contain hardcoded values.
  (Centralized constants and external product data;
  some configuration defaults remain.)

- [x] JSON-saving operations are repeated in the
  original notebook.

- [x] The prompt function documentation references
  a price parameter that no longer exists.

- [x] Automated unit tests are missing.


### Evidence of a Business-Level Failure

The original sample_listing.json contains a description
of 103 words, although the prompt requires 150–200 words.

The application accepted this result because it was
valid JSON.

This demonstrates that successful API communication
and valid JSON syntax do not guarantee compliance
with business requirements.

### Priority

#### P1 — Reliability and Data Quality

1. Validate product input data before API requests.
2. Validate generated product listing data.
3. Add explicit and contextual error handling.

#### P2 — Modularity and Maintainability

4. Separate API communication from business logic.
5. Extract response parsing into a reusable function.
6. Make helper functions independently testable.
7. Replace hardcoded product information with inputs.
8. Centralize configuration values.

#### P3 — Code Quality

9. Create reusable JSON file operations.
10. Improve comments and function documentation.
11. Implement automated tests to verify the changes.

### Refactoring Strategy

I will preserve the original implementation and
introduce improvements incrementally.

After each major change, I will test the affected
function before continuing.

The original product-generation functionality should
remain available, while validation, error handling
and maintainability should improve.

I will distinguish structural refactoring from
intentional changes to application behavior.

## Personal Observation

My original code already works, and some functions
are already modular. Therefore, I do not need to
rebuild the entire application.

The main weakness is that successful execution does
not necessarily mean that the generated content
meets the business requirements.

I want to improve the reliability of the application
before considering additional features.

## Implementation Summary

### Step 3 — Create Helper Functions

- [x] Created reusable JSON loading and saving functions.
- [x] Created a reusable API response parsing function.
- [x] Implemented product input validation using Pydantic.
- [x] Implemented generated product listing validation.
- [x] Centralized business requirements into reusable constants.
- [x] Added automated tests for helper functions.

### Step 4 — Modularize Functions

- [x] Separated API client initialization from the generation workflow.
- [x] Separated API communication from business logic.
- [x] Created a dedicated product generation orchestration function.
- [x] Integrated input and output validation.
- [x] Moved product information into an external JSON file.
- [x] Synchronized prompt requirements with validation constants.
- [x] Introduced dependency injection to support independent testing.
- [x] Removed outdated parameter documentation.
- [x] Added integration tests using mocked API responses.

### Step 5 — Add Error Handling

- [x] Missing and malformed JSON files.
- [x] JSON serialization and file-writing errors.
- [x] Missing, inaccessible and empty image files.
- [x] Invalid product input.
- [x] Invalid generated product listings.
- [x] Empty and malformed API responses.
- [x] API authentication, rate limit and connection-related errors.
- [x] Missing API credentials.
- [x] Empty or invalid product collections.
- [x] Centralized application error handling and exit codes.
- [x] Contextual error messages with helpful suggestions.

### Step 6 — Test Refactored Code

- [x] Executed automated unit and integration tests.
- [x] Tested valid and invalid product data.
- [x] Tested missing files and malformed JSON.
- [x] Simulated API failures without consuming API credits.
- [x] Executed live API experiments.
- [x] Improved the product generation prompt.
- [x] Implemented validation-based automatic correction.
- [x] Limited automatic correction to one additional attempt.
- [x] Tested successful correction and unsuccessful retries.
- [x] Successfully generated and saved a validated product listing.
- [x] Compared the original and refactored results.
- [x] Saved measurable comparison results.

## Before-and-After Comparison

| Metric | Original | Refactored | Requirement |
|---|---:|---:|---|
| Title characters | 41 | 41 | Maximum 60 |
| Description words | 103 | 156 | 150–200 |
| Product features | 6 | 7 | 5–7 |
| SEO keywords | 10 | 15 | 10–15 |
| Validation passed | No | Yes | Yes |
| Automated tests passed | Not implemented | 21/21 | — |

## Experiment Results

| Experiment | Description Words | Outcome |
|---|---:|---|
| Original Day 4 listing | 103 | Accepted without business validation |
| Refactored application — first experiment | 103 | Rejected |
| Improved prompt — second experiment | 133 | Rejected |
| Automatic correction — first attempt | 121 | Rejected |
| Automatic correction — second attempt | 156 | Accepted and saved |

## Personal Reflection

One of my main findings from this exercise is that successfully communicating with an AI model and receiving valid JSON does not necessarily mean that the application has fulfilled its business requirements.

The original product generator accepted a description containing only 103 words, even though the prompt explicitly required between 150 and 200 words. After introducing Pydantic validation, the application was able to identify and reject this type of failure.

I initially tried to solve the problem by improving the prompt. Although the next response was longer, it still did not meet the required word count. This reminded me of the consistency problems I observed during the previous prompt engineering lab.

I therefore introduced an automatic correction mechanism that provides the AI with feedback based on the actual validation error. During the final live experiment, the application rejected a description containing 121 words and successfully requested a corrected description containing 156 words.

From an e-commerce perspective, I see the value of this approach because it reduces manual intervention while maintaining defined quality standards. Instead of assuming that AI-generated content is correct, the application independently checks whether the output meets measurable business requirements.

The refactoring also made the code easier to understand, maintain and test. The individual functions now have clearer responsibilities, and external API communication can be simulated during automated testing.

## Remaining Limitations

- Structural validation does not guarantee factual accuracy or editorial quality.
- The model may still generate unsupported claims about product materials, fit or quality.
- Automatic correction currently handles description-length errors only.
- An unsuccessful correction still requires manual investigation.
- Additional generation attempts increase API costs and processing time.
- The refactored application currently processes a single product per execution, whereas the original notebook also supported batch processing.
- More experiments with different products would be necessary to evaluate reliability at scale.

The application is more controlled and reliable than the original implementation, but further improvements would be necessary before using it in a production e-commerce environment.