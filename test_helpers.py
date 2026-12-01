import json
from pydantic import BaseModel, validator

class ProductRequest(BaseModel):
    name: str
    category: str
    price: float | None = None

    @validator("name", "category")
    def must_have_text(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @validator("price")
    def price_must_be_positive(cls, value):
        if value is not None and value <= 0:
            raise ValueError("Price must be positive")
        return value

def create_product_prompt(product):
    """Create a prompt from validated product data."""
    product_details = json.dumps(product.model_dump(exclude_none=True))

    return f"""Write a product listing using these product details:
{product_details}

Use only the supplied details for factual claims.
Return a JSON object with title, description, category, features, and keywords.
Use a list of strings for features and a comma-separated string for keywords.
"""


# Test Helper 3
test_product = ProductRequest(
    name="Navy Blue Shirt",
    category="Apparel",
    price=29.99
)

print(create_product_prompt(test_product))