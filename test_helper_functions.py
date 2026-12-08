from product_generator_refactored import load_json_file


def test_load_json_file():
    """Test loading the original sample JSON file."""
    data = load_json_file("products.json")

    assert "products" in data
    assert len(data["products"]) == 3

    print("Test 1 passed: JSON file loaded successfully.")


test_load_json_file()

from product_generator_refactored import validate_product_data


def test_validate_product_data():
    """Test product data validation."""
    test_data = {
        "id": "P001",
        "name": "Wireless Bluetooth Headphones",
        "category": "Electronics",
        "price": 99.99,
        "features": ["Bluetooth 5.0", "Noise Cancelling",
                     "30hr Battery", "Comfortable Fit"]
    }

    result = validate_product_data(test_data)

    assert result is not None
    assert result.id == "P001"
    assert result.price == 99.99

    print("Test 2 passed: Product data validated successfully.")


test_validate_product_data()

from product_generator_refactored import Product, create_product_prompt


def test_create_product_prompt():
    """Test product prompt creation."""
    product = Product(
        id="P001",
        name="Wireless Bluetooth Headphones",
        category="Electronics",
        price=99.99,
        features=["Bluetooth 5.0", "Noise Cancelling",
                  "30hr Battery", "Comfortable Fit"]
    )

    prompt = create_product_prompt(product)

    assert product.name in prompt
    assert product.category in prompt
    assert str(product.price) in prompt
    assert "Bluetooth 5.0" in prompt

    print("Test 3 passed: Product prompt created successfully.")


test_create_product_prompt()

from types import SimpleNamespace
from product_generator_refactored import parse_api_response


def test_parse_api_response():
    """Test parsing an OpenAI API response."""
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content="Wireless Bluetooth Headphones"
                )
            )
        ]
    )

    description = parse_api_response(response)

    assert description == "Wireless Bluetooth Headphones"

    print("Test 4 passed: API response parsed successfully.")


test_parse_api_response()

from product_generator_refactored import format_output


def test_format_output():
    """Test formatting the final product output."""
    product = Product(
        id="P001",
        name="Wireless Bluetooth Headphones",
        category="Electronics",
        price=99.99,
        features=["Bluetooth 5.0", "Noise Cancelling",
                  "30hr Battery", "Comfortable Fit"]
    )

    description = "Wireless Bluetooth Headphones"

    result = format_output(product, description)

    assert result["product_id"] == "P001"
    assert result["name"] == "Wireless Bluetooth Headphones"
    assert result["description"] == description

    print("Test 5 passed: Output formatted successfully.")


test_format_output()