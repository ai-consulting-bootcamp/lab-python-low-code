"""Product description generator (refactored)."""

import json
import os
from typing import List, Optional

from dotenv import load_dotenv, find_dotenv
from openai import (
    OpenAI, APIError, APIConnectionError, APITimeoutError,
    RateLimitError, AuthenticationError,
)
from pydantic import BaseModel, Field, ValidationError

MODEL = "gpt-4o-mini"
INPUT_FILE = "products.json"
OUTPUT_FILE = "results.json"


class Product(BaseModel):
    id: str
    name: str
    category: str
    price: float = Field(gt=0)
    features: List[str] = []


# ---------- helper: one place for all error messages ----------
def report_error(function_name, error_type, location, message, suggestion):
    print(
        f"ERROR in {function_name}(): {error_type}\n"
        f"  Location: {location}\n"
        f"  Message: {message}\n"
        f"  Suggestion: {suggestion}"
    )


# ---------- loading ----------
def load_json_file(file_path: str) -> dict:
    """Load and parse a JSON file."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        report_error(
            "load_json_file", "FileNotFoundError",
            f"File '{file_path}' not found (current folder: {os.getcwd()})",
            "The file does not exist at this path",
            "Check the file name and run the code from the right folder",
        )
        raise
    except json.JSONDecodeError as e:
        report_error(
            "load_json_file", "JSONDecodeError",
            f"File '{file_path}', line {e.lineno}, column {e.colno}",
            e.msg,
            f"Check the JSON syntax at line {e.lineno} (often a missing comma or bracket)",
        )
        raise
    except PermissionError:
        report_error(
            "load_json_file", "PermissionError",
            f"File '{file_path}'",
            "No permission to read this file",
            "Check the file permissions",
        )
        raise


# ---------- validation ----------
def validate_product_data(product_dict: dict) -> Optional[Product]:
    """Validate one product. Returns None (and says why) if invalid."""
    try:
        return Product(**product_dict)
    except ValidationError as e:
        details = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        report_error(
            "validate_product_data", "ValidationError",
            f"Product ID: {product_dict.get('id', 'unknown')}",
            details,
            "Fix the invalid fields in the JSON file",
        )
        return None
    except TypeError:
        report_error(
            "validate_product_data", "TypeError",
            f"Item: {product_dict!r}",
            "A product must be a JSON object with fields",
            "Check the structure of the products list",
        )
        return None


def load_and_validate_products(json_path: str) -> List[Product]:
    """Load the file and return only the valid products."""
    data = load_json_file(json_path)
    if not isinstance(data, dict) or "products" not in data:
        report_error(
            "load_and_validate_products", "KeyError",
            f"File '{json_path}'",
            "The key 'products' is missing",
            'The file must look like {"products": [ ... ]}',
        )
        raise KeyError("products")

    products, skipped = [], 0
    for item in data["products"]:
        product = validate_product_data(item)
        if product is None:
            skipped += 1
        else:
            products.append(product)
    print(f"Loaded {len(products)} valid products, skipped {skipped} invalid ones")
    return products


# ---------- prompt, API, response ----------
def create_product_prompt(product: Product) -> str:
    """Build the prompt for one product."""
    return (
        "Create a product description for:\n"
        f"Name: {product.name}\n"
        f"Category: {product.category}\n"
        f"Price: ${product.price}\n"
        f"Features: {', '.join(product.features)}\n\n"
        "Generate a compelling product description."
    )


def parse_api_response(response) -> str:
    """Get the text out of the API response."""
    try:
        text = response.choices[0].message.content
    except (AttributeError, IndexError) as e:
        report_error(
            "parse_api_response", type(e).__name__,
            "The response has no choices or message",
            str(e),
            "Print the raw response to see its structure",
        )
        raise ValueError("Unexpected API response format") from e
    if not text or not text.strip():
        report_error(
            "parse_api_response", "EmptyResponse",
            "The model returned empty text",
            "No description was generated",
            "Try again or check the prompt",
        )
        raise ValueError("Empty API response")
    return text.strip()


def report_api_error(product: Product, error: Exception, suggestion: str):
    report_error(
        "generate_description", type(error).__name__,
        f"Product '{product.name}' (ID: {product.id})",
        f"status {getattr(error, 'status_code', 'N/A')}: {error}",
        suggestion,
    )


def generate_description(product: Product, client) -> str:
    """One API call for one product. Only handles the API."""
    prompt = create_product_prompt(product)
    try:
        response = client.chat.completions.create(
            model=MODEL, messages=[{"role": "user", "content": prompt}]
        )
        return parse_api_response(response)
    except AuthenticationError as e:
        report_api_error(product, e, "Check your API key in the .env file")
        raise
    except RateLimitError as e:
        report_api_error(product, e, "Wait a moment, or check your usage limits")
        raise
    except APITimeoutError as e:
        report_api_error(product, e, "The request took too long. Try again")
        raise
    except APIConnectionError as e:
        report_api_error(product, e, "Check your internet connection")
        raise
    except APIError as e:
        report_api_error(product, e, "Read the message above and check the OpenAI status page")
        raise


# ---------- processing and saving ----------
def format_output(product: Product, description: str) -> dict:
    return {"product_id": product.id, "name": product.name, "description": description}


def process_products(products: List[Product], client) -> List[dict]:
    """Run all products. One failure does not stop the others."""
    results, failed = [], []
    for product in products:
        try:
            results.append(format_output(product, generate_description(product, client)))
        except (APIError, ValueError):
            failed.append(product.id)       # error was already shown
    print(f"Done: {len(results)} descriptions, {len(failed)} failed")
    if failed:
        print(f"  Failed product IDs: {failed}")
    return results


def save_results(results: List[dict], output_path: str) -> None:
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        print(f"Saved {len(results)} results to {output_path}")
    except OSError as e:
        report_error(
            "save_results", type(e).__name__,
            f"File '{output_path}'", str(e),
            "Check that the folder exists and you can write to it",
        )
        raise


# ---------- setup and main ----------
def get_client() -> OpenAI:
    load_dotenv(find_dotenv(usecwd=True))
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        report_error(
            "get_client", "MissingAPIKey",
            "Environment variable OPENAI_API_KEY",
            "No API key found",
            "Add OPENAI_API_KEY to your .env file",
        )
        raise ValueError("OPENAI_API_KEY missing")
    return OpenAI(api_key=api_key)


def main(json_path: str = INPUT_FILE, output_path: str = OUTPUT_FILE) -> List[dict]:
    """Only orchestrates. The work happens in the functions above."""
    products = load_and_validate_products(json_path)
    client = get_client()
    results = process_products(products, client)
    save_results(results, output_path)
    return results


if __name__ == "__main__":
    main()