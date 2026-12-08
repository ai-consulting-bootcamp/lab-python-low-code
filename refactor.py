"""
Product Description Generator - REFACTORED (Steps 2-4: helpers, focused functions, error handling)
The original starter code is kept separately in starter_code.py.
"""

import json
import os
from typing import List, Optional

from dotenv import load_dotenv
from openai import APIConnectionError, APIError, APITimeoutError, OpenAI
from pydantic import BaseModel, Field, ValidationError

load_dotenv()  # reads OPENAI_API_KEY from the .env file

# gpt-4 is deprecated: use a current model (check platform.openai.com/docs/models)
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


# ---------- Data model ----------

class Product(BaseModel):
    id: str
    name: str
    category: str
    price: float = Field(gt=0)  # gt=0 means "greater than 0"
    features: List[str] = Field(default_factory=list)


# ---------- Step 2: helper functions ----------

def load_json_file(file_path: str) -> dict:
    """Load and parse a JSON file with clear error messages."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(
            f"ERROR in load_json_file(): FileNotFoundError\n"
            f"  Location: File '{file_path}' not found\n"
            f"  Current directory: {os.getcwd()}\n"
            f"  Suggestion: Check that the file path is correct"
        )
        raise
    except json.JSONDecodeError as e:
        print(
            f"ERROR in load_json_file(): JSONDecodeError\n"
            f"  Location: File '{file_path}', line {e.lineno}, column {e.colno}\n"
            f"  Message: {e.msg}\n"
            f"  Suggestion: Check JSON syntax at line {e.lineno}"
        )
        raise


def validate_product_data(product_dict: dict) -> Optional[Product]:
    """Check one product with Pydantic. Returns None if it is invalid."""
    try:
        return Product(**product_dict)
    except ValidationError as e:
        msg = (
            f"ERROR in validate_product_data(): ValidationError\n"
            f"  Product ID: {product_dict.get('id', 'unknown')}\n"
            f"  Invalid fields:\n"
        )
        for error in e.errors():
            msg += f"    - {error['loc']}: {error['msg']}\n"
        msg += "  Suggestion: Fix the invalid fields above"
        print(msg)
        return None


def create_product_prompt(product: Product) -> str:
    """Build the prompt text for one product."""
    features = ", ".join(product.features) or "No features listed"
    return (
        "Create a product description for:\n"
        f"Name: {product.name}\n"
        f"Category: {product.category}\n"
        f"Price: ${product.price:.2f}\n"
        f"Features: {features}\n\n"
        "Generate a compelling product description."
    )


def parse_api_response(response) -> str:
    """Take the description text out of the OpenAI answer."""
    if not response.choices or not response.choices[0].message.content:
        print(
            "ERROR in parse_api_response(): ValueError\n"
            "  Message: The API returned an empty description\n"
            "  Suggestion: Try again or check the prompt"
        )
        raise ValueError("The API returned an empty description")
    return response.choices[0].message.content.strip()


def format_output(product: Product, description: str) -> dict:
    """Put one result into the final output format."""
    return {
        "product_id": product.id,
        "name": product.name,
        "description": description,
    }


# ---------- Step 3: focused functions, one job each ----------

def load_and_validate_products(json_path: str) -> List[Product]:
    """Load the JSON file and keep only the valid products."""
    data = load_json_file(json_path)
    products = []
    for item in data.get("products", []):
        product = validate_product_data(item)
        if product is not None:
            products.append(product)
    print(f"Loaded {len(products)} valid product(s) from '{json_path}'")
    return products


def generate_description(product: Product, api_client) -> str:
    """Ask OpenAI for a description of one product."""
    prompt = create_product_prompt(product)
    try:
        response = api_client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
        )
    except APITimeoutError as e:
        print(
            f"ERROR in generate_description(): APITimeoutError\n"
            f"  Location: OpenAI API call for '{product.name}' (ID: {product.id})\n"
            f"  Message: No answer within the time limit ({e})\n"
            f"  Suggestion: Check your internet connection or try again later"
        )
        raise
    except APIConnectionError as e:
        print(
            f"ERROR in generate_description(): APIConnectionError\n"
            f"  Location: OpenAI API call for '{product.name}' (ID: {product.id})\n"
            f"  Message: Could not connect to OpenAI ({e})\n"
            f"  Suggestion: Check your internet connection, VPN or firewall"
        )
        raise
    except APIError as e:
        print(
            f"ERROR in generate_description(): APIError\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Error type: {type(e).__name__}\n"
            f"  Status code: {getattr(e, 'status_code', 'N/A')}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check API key, model name, rate limits, or try again later"
        )
        raise
    return parse_api_response(response)


def process_products(products: List[Product], api_client) -> List[dict]:
    """Generate descriptions for all products. One failure does not stop the rest."""
    results = []
    for product in products:
        try:
            description = generate_description(product, api_client)
            results.append(format_output(product, description))
            print(f"OK: {product.name}")
        except (APIError, ValueError) as e:
            # The detailed message was already printed where the error happened
            print(f"SKIPPED in process_products(): {product.name} ({type(e).__name__}), continuing")
    return results


def save_results(results: List[dict], output_path: str) -> None:
    """Save the results to a JSON file."""
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"Saved {len(results)} result(s) to '{output_path}'")
    except OSError as e:
        print(
            f"ERROR in save_results(): {type(e).__name__}\n"
            f"  Location: File '{output_path}'\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check that the folder exists and the file is not open"
        )
        raise


def main(json_path: str = "products.json", output_path: str = "results.json") -> List[dict]:
    """Orchestrate the steps. It only calls other functions, it does no work itself."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print(
            "ERROR in main(): Missing API key\n"
            "  Location: .env file\n"
            "  Suggestion: Add OPENAI_API_KEY=... to your .env file"
        )
        return []

    try:
        products = load_and_validate_products(json_path)
    except (FileNotFoundError, json.JSONDecodeError):
        # The detailed message was already printed by load_json_file()
        print("Stopped: could not load the products file.")
        return []
    if not products:
        print("No valid products to process.")
        return []

    client = OpenAI(api_key=api_key, timeout=30)  # stop waiting after 30 seconds
    results = process_products(products, client)
    if not results:
        # Do not overwrite an existing results file with an empty list
        print("No descriptions were generated, so the results file was not changed.")
        return []
    save_results(results, output_path)
    return results


# This block must always stay at the very bottom of the file.
if __name__ == "__main__":
    import sys

    # Usage: python refactor.py [input.json] [output.json]
    main(*sys.argv[1:3])
