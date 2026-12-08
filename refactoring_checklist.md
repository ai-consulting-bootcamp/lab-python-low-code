## Refactoring Checklist (product_listing_generator.ipynb)

### Issues Found:
- [ ] One notebook flow does everything: load image + call API + parse + save
- [ ] API call mixed with business logic (parsing and validation inside the same cell/function)
- [ ] Image reading has no clear error message when a file is missing
- [ ] Parsing the model's JSON: failure not shown with line/column
- [ ] No validation of the listing fields (a missing key would crash later)
- [ ] Hardcoded values (model name, folder, retry count, prompt inside the function)
- [ ] Retry logic only partly separated from the call
- [ ] Not testable without calling the API

### Priority:
1. Separate the API call from everything else (so the rest can be tested)
2. Error handling that shows WHAT / WHERE / WHY
3. Validate the listing with Pydantic
