# Lab Proof
## Step 1: Starter Code Analysis

6 Analysis Questions
What happens if products.json doesn't exist?
- open(json_file, 'r') raises an unhandled FileNotFoundError and crashes without explaining the file path, current working directory, or how to fix it.

What happens if JSON is invalid (malformed.json)?
- json.load(f) raises an unhandled JSONDecodeError without extra context or guidance on where to inspect the file.

What happens if product validation fails (invalid_products.json)?
- Product(**item) is inside try: with except: pass (a silent failure). Invalid products are silently dropped, and you never see which product failed or which field (price <= 0, missing field, wrong type) caused it.

What happens if the API call fails?
- client.chat.completions.create(...) has no try/except block (nor retry or timeout handling). Network errors, rate limits, auth failures, or API errors crash or leave partial/unexplained failures. In addition, the API key is hardcoded as "your-api-key-here" instead of read from the environment (os.getenv("OPENAI_API_KEY")).

What functions do multiple things?
- generate_product_descriptions(json_file) is a monolith that handles five separate concerns in one place: loading the JSON file, validating products, building prompts, calling the OpenAI API + parsing responses, and writing results.json.

Where is code repeated or extractable as a helper function?
- Prompt formatting, response text extraction, output dictionary creation, file loading, and product validation are all inline inside the main function and should be separated into small, single-purpose helper functions.