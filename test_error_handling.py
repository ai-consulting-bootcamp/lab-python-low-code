import httpx
from unittest.mock import Mock
from openai import APIError
from product_generator_refactored import Product, generate_description


def test_api_error():
    """Test OpenAI API error handling."""
    product = Product(
        id="P001",
        name="Wireless Bluetooth Headphones",
        category="Electronics",
        price=99.99,
        features=["Bluetooth 5.0", "Noise Cancelling"]
    )

    api_client = Mock()

    api_client.chat.completions.create.side_effect = APIError(
        "Simulated API error",
        request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions"),
        body=None
    )

    try:
        generate_description(product, api_client)

    except APIError:
        print("Test 5 passed: API error handled successfully.")

    else:
        raise AssertionError("Expected APIError was not raised.")


test_api_error()
from openai import APIConnectionError, APITimeoutError


def test_network_errors():
    """Test network connection and timeout errors."""
    product = Product(
        id="P001",
        name="Wireless Bluetooth Headphones",
        category="Electronics",
        price=99.99,
        features=["Bluetooth 5.0", "Noise Cancelling"]
    )

    request = httpx.Request(
        "POST",
        "https://api.openai.com/v1/chat/completions"
    )

    network_errors = [
        APIConnectionError(request=request),
        APITimeoutError(request=request)
    ]

    for error in network_errors:
        api_client = Mock()
        api_client.chat.completions.create.side_effect = error

        try:
            generate_description(product, api_client)

        except (APIConnectionError, APITimeoutError):
            print(f"Passed: {type(error).__name__} handled successfully.")

        else:
            raise AssertionError("Expected network error was not raised.")

    print("Test 6 passed: Network errors handled successfully.")


test_network_errors()