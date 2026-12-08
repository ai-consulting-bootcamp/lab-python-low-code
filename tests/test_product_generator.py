
import pytest

import product_generator_refactored as generator


def test_create_product_listing_prompt():
    prompt = generator.create_product_listing_prompt(
        product_name="Titan Women Silver Watch",
        price=49.99,
        category="Watches",
        additional_info="Silver, casual, women's watch"
    )

    assert "Titan Women Silver Watch" in prompt
    assert "$49.99" in prompt
    assert "Watches" in prompt
    assert "valid JSON only" in prompt


def test_parse_valid_product_listing():
    response = """
    {
        "title": "Silver Women's Watch",
        "description": "An elegant silver watch.",
        "features": [
            "Silver finish",
            "Comfortable strap"
        ],
        "keywords": "silver watch, women's watch"
    }
    """

    result = generator.parse_product_listing_response(response)

    assert result["title"] == "Silver Women's Watch"
    assert isinstance(result["features"], list)
    assert len(result["features"]) == 2


def test_parse_invalid_json():
    response = '{"title": "Silver Watch", "description": '

    with pytest.raises(ValueError):
        generator.parse_product_listing_response(response)


def test_parse_invalid_product_fields():
    response = """
    {
        "title": "",
        "description": "An elegant silver watch.",
        "features": ["Silver finish"],
        "keywords": "silver watch"
    }
    """

    with pytest.raises(Exception) as error:
        generator.parse_product_listing_response(response)

    assert "title" in str(error.value)

def test_encode_missing_image_file(tmp_path):
    missing_image = tmp_path / "missing_image.jpg"

    with pytest.raises(FileNotFoundError):
        generator.encode_image_to_base64(missing_image)


def test_save_product_listing(tmp_path, monkeypatch):
    monkeypatch.setattr(generator, "BASE_DIR", tmp_path)

    listing = {
        "title": "Test Silver Watch",
        "description": "A test product description.",
        "features": ["Silver finish"],
        "keywords": "silver watch"
    }

    output_path = generator.save_product_listing(
        listing,
        product_id=999999
    )

    assert output_path.exists()

    saved_data = output_path.read_text(encoding="utf-8")
    assert "Test Silver Watch" in saved_data

import httpx


class FakeResponses:
    def __init__(self, error):
        self.error = error

    def create(self, **kwargs):
        raise self.error


class FakeClient:
    def __init__(self, error):
        self.responses = FakeResponses(error)


def test_openai_api_error():
    error = generator.APIError(
        "Simulated API error",
        request=httpx.Request("POST", "https://example.com"),
        body=None
    )

    client = FakeClient(error)

    with pytest.raises(generator.APIError):
        generator.call_openai_for_listing(
            client,
            "Test prompt",
            "fake-image-data"
        )


def test_openai_timeout_error():
    error = generator.APITimeoutError(
        request=httpx.Request("POST", "https://example.com")
    )

    client = FakeClient(error)

    with pytest.raises(generator.APITimeoutError):
        generator.call_openai_for_listing(
            client,
            "Test prompt",
            "fake-image-data"
        )
def test_openai_connection_error():
    error = generator.APIConnectionError(
        message="Simulated connection error",
        request=httpx.Request("POST", "https://example.com")
    )
    client = FakeClient(error)

    with pytest.raises(generator.APIConnectionError):
        generator.call_openai_for_listing(
            client,
            "Test prompt",
            "fake-image-data"
        )

def test_generate_product_listing_end_to_end(tmp_path, monkeypatch):
    import json
    from PIL import Image

    # Create a temporary folder for the synthetic product image.
    images_dir = tmp_path / "product_images"
    images_dir.mkdir()

    # Redirect generated JSON output to pytest's temporary folder.
    monkeypatch.setattr(generator, "BASE_DIR", tmp_path)

    # Create a synthetic image (not an actual product photograph).
    test_image = Image.new("RGB", (100, 100), color="silver")

    # Mock the OpenAI response with valid listing JSON.
    mocked_response = json.dumps({
        "title": "Test Silver Watch",
        "description": "A stylish silver watch for everyday use.",
        "features": [
            "Silver finish",
            "Comfortable design",
            "Suitable for casual occasions"
        ],
        "keywords": "silver watch, casual watch, accessory"
    })

    def fake_openai_call(client, prompt, encoded_image):
        assert "Test Silver Watch" in prompt
        assert encoded_image
        return mocked_response

    monkeypatch.setattr(
        generator,
        "call_openai_for_listing",
        fake_openai_call
    )

    # Supply all fields expected by generate_product_listing().
    product = {
        "id": 12345,
        "productDisplayName": "Test Silver Watch",
        "articleType": "Watches",
        "baseColour": "Silver",
        "gender": "Women",
        "usage": "Casual",
        "season": "Winter",
        "masterCategory": "Accessories",
        "image": test_image
    }

    # Run the complete workflow.
    output_path = generator.generate_product_listing(
        product=product,
        client=None,
        images_dir=images_dir
    )

    # Verify the image and JSON output were created.
    assert (images_dir / "12345.jpg").exists()
    assert output_path.exists()
    assert output_path == tmp_path / "product_listing_12345.json"

    # Verify the saved JSON contains the expected listing.
    with open(output_path, "r", encoding="utf-8") as file:
        saved_listing = json.load(file)

    assert saved_listing["title"] == "Test Silver Watch"
    assert len(saved_listing["features"]) == 3

def test_save_product_listing_does_not_overwrite_existing_file(
    tmp_path,
    monkeypatch
):
    monkeypatch.setattr(generator, "BASE_DIR", tmp_path)

    existing_file = tmp_path / "product_listing_12345.json"
    original_content = '{"title": "Original listing"}'

    existing_file.write_text(original_content, encoding="utf-8")

    new_listing = {
        "title": "Replacement listing",
        "description": "This should not overwrite the original.",
        "features": ["Test feature"],
        "keywords": "test"
    }

    with pytest.raises(FileExistsError):
        generator.save_product_listing(new_listing, 12345)

    # Confirm the original file remains unchanged.
    assert existing_file.read_text(encoding="utf-8") == original_content
