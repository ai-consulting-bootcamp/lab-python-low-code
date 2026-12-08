### Code Refactoring 
Original code from Lab API Calling to ChatGPT (Week 1 Day4)

Analyze Your Code: identify refactoring opportunities
My notebook
 
## Issues Found:
Monolithic functions and mixed concerns:
- Cell 6 handles several steps: it selects a product, builds its metadata and prompt, encodes the image, calls the OpenAI API, parses the JSON response, and prints the result. Those steps will be harder to test and diagnose independently: If one part breaks, it can be harder to find the cause.
- Cell 2 creates a product_images folder, but the notebook doesn’t appear to to need, which can be confusing.

Repeated code:
- Cells 2 and 3 both load the dataset and assign to products_df. Cell 3 reloads the full training split before selecting 100 rows, replacing the DataFrame loaded in cell 2. The notebook fetches the same data twice, and the second fetch overwrites the first result.
- Cells 3 and 4 both encode an image and print its length and a short preview. Cell 3 defines a helper for encoding, but cell 4 repeats the encoding directly. The same task is written twice, so a later change might need to be made in both places.
- Some imports, such as pandas and base64, appear in multiple cells. This is common in notebooks, but can make them feel less organized.

Silent failures:
- The notebook doesn’t catch and hide exceptions, but it also doesn’t add context about which step failed when an error occurs. An error should show up, but the message may not clearly tell you whether the problem happened while loading data, calling the API, or reading the response.
- Cell 6 skips missing metadata using if pd.notna(...), without showing which fields were missing. If product details are absent, they’re left out of the prompt without telling you making incomplete data easy to miss.
- Cell 6 parses the API response as JSON but doesn’t check its contents. The response might be valid JSON but still be missing information the notebook expects. The code currently prints it without flagging that problem.

Hardcoded values:
- Cells 2 and 3: the dataset name and sample size (100) are fixed in the code. So to use a different dataset or number of products, someone has to edit the code.
- Cell 6: the model ("gpt-6-luna"), MIME type ("image/jpeg"), selected row (iloc[0]), and metadata columns are fixed. They can’t be changed easily without editing the cell.
- Cell 5: prompt requirements such as title length, description length, and number of features and keywords are embedded in the prompt text.  The writing rules are built into the prompt. Changing them means editing the prompt text itself.
 
## Priority:
1. Add input and response validation, with clearer error context: Check that the product has the details needed and that the API returned the expected information; make errors point to the step that failed.
2. Separate product preparation, API calling, and response parsing into focused functions: Give each part of the process its own small, clear job.
3. Load the dataset once and reuse the image-encoding helper: Avoid repeating work and use the existing helper instead of duplicating its task.
4. Move fixed settings into named constants or parameters: Put values that may change in easy-to-find places, so they can be updated without searching through the workflow.

## What was refactored and Learnings:
I refactored the product generator by separating product validation, prompt creation, image encoding, API requests, and response parsing into reusable helpers, with configurable settings collected as constants. The main challenge was keeping notebook cells in the right execution order and passing the correct values between functions. I learned that clear boundaries and helpful errors make the workflow easier to understand, reuse, and debug.