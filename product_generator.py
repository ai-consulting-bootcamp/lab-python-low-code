"""
product_generator.py - ORIGINAL code from Lab M1.05 (product_listing_generator_Blestari.ipynb)

The notebook code cells exported as one script, unchanged except for lines that only
work in Jupyter (marked "# [notebook only]"). Kept as the baseline before refactoring.
"""

# %% ---------- Notebook cell 1 ----------
# [notebook only] %pip install -q openai python-dotenv datasets pillow

# %% ---------- Notebook cell 2 ----------
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()                                  
api_key = os.getenv("OPENAI_API_KEY")           

if not api_key:
    raise ValueError("OPENAI_API_KEY not found - check the .env file in this folder")

client = OpenAI(api_key=api_key)
print("✅ OpenAI client initialized")

# %% ---------- Notebook cell 3 ----------
models = client.models.list()
print("✅ Key works. Vision-capable model available:", any(m.id == "gpt-4o-mini" for m in models))

# %% ---------- Notebook cell 4 ----------
from datasets import load_dataset
from pathlib import Path
import pandas as pd

N_PRODUCTS = 20   

print("Loading product dataset (streaming)...")
stream = load_dataset("ashraq/fashion-product-images-small", split="train", streaming=True)
rows = list(stream.take(N_PRODUCTS))
print(f"✓ Loaded {len(rows)} products")
print("Columns:", list(rows[0].keys()))

# %% ---------- Notebook cell 5 ----------
images_dir = Path("product_images")
images_dir.mkdir(exist_ok=True)

products = []
for row in rows:
    image_path = images_dir / f"{row['id']}.jpg"
    row["image"].convert("RGB").save(image_path)  
    products.append({
        "id": row["id"],
        "name": row["productDisplayName"],
        "category": f"{row['masterCategory']} > {row['subCategory']} > {row['articleType']}",
        "colour": row["baseColour"],
        "gender": row["gender"],
        "season": row["season"],
        "usage": row["usage"],
        "image_path": str(image_path),
    })

products_df = pd.DataFrame(products)
print(f"✓ Dataset prepared! Total products: {len(products_df)}")
products_df.head()

# %% ---------- Notebook cell 6 ----------
from PIL import Image
# [notebook only] from IPython.display import display

sample = products[0]
print(sample)
# [notebook only] display(Image.open(sample["image_path"]))

sample = products[1]
print(sample)
# [notebook only] display(Image.open(sample["image_path"]))

sample = products[2]
print(sample)
# [notebook only] display(Image.open(sample["image_path"]))

sample = products[3]
print(sample)
# [notebook only] display(Image.open(sample["image_path"]))

# %% ---------- Notebook cell 7 ----------
import base64

def encode_image_to_base64(image_path):
    with open(image_path, "rb") as img_file:
        encoded = base64.b64encode(img_file.read()).decode("utf-8")
    return encoded

def image_to_data_url(image_path):
    return f"data:image/jpeg;base64,{encode_image_to_base64(image_path)}"

sample_path = products_df.iloc[0]["image_path"]
encoded_image = encode_image_to_base64(sample_path)
print(f"Encoded image length: {len(encoded_image)} characters")
print(f"Encoded prefix: {encoded_image[:45]}...")
print(f"Data URL prefix: {image_to_data_url(sample_path)[:45]}...")

# %% ---------- Notebook cell 8 ----------
with open(sample_path, "rb") as f:
    original_bytes = f.read()

assert base64.b64decode(encoded_image) == original_bytes, "Round-trip failed: decoded bytes differ from the file"
print(f"✓ Round-trip OK: {len(original_bytes)} bytes -> {len(encoded_image)} base64 characters -> same {len(original_bytes)} bytes")

for product in products:
    product["image_data_url"] = image_to_data_url(product["image_path"])
print(f"✓ Encoded all {len(products)} product images")

# %% ---------- Notebook cell 9 ----------
def create_product_listing_prompt(product_name, category, colour=None, gender=None,
                                  season=None, usage=None, additional_info=None):
    """
    Create a prompt for generating product listings.

    Parameters:
    - product_name: Name of the product
    - category: Product category (e.g. "Apparel > Topwear > Shirts")
    - colour, gender, season, usage: Optional metadata from the dataset
    - additional_info: Optional extra information

    Returns:
    - Formatted prompt string
    """

    details = {
        "Name": product_name,
        "Category": category,
        "Colour": colour,
        "Target customer": gender,
        "Season": season,
        "Usage": usage,
        "Additional Info": additional_info,
    }
    product_info = "\n".join(f"- {label}: {value}" for label, value in details.items() if value)

    prompt = f"""You are an expert e-commerce copywriter. Analyze the product image and create a compelling product listing.

Product Information:
{product_info}

Please create a professional product listing that includes:

1. **Product Title** (catchy, SEO-friendly, 60 characters max)
2. **Product Description** (detailed, 150-200 words)
   - Highlight key features and benefits
   - Use persuasive language
   - Include relevant details visible in the image
3. **Key Features** (bullet points, 5-7 items)
4. **SEO Keywords** (comma-separated, 10-15 relevant keywords)

Do not mention a price, discounts or availability - that information is not provided.

Format your response as JSON with the following structure:
{{
    "title": "Product title here",
    "description": "Full description here",
    "features": ["Feature 1", "Feature 2", ...],
    "keywords": "keyword1, keyword2, ..."
}}

Be specific about what you see in the image. Mention colors, materials, design elements, and any distinctive features."""

    return prompt

# %% ---------- Notebook cell 10 ----------
# Checkpoint: Verify it has all the information
sample = products[0]
test_prompt = create_product_listing_prompt(
    product_name=sample["name"],
    category=sample["category"],
    colour=sample["colour"],
    gender=sample["gender"],
    season=sample["season"],
    usage=sample["usage"],
)

print("=" * 50)
print("PROMPT TEMPLATE")
print("=" * 50)
print(test_prompt)

required = [sample["name"], sample["category"], "60 characters", "150-200 words",
            "5-7 items", "10-15", '"title"', '"description"', '"features"', '"keywords"']
missing = [item for item in required if item not in test_prompt]
print("\n✓ Prompt contains all product info and instructions" if not missing else f"\n⚠ Missing from prompt: {missing}")

# %% ---------- Notebook cell 11 ----------
test_prompt = create_product_listing_prompt(
    product_name="Wireless Bluetooth Headphones",
    category="Electronics",
    additional_info="Price: $79.99. Noise cancelling, 30-hour battery"
)

print("=" * 50)
print("PROMPT TEMPLATE")
print("=" * 50)
print(test_prompt)

required = ["Wireless Bluetooth Headphones", "Electronics", "60 characters", "150-200 words",
            "5-7 items", "10-15", '"title"', '"description"', '"features"', '"keywords"']
missing = [item for item in required if item not in test_prompt]
print("\n✓ Prompt contains all product info and instructions" if not missing else f"\n⚠ Missing from prompt: {missing}")

# %% ---------- Notebook cell 12 ----------
import json
import time
from openai import APIConnectionError, APITimeoutError, RateLimitError, OpenAIError

MODEL = "gpt-4o-mini"
REQUIRED_KEYS = {"title", "description", "features", "keywords"}


def parse_listing_json(text):
    """Parse the model's reply into a dict. Strips markdown code fences if present."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    listing = json.loads(cleaned)
    missing = REQUIRED_KEYS - listing.keys()
    if missing:
        raise ValueError(f"JSON is missing keys: {sorted(missing)}")
    return listing


def generate_product_listing(product, model=MODEL, max_retries=3, temperature=0.7):
    """
    Send one product image + prompt to the ChatGPT vision API.

    Returns a dict with status "success" (and the parsed listing) or "error" (and the message).
    Never raises, so it is safe to use inside a batch loop.
    """
    result = {"id": product["id"], "name": product["name"], "model": model}
    try:
        prompt = create_product_listing_prompt(
            product_name=product["name"],
            category=product["category"],
            colour=product.get("colour"),
            gender=product.get("gender"),
            season=product.get("season"),
            usage=product.get("usage"),
        )
        image_url = image_to_data_url(product["image_path"])  # fails cleanly if the file is missing
    except Exception as e:
        return {**result, "status": "error", "error": f"Input error: {type(e).__name__}: {e}"}

    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": image_url, "detail": "low"}},
        ],
    }]

    for attempt in range(1, max_retries + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=temperature,
                max_tokens=800,
            )
            raw = response.choices[0].message.content
            try:
                listing = parse_listing_json(raw)
            except (json.JSONDecodeError, ValueError) as e:
                return {**result, "status": "error", "error": f"JSON parse error: {e}", "raw_response": raw}
            return {
                **result,
                "status": "success",
                "listing": listing,
                "tokens": response.usage.total_tokens,
                "attempts": attempt,
            }
        except (RateLimitError, APITimeoutError, APIConnectionError) as e:
            if attempt == max_retries:
                return {**result, "status": "error", "error": f"{type(e).__name__} after {attempt} attempts"}
            wait = 2 ** attempt  # 2s, 4s, ...
            print(f"  {type(e).__name__} - retrying in {wait}s (attempt {attempt}/{max_retries})")
            time.sleep(wait)
        except OpenAIError as e:  # e.g. invalid key, bad request: retrying will not help
            return {**result, "status": "error", "error": f"{type(e).__name__}: {e}"}

# %% ---------- Notebook cell 13 ----------
single = generate_product_listing(products[0])

print("API call succeeded:", single["status"] == "success")
if single["status"] == "success":
    listing = single["listing"]
    print("Response received:  ", single["tokens"], "tokens")
    print("JSON parsed:        ", type(listing).__name__, "with keys", sorted(listing))
    print("\n" + "=" * 50)
    print(f"Product: {single['name']}")
    print("=" * 50)
    print("TITLE:", listing["title"], f"({len(listing['title'])} chars)")
    print("\nDESCRIPTION:", listing["description"])
    print(f"({len(listing['description'].split())} words)")
    print("\nFEATURES:")
    for feature in listing["features"]:
        print(" -", feature)
    print("\nKEYWORDS:", listing["keywords"])
else:
    print("Error:", single["error"])

# %% ---------- Notebook cell 14 ----------
import pandas as pd


def process_products(products, delay=0.5):
    """Generate a listing for each product. One failure does not stop the batch."""
    results = []
    for i, product in enumerate(products, start=1):
        result = generate_product_listing(product)
        results.append(result)
        mark = "✓" if result["status"] == "success" else "✗"
        print(f"[{i:>2}/{len(products)}] {mark} {product['name'][:50]}"
              + ("" if result["status"] == "success" else f"  -> {result['error']}"))
        time.sleep(delay)
    return results


def save_results(results, json_path="generated_listings.json", csv_path="generated_listings.csv"):
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    rows = [{
        "id": r["id"],
        "name": r["name"],
        "title": r["listing"]["title"],
        "description": r["listing"]["description"],
        "features": " | ".join(r["listing"]["features"]),
        "keywords": r["listing"]["keywords"],
        "tokens": r["tokens"],
    } for r in results if r["status"] == "success"]
    pd.DataFrame(rows).to_csv(csv_path, index=False, encoding="utf-8")
    return json_path, csv_path


start = time.time()
results = process_products(products)
json_path, csv_path = save_results(results)

succeeded = [r for r in results if r["status"] == "success"]
failed = [r for r in results if r["status"] == "error"]
print(f"\nProcessed {len(results)} products in {time.time() - start:.0f}s: "
      f"{len(succeeded)} succeeded, {len(failed)} failed")
print(f"Total tokens: {sum(r['tokens'] for r in succeeded)}")
print(f"Saved: {json_path}, {csv_path}")

# %% ---------- Notebook cell 15 ----------
# 1. Results saved correctly: read the files back
with open(json_path, encoding="utf-8") as f:
    saved = json.load(f)
saved_df = pd.read_csv(csv_path)
print(f"✓ {json_path}: {len(saved)} results (matches batch: {len(saved) == len(results)})")
print(f"✓ {csv_path}: {len(saved_df)} listings (matches successes: {len(saved_df) == len(succeeded)})")
print(saved_df[["name", "title", "tokens"]].head())

# 2. Errors handled gracefully: a product whose image file does not exist
broken = {**products[0], "id": "broken", "image_path": "product_images/does_not_exist.jpg"}
broken_result = generate_product_listing(broken)
print("\nBroken product ->", broken_result["status"], "|", broken_result["error"])
assert broken_result["status"] == "error", "expected a handled error, not a crash"
print("✓ Missing image returned an error instead of crashing the batch")
