## Refactoring Checklist

### Issues Found:
- [ ] `make_listing()` in Cell 9 does too much (image encoding, prompt building, API call, JSON parsing)
- [ ] `listing_schema` and metadata/prompt creation are duplicated across Cell 8 and Cell 9
- [ ] `encode_image_to_base64()` (Cell 6) and `create_product_listing_prompt()` (Cell 7) are separate/unused relative to Cell 9
- [ ] Broad `except Exception` in Cell 9 only prints `str(error)` without function name, error type, or actionable suggestions
- [ ] Missing explicit error handling for file operations, JSON parsing, Pydantic validation, API errors, and network errors
- [ ] Hardcoded settings (`MAX_PRODUCTS = 5`, `"gpt-4o"`, output filename) mixed into script execution

### Priority:
1. Extract reusable helper functions and test them independently (Step 3)
2. Modularize into single-responsibility functions (Step 4)
3. Add explicit error handling showing WHAT, WHERE, and WHY (Step 5)
