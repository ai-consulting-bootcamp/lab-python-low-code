"""
Product Description Generator - REFACTORED
Lab M2.02, Path 2: helper functions, modular design, errors that show WHERE.
"""
import json
import os
from typing import List, Optional

from dotenv import load_dotenv
from openai import OpenAI, APIError, APIConnectionError, APITimeoutError
from pydantic import BaseModel, Field, ValidationError

import logging
from openai_wrapper import OpenAIWrapper

# ---------- Step 7: Logging (screen + product_generator.log) ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.FileHandler("product_generator.log"), logging.StreamHandler()],
)
logger = logging.getLogger("product_generator")

# ---------- Settings (no hardcoded values inside functions) ----------
load_dotenv()
MODEL = "gpt-4o-mini"
INPUT_FILE = "products.json"
OUTPUT_FILE = "results.json"


class Product(BaseModel):
    id: str
    name: str
    category: str
    price: float = Field(gt=0)
    features: List[str] = []


# ---------- Step 2: Helper functions ----------
def load_json_file(file_path: str) -> dict:
    """Load and parse a JSON file. Shows WHERE it fails."""
    try:
        with open(file_path, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        print(
            f"ERROR in load_json_file(): FileNotFoundError\n"
            f"  Location: file '{file_path}' not found\n"
            f"  Current directory: {os.getcwd()}\n"
            f"  Suggestion: check the file name and run the script from the lab folder"
        )
        raise
    except json.JSONDecodeError as e:
        print(
            f"ERROR in load_json_file(): JSONDecodeError\n"
            f"  Location: file '{file_path}', line {e.lineno}, column {e.colno}\n"
            f"  Message: {e.msg}\n"
            f"  Suggestion: check the JSON syntax at line {e.lineno} (missing comma or quote?)"
        )
        raise


def validate_product_data(product_dict: dict) -> Optional[Product]:
    """Turn a dict into a Product. Shows WHICH fields are invalid and WHY."""
    try:
        return Product(**product_dict)
    except ValidationError as e:
        msg = (
            f"ERROR in validate_product_data(): ValidationError\n"
            f"  Product ID: {product_dict.get('id', 'unknown')}\n"
            f"  Invalid fields:\n"
        )
        for err in e.errors():
            msg += f"    - {err['loc'][0]}: {err['msg']}\n"
        msg += "  Suggestion: fix the fields above in the JSON file"
        print(msg)
        return None


def create_product_prompt(product: Product) -> str:
    """Build the prompt text for one product (no API call here)."""
    return (
        f"Create a product description for:\n"
        f"Name: {product.name}\n"
        f"Category: {product.category}\n"
        f"Price: ${product.price}\n"
        f"Features: {', '.join(product.features)}\n\n"
        f"Generate a compelling product description in 2-3 sentences."
    )


def parse_api_response(response) -> str:
    """Pull the text out of an OpenAI response. Shows WHERE if it is empty or odd."""
    try:
        text = response.choices[0].message.content
    except (AttributeError, IndexError) as e:
        print(
            f"ERROR in parse_api_response(): {type(e).__name__}\n"
            f"  Location: response.choices[0].message.content\n"
            f"  Message: {e}\n"
            f"  Suggestion: the API returned an unexpected shape, print the raw response"
        )
        raise
    if not text:
        raise ValueError("ERROR in parse_api_response(): the API returned an empty description")
    return text.strip()


def format_output(product: Product, description: str) -> dict:
    """Shape one result row for results.json."""
    return {"product_id": product.id, "name": product.name, "description": description}

# ---------- Step 3: Modular functions (one job each) + Step 4: error handling ----------
def load_and_validate_products(json_path: str) -> List[Product]:
    """Load the JSON file and keep only valid products."""
    data = load_json_file(json_path)
    if "products" not in data:
        raise KeyError(
            f"ERROR in load_and_validate_products(): KeyError\n"
            f"  Location: file '{json_path}' has no 'products' list\n"
            f"  Suggestion: the JSON must look like {{\"products\": [...]}}"
        )
    products = []
    for item in data["products"]:
        product = validate_product_data(item)
        if product:
            products.append(product)
    print(f"Loaded {len(products)} valid of {len(data['products'])} products from '{json_path}'")
    return products


def generate_description(product: Product, api_client) -> str:
    """Call the API for ONE product. Shows WHERE API errors happen."""
    try:
        response = api_client.chat(create_product_prompt(product))
        return parse_api_response(response)
    except (APITimeoutError, APIConnectionError) as e:
        print(
            f"ERROR in generate_description(): {type(e).__name__} (network)\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Message: {e}\n"
            f"  Suggestion: check your internet connection, then try again"
        )
        raise
    except APIError as e:
        print(
            f"ERROR in generate_description(): {type(e).__name__}\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Status code: {getattr(e, 'status_code', 'N/A')}\n"
            f"  Message: {e}\n"
            f"  Suggestion: check API key, model name, rate limits, or try again later"
        )
        raise


def process_products(products: List[Product], api_client) -> List[dict]:
    """Loop over products. One failure does NOT stop the others."""
    results = []
    for product in products:
        logger.info(f"Generating description for {product.id} {product.name}")
        try:
            description = generate_description(product, api_client)
            results.append(format_output(product, description))
            logger.info(f"OK       {product.id} {product.name}")
        except Exception as e:
            logger.error(f"SKIPPED  {product.id} {product.name}: {type(e).__name__}: {e}")
    return results


def save_results(results: List[dict], output_path: str) -> None:
    """Write results to a JSON file. Shows WHERE file errors happen."""
    try:
        with open(output_path, "w") as f:
            json.dump(results, f, indent=2)
        print(f"Saved {len(results)} results to '{output_path}'")
    except OSError as e:
        print(
            f"ERROR in save_results(): {type(e).__name__}\n"
            f"  Location: file '{output_path}'\n"
            f"  Message: {e}\n"
            f"  Suggestion: check the folder exists and you have write permission"
        )
        raise


def main(json_path: str = INPUT_FILE, output_path: str = OUTPUT_FILE) -> List[dict]:
    """Only orchestrates: load, generate, save."""
    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError(
            "ERROR in main(): OPENAI_API_KEY missing\n"
            "  Suggestion: add it to the .env file in the lab folder"
        )
    logger.info(f"Run started: {json_path} -> {output_path}")
    client = OpenAIWrapper(model=MODEL)
    try:
        products = load_and_validate_products(json_path)
    except Exception as e:
        logger.error(f"Run stopped in load step: {type(e).__name__}")
        raise
    logger.info(f"Validated {len(products)} products")
    results = process_products(products, client)
    save_results(results, output_path)
    logger.info(f"Run finished: {len(results)} descriptions")
    return results


if __name__ == "__main__":
    main()