"""
Product Description Generator - STARTER CODE (Needs Refactoring)
This code works but has many issues that need to be fixed.
"""

import json
import os
from openai import OpenAI, APIError, APIConnectionError
from pydantic import BaseModel, Field, field_validator, ValidationError
from typing import List, Optional
from dotenv import load_dotenv
load_dotenv()

class Product(BaseModel):
    id: str
    name: str
    category: str
    price: float
    features: List[str] = []
    
    @field_validator('price')
    @classmethod
    def price_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError('Price must be positive')
        return v
 
def load_json_file(file_path: str) -> dict:
    try:
        with open(file_path, 'r') as f:
            return json.load(f)

    except FileNotFoundError:
        print(f"[load_json_file] FileNotFoundError: '{file_path}' not found.")
        print("Please check the filename and file location.")
        raise

    except json.JSONDecodeError as e:
        print(f"[load_json_file] JSONDecodeError in '{file_path}'.")
        print(f"Line {e.lineno}, column {e.colno}: {e.msg}")
        print("Please check the JSON file syntax.")
        raise

    
def validate_product_data(product_dict: dict) -> Optional[Product]:
    try:
        return Product(**product_dict)

    except ValidationError as e:
        product_id = product_dict.get("id", "Unknown")
        print(f"[validate_product_data] ValidationError for product {product_id}:")
        print(e)
        print("Please check the product data. Skipping product.")
        return None

    
def create_product_prompt(product: Product) -> str:
    return f"""Create a product description for:
Name: {product.name}
Category: {product.category}
Price: ${product.price}
Features: {', '.join(product.features)}

Generate a compelling product description."""

def parse_api_response(response) -> str:
    return response.choices[0].message.content


def format_output(product: Product, description: str) -> dict:
    return {
        "product_id": product.id,
        "name": product.name,
        "description": description
    }


def load_and_validate_products(json_path: str) -> List[Product]:
    data = load_json_file(json_path)

    products = []
    for item in data.get('products', []):
        product = validate_product_data(item)
        if product is not None:
            products.append(product)

    return products


def generate_description(product: Product, api_client) -> str:
    prompt = create_product_prompt(product)

    try:
        response = api_client.chat.completions.create(
            model="gpt-5-mini",
            messages=[{"role": "user", "content": prompt}]
        )

        return parse_api_response(response)

    except APIConnectionError as e:
        print(f"[generate_description] Network error for product {product.id}:")
        print(e)
        print("Please check your internet connection.")
        raise

    except APIError as e:
        print(f"[generate_description] API error for product {product.id}:")
        print(f"Error type: {type(e).__name__}")
        print(f"Status code: {getattr(e, 'status_code', 'N/A')}")
        print(e)
        print("Please check your API key, model or API availability.")
        raise



def process_products(products: List[Product], api_client) -> List[dict]:
    results = []

    for product in products:
        description = generate_description(product, api_client)
        results.append(format_output(product, description))

    return results


def save_results(results: List[dict], output_path: str) -> None:
    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)


def generate_product_descriptions(json_file):
    # Load and validate products
    products = load_and_validate_products(json_file)
    
    # Generate descriptions
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    results = process_products(products, client)

    
    # Save results
    save_results(results, 'results.json')
    
    return results
 
# Usage
if __name__ == "__main__":
    generate_product_descriptions("products.json")