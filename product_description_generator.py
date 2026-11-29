
from dotenv import load_dotenv
import json
import os
from typing import List, Optional

from openai import OpenAI, APIError, APIConnectionError, APITimeoutError
from pydantic import BaseModel, Field, ValidationError, validator


class Product(BaseModel):
    id: str
    name: str
    category: str
    price: float
    features: list[str] = Field(default_factory=list)

    @validator("price")
    def price_must_be_positive(cls, value):
        if value <= 0:
            raise ValueError("Price must be positive")
        return value


def load_json_file(file_path: str) -> dict:
    """Load and parse JSON file with error handling."""
    try:
        with open(file_path, "r") as f:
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

        error_msg += "  Suggestion: Fix the invalid fields above"
        print(error_msg)
        return None


def create_product_prompt(product: Product) -> str:
    """Generate OpenAI prompt for product."""
    return f"""Create a product description for:
Name: {product.name}
Category: {product.category}
Price: ${product.price}
Features: {', '.join(product.features)}

Generate a compelling product description."""


def parse_api_response(response) -> str:
    """Parse OpenAI API response."""
    try:
        return response.choices[0].message.content

    except (AttributeError, IndexError, TypeError) as e:
        raise ValueError(
            f"Error in parse_api_response(): "
            f"Could not extract the description from the API response. "
            f"Reason: {e}"
        )


def format_output(product: Product, description: str) -> dict:
    """Format final output."""
    return {
        "product_id": product.id,
        "name": product.name,
        "description": description,
    }


def load_and_validate_products(json_path: str) -> List[Product]:
    """Load JSON and validate products."""
    data = load_json_file(json_path)

    products = []

    for product_dict in data["products"]:
        product = validate_product_data(product_dict)

        if product is not None:
            products.append(product)

    return products


def generate_description(product: Product, api_client) -> str:
    """Generate description for one product using API."""
    prompt = create_product_prompt(product)

    try:
        response = api_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "user", "content": prompt}
            ]
        )

        return parse_api_response(response)

    except APITimeoutError as e:
        error_msg = (
            f"ERROR in generate_description(): APITimeoutError\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Message: {str(e)}\n"
            f"  Suggestion: Check your connection and try again"
        )
        print(error_msg)
        raise

    except APIConnectionError as e:
        error_msg = (
            f"ERROR in generate_description(): APIConnectionError\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Message: {str(e)}\n"
            f"  Suggestion: Check your internet connection and try again"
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
            results.append(format_output(product, description))

        except Exception as e:
            print(
                f"Error in process_products(): "
                f"Could not process product {product.id}. Reason: {e}"
            )

    return results


def save_results(results: List[dict], output_path: str) -> None:
    """Save results to JSON file."""
    try:
        with open(output_path, "w") as f:
            json.dump(results, f, indent=4)

    except OSError as e:
        raise OSError(
            f"Error in save_results(): Could not save results to "
            f"{output_path}. Reason: {e}"
        ) from e


def main():
    """Run the product description generator."""
    try:
        load_dotenv()
        products = load_and_validate_products("products.json")
        api_client = OpenAI()
        results = process_products(products, api_client)
        save_results(results, "results.json")
        print(f"Successfully processed {len(results)} products.")

    except Exception as e:
        print(f"Error in main(): {e}")


if __name__ == "__main__":
    main()
