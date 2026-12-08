from unittest.mock import Mock
from openai import APIError, APIConnectionError
import httpx
from refactored import Product, generate_description

product = Product(
    id="P008",
    name="Test Product",
    category="Electronics",
    price=19.99
)

client = Mock()
request = httpx.Request("POST", "https://api.openai.com")

# Test API error
client.chat.completions.create.side_effect = APIError(
    "Simulated API failure",
    request=request,
    body=None
)

try:
    generate_description(product, client)
except APIError:
    print("API error test: PASSED")

# Test network error
client.chat.completions.create.side_effect = APIConnectionError(
    request=request
)

try:
    generate_description(product, client)
except APIConnectionError:
    print("Network error test: PASSED")