"""
Lab | From hacky script to "we could ship this" 
Name: Rebecca Tatang Widjaja

Product Description Generator (refactored)

STARTER CODE (Needs Refactoring)
This code works but has many issues that need to be fixed.
"""

# import tools
import json
import os
from openai import OpenAI, APIError
from pydantic import BaseModel, Field, ValidationError, field_validator
from typing import List, Optional
from types import SimpleNamespace

class Product(BaseModel): # defines the product
    id: str
    name: str
    category: str
    price: float
    features: List[str] = [] # a list of text features
    
    @field_validator('price')
    def price_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError('Price must be positive')
        return v
 
def generate_product_descriptions(
    json_file: str,
    output_file: str = "results.json",
    client: Optional[OpenAI] = None,
    model: str = "gpt-4o-mini",
) -> List[dict]:
    """Orchestrate product loading, description generation, and saving results."""
    valid_products = load_and_validate_products(json_file)
    active_client = client or OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    results = process_products(valid_products, active_client, model=model)
    save_results(results, output_file)
    return results

def load_json_file(file_path: str) -> dict:
    """Load and parse a JSON file with explicit error context."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        error_msg = (
            f"ERROR in load_json_file(): FileNotFoundError\n"
            f"  Location: File '{file_path}' (cwd: {os.getcwd()})\n"
            f"  Message: File does not exist\n"
            f"  Suggestion: Check the file path or create '{file_path}' in the project folder"
        )
        print(error_msg)
        raise
    except json.JSONDecodeError as e:
        error_msg = (
            f"ERROR in load_json_file(): JSONDecodeError\n"
            f"  Location: File '{file_path}', line {e.lineno}, column {e.colno}\n"
            f"  Message: {e.msg}\n"
            f"  Suggestion: Fix invalid JSON syntax around line {e.lineno}"
        )
        print(error_msg)
        raise


def validate_product_data(product_dict: dict) -> Optional[Product]:
    """Validate a single product dictionary using Pydantic."""
    try:
        return Product(**product_dict)
    except ValidationError as e:
        product_id = product_dict.get("id", "unknown") if isinstance(product_dict, dict) else "unknown"
        error_msg = (
            f"ERROR in validate_product_data(): ValidationError\n"
            f"  Location: Product ID '{product_id}'\n"
            f"  Message: Product failed schema validation\n"
            f"  Suggestion: Fix the invalid fields below:\n"
        )
        for err in e.errors():
            field_path = " -> ".join(str(part) for part in err.get("loc", []))
            error_msg += f"    - {field_path}: {err.get('msg')}\n"
        print(error_msg.rstrip())
        return None


def create_product_prompt(product: Product) -> str:
    """Build an OpenAI prompt for generating a product description."""
    features_text = ", ".join(product.features) if product.features else "None listed"
    return (
        f"Create a product description for:\n"
        f"Name: {product.name}\n"
        f"Category: {product.category}\n"
        f"Price: ${product.price}\n"
        f"Features: {features_text}\n\n"
        f"Generate a compelling product description."
    )


def parse_api_response(response) -> str:
    """Extract and validate text content from an OpenAI chat completion response."""
    try:
        content = response.choices[0].message.content
        if not content or not content.strip():
            raise ValueError("API response content is empty")
        return content.strip()
    except (AttributeError, IndexError, TypeError, ValueError) as e:
        error_msg = (
            f"ERROR in parse_api_response(): {type(e).__name__}\n"
            f"  Location: Parsing OpenAI completion response object\n"
            f"  Message: {str(e)}\n"
            f"  Suggestion: Verify the API response structure and non-empty message content"
        )
        print(error_msg)
        raise


def format_output(product: Product, description: str) -> dict:
    """Format a single product's generated description into the output structure."""
    return {
        "product_id": product.id,
        "name": product.name,
        "description": description,
    }

def load_and_validate_products(json_path: str) -> List[Product]:
    """Load JSON file and return a list of valid Product instances."""
    try:
        data = load_json_file(json_path)
        raw_items = data.get("products", [])
        if not isinstance(raw_items, list):
            raise ValueError("'products' field must be a list")

        valid_products: List[Product] = []
        for item in raw_items:
            product = validate_product_data(item)
            if product is not None:
                valid_products.append(product)

        return valid_products
    except Exception as e:
        error_msg = (
            f"ERROR in load_and_validate_products(): {type(e).__name__}\n"
            f"  Location: Loading and validating products from '{json_path}'\n"
            f"  Message: {str(e)}\n"
            f"  Suggestion: Check '{json_path}' structure and product schema"
        )
        print(error_msg)
        raise

def generate_description(
    product: Product, api_client, model: str = "gpt-4o-mini"
) -> str:
    """Generate description for one product using API."""
    try:
        prompt = create_product_prompt(product)
        response = api_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
        )
        return parse_api_response(response)
    except APIError as e:
        error_msg = (
            f"ERROR in generate_description(): APIError\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Error type: {type(e).__name__}\n"
            f"  Status code: {e.status_code if hasattr(e, 'status_code') else 'N/A'}\n"
            f"  Message: {str(e)}\n"
            f"  Suggestion: Check API key, rate limits, or try again later"
        )
        print(error_msg)
        raise
    except (ConnectionError, TimeoutError) as e:
        error_msg = (
            f"ERROR in generate_description(): {type(e).__name__}\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Message: Network/timeout error - {str(e)}\n"
            f"  Suggestion: Check internet connection or try again later"
        )
        print(error_msg)
        raise


def process_products(
    products: List[Product], api_client, model: str = "gpt-4o-mini"
) -> List[dict]:
    """Process all valid products and return formatted description records."""
    results: List[dict] = []
    for product in products:
        try:
            description = generate_description(product, api_client, model=model)
            results.append(format_output(product, description))
        except Exception as e:
            error_msg = (
                f"ERROR in process_products(): {type(e).__name__}\n"
                f"  Location: Processing product ID '{product.id}'\n"
                f"  Message: {str(e)}\n"
                f"  Suggestion: Inspect error above and skip or fix product '{product.id}'"
            )
            print(error_msg)
            continue
    return results


def save_results(results: List[dict], output_path: str = "results.json") -> None:
    """Save generated product descriptions to a JSON file."""
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
    except (OSError, TypeError) as e:
        error_msg = (
            f"ERROR in save_results(): {type(e).__name__}\n"
            f"  Location: Writing output JSON to '{output_path}'\n"
            f"  Message: {str(e)}\n"
            f"  Suggestion: Verify output path permissions and serializable data"
        )
        print(error_msg)
        raise

# Usage
if __name__ == "__main__":
    data = load_json_file("products.json")
    print("Loaded products count:", len(data.get("products", [])))

    good_product = validate_product_data({
        "id": "P999",
        "name": "Test Item",
        "category": "Test",
        "price": 19.99,
        "features": ["Feature 1"]
    })
    print("Valid product:", good_product)

    if good_product:
        prompt = create_product_prompt(good_product)
        print("Generated prompt:\n", prompt)

        # Fake OpenAI response object for isolated testing
        fake_response = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="  A crisp, reliable test description.  "
                    )
                )
            ]
        )
        parsed_text = parse_api_response(fake_response)
        print("Parsed response:", parsed_text)

        formatted = format_output(good_product, parsed_text)
        print("Formatted output:", formatted)

    bad_product = validate_product_data({
        "id": "P998",
        "name": "Bad Price Item",
        "category": "Test",
        "price": -5.0,
        "features": []
    })
    print("Invalid product result:", bad_product)

    # Test modular orchestrator end-to-end with a mock OpenAI client
    mock_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(
                                content="Generated description via modular orchestrator."
                            )
                        )
                    ]
                )
            )
        )
    )
    orchestrated_results = generate_product_descriptions(
        "products.json",
        output_file="results.json",
        client=mock_client,
    )
    print("Orchestrated results count:", len(orchestrated_results))

    # Checkpoint test 1: Missing JSON file
    try:
        load_json_file("non_existent_products.json")
    except FileNotFoundError:
        pass

    # Checkpoint test 2: Simulated network timeout in generate_description
    timeout_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: (_ for _ in ()).throw(
                    TimeoutError("Connection timed out after 10s")
                )
            )
        )
    )
    sample_product = Product(
        id="P777",
        name="Timeout Test Item",
        category="Test",
        price=29.99,
        features=["Feature A"],
    )
    try:
        generate_description(sample_product, timeout_client)
    except TimeoutError:
        pass

    # Test JSONDecodeError in load_json_file
    broken_json_path = "broken_products_temp.json"
    with open(broken_json_path, "w", encoding="utf-8") as f:
        f.write('{"products": [invalid_json_here]}')
    try:
        load_json_file(broken_json_path)
    except json.JSONDecodeError:
        pass
    finally:
        if os.path.exists(broken_json_path):
            os.remove(broken_json_path)

    # Test APIError in generate_description
    class _DummyRequest:
        def __init__(self):
            self.method = "POST"
            self.url = "https://api.openai.com/v1/chat/completions"
            self.headers = {}

    try:
        api_err = APIError(
            message="Rate limit exceeded",
            request=_DummyRequest(),
            body={
                "error": {
                    "message": "Rate limit exceeded",
                    "type": "rate_limit_error",
                }
            },
        )
        try:
            setattr(api_err, "status_code", 429)
        except Exception:
            pass
    except (TypeError, AttributeError):
        api_err = APIError("Rate limit exceeded", None)

    api_error_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: (_ for _ in ()).throw(api_err)
            )
        )
    )
    api_test_product = Product(
        id="P778",
        name="API Error Test Item",
        category="Test",
        price=49.99,
        features=["Feature B"],
    )
    try:
        generate_description(api_test_product, api_error_client)
    except APIError:
        pass