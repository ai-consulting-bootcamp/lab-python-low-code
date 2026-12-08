"""
Product Description Generator - Refactored Version
"""

import json
import os
from openai import OpenAI
from pydantic import BaseModel, Field, validator
from typing import List, Optional
from dotenv import load_dotenv

class Product(BaseModel):
    id: str
    name: str
    category: str
    price: float
    features: List[str] = []

    @validator('price')
    def price_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError('Price must be positive')
        return v

def load_json_file(file_path: str) -> dict:
    """Load and parse JSON file with error handling."""
    try:
        with open(file_path, 'r') as f:
            return json.load(f)

    except FileNotFoundError:
        error_msg = (
            f"ERROR in load_json_file(): FileNotFoundError\n"
            f"  Location: File '{file_path}' not found\n"
            f"  Current directory: {os.getcwd()}\n"
            f"  Suggestion: Check that the file path is correct"
        )
        print(error_msg)
        raise

    except json.JSONDecodeError as e:
        error_msg = (
            f"ERROR in load_json_file(): JSONDecodeError\n"
            f"  Location: File '{file_path}', line {e.lineno}, column {e.colno}\n"
            f"  Message: {e.msg}\n"
            f"  Suggestion: Check JSON syntax at line {e.lineno}"
        )
        print(error_msg)
        raise

from pydantic import ValidationError


def validate_product_data(product_dict: dict) -> Optional[Product]:
    """Validate product data using Pydantic."""
    try:
        return Product(**product_dict)

    except ValidationError as e:
        error_msg = (
            f"ERROR in validate_product_data(): ValidationError\n"
            f"  Product ID: {product_dict.get('id', 'unknown')}\n"
            f"  Invalid fields:\n"
        )

        for error in e.errors():
            error_msg += f"    - {error['loc']}: {error['msg']}\n"

        error_msg += f"  Suggestion: Fix the invalid fields above"
        print(error_msg)
        return None

    
def create_product_prompt(product: Product) -> str:
    """Generate OpenAI prompt for product."""
    prompt = f"""Create a product description for:
Name: {product.name}
Category: {product.category}
Price: ${product.price}
Features: {', '.join(product.features)}

Generate a compelling product description."""

    return prompt

def parse_api_response(response) -> str:
    """Parse OpenAI API response."""
    description = response.choices[0].message.content
    return description


def format_output(product: Product, description: str) -> dict:
    """Format final output."""
    return {
        "product_id": product.id,
        "name": product.name,
        "description": description
    }

def load_and_validate_products(json_path: str) -> List[Product]:
    """Load JSON and validate products."""
    data = load_json_file(json_path)
    products = []

    for item in data.get("products", []):
        product = validate_product_data(item)

        if product is not None:
            products.append(product)

    return products

from openai import APIError, APIConnectionError, APITimeoutError

def generate_description(product: Product, api_client) -> str:
    """Generate description for one product using API."""
    try:
        prompt = create_product_prompt(product)
        response = api_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}]
        )

        description = parse_api_response(response)
        return description

    except (APITimeoutError, APIConnectionError) as e:
        error_msg = (
            f"ERROR in generate_description(): Network error\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Error type: {type(e).__name__}\n"
            f"  Message: {str(e)}\n"
            f"  Suggestion: Check internet connection or timeout settings"
        )
        print(error_msg)
        raise

    except APIError as e:
        error_msg = (
            f"ERROR in generate_description(): APIError\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Error type: {type(e).__name__}\n"
            f"  Status code: {getattr(e, 'status_code', 'N/A')}\n"
            f"  Message: {str(e)}\n"
            f"  Suggestion: Check API key, rate limits, or try again later"
        )
        print(error_msg)
        raise

def process_products(products: List[Product], api_client) -> List[dict]:
    """Process all products and generate descriptions."""
    results = []

    for product in products:
        try:
            description = generate_description(product, api_client)
            result = format_output(product, description)
            results.append(result)

        except APIError as e:
            print(
                f"ERROR in process_products(): "
                f"Failed to process product {product.name} "
                f"(ID: {product.id})"
            )
            print(f"Error type: {type(e).__name__}")
            continue

    return results


def save_results(results: List[dict], output_path: str) -> None:
    """Save results to JSON file."""
    try:
        with open(output_path, 'w') as f:
            json.dump(results, f, indent=2)

    except OSError as e:
        error_msg = (
            f"ERROR in save_results(): {type(e).__name__}\n"
            f"  Location: File '{output_path}'\n"
            f"  Message: {str(e)}\n"
            f"  Suggestion: Check file path and write permissions"
        )
        print(error_msg)
        raise

def main():
    """Run the product description generator."""
    load_dotenv()
    api_client = OpenAI()

    products = load_and_validate_products("products.json")

    results = process_products(products, api_client)

    save_results(results, "results.json")

    return results


if __name__ == "__main__":
    main()

