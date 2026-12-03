import base64
import io
import json
import os
import time
from pathlib import Path
from typing import Any, Optional

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image
from pydantic import BaseModel, Field, ValidationError, field_validator

PROJECT_DIR = Path.cwd()
DEFAULT_DATASET_PATH = (
    PROJECT_DIR / "data" / "train-00000-of-00002-6cff4c59f91661c3.parquet"
)
DEFAULT_OUTPUT_FILE = PROJECT_DIR / "outputs" / "refactored_product_listings.json"
DEFAULT_MODEL = "gpt-4.1-mini"
DEFAULT_BATCH_SIZE = 3


class ProductRequest(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    price: float = Field(gt=0)
    category: str = Field(min_length=1, max_length=100)
    additional_info: Optional[str] = None
    image_base64: str = Field(min_length=20)

    @field_validator("name", "category")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank.")
        return cleaned


class ProductListing(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    description: str = Field(min_length=1)
    features: list[str] = Field(min_length=1, max_length=7)
    keywords: str = Field(min_length=1)


def init_openai_client() -> OpenAI:
    load_dotenv(PROJECT_DIR / ".env")
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError(
            "ERROR in init_openai_client(): OPENAI_API_KEY not found. "
            "Fix: Add OPENAI_API_KEY=<key> to .env in the project folder."
        )
    return OpenAI(api_key=api_key)


def encode_image_to_base64(image_obj: Any, product_id: Any = "unknown") -> str:
    try:
        if isinstance(image_obj, dict):
            if image_obj.get("bytes"):
                raw_bytes = image_obj["bytes"]
            elif image_obj.get("path"):
                raw_bytes = Path(image_obj["path"]).read_bytes()
            else:
                raise ValueError("Image dict missing 'bytes' and 'path'.")
        elif isinstance(image_obj, (bytes, bytearray)):
            raw_bytes = bytes(image_obj)
        else:
            raw_bytes = Path(str(image_obj)).read_bytes()

        with Image.open(io.BytesIO(raw_bytes)) as img:
            buffer = io.BytesIO()
            img.save(buffer, format="JPEG")
            return base64.b64encode(buffer.getvalue()).decode("utf-8")
    except Exception as exc:
        raise RuntimeError(
            f"ERROR in encode_image_to_base64() [product_id={product_id}]: {exc}. "
            "Fix: Verify the 'image' column contains valid image bytes or a valid path."
        ) from exc


def strip_markdown_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def create_product_prompt(request: ProductRequest) -> str:
    return (
        "You are an expert e-commerce copywriter.\n\n"
        f"Product name: {request.name}\n"
        f"Price: ${request.price:.2f}\n"
        f"Category: {request.category}\n"
        f"Additional information: {request.additional_info or 'N/A'}\n\n"
        "Analyze the attached image and return only valid JSON with these keys:\n"
        "{\n"
        '    "title": "SEO-friendly title with a maximum of 50 characters",\n'
        '    "description": "Persuasive product description of 100 to 150 words",\n'
        '    "features": ["Feature 1", "Feature 2", "Feature 3", "Feature 4", "Feature 5"],\n'
        '    "keywords": "10 to 15 comma-separated SEO keywords"\n'
        "}\n\n"
        "Only mention details visible in the image or provided metadata."
    )


def parse_and_validate_listing(raw_text: str, product_id: Any) -> ProductListing:
    cleaned = strip_markdown_fences(raw_text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"ERROR in parse_and_validate_listing() [product_id={product_id}]: "
            f"Invalid JSON ({exc}). "
            "Fix: Ensure the model returns valid JSON without extra text."
        ) from exc

    try:
        return ProductListing.model_validate(parsed)
    except ValidationError as exc:
        raise ValueError(
            f"ERROR in parse_and_validate_listing() [product_id={product_id}]: "
            f"Pydantic validation failed ({exc}). "
            "Fix: Check title length (<= 60 chars), feature count, and required fields."
        ) from exc


def load_products_dataframe(dataset_path: Path = DEFAULT_DATASET_PATH) -> pd.DataFrame:
    if not dataset_path.exists():
        raise FileNotFoundError(
            f"ERROR in load_products_dataframe(): Dataset not found at '{dataset_path}'. "
            "Fix: Verify the Parquet path exists in your data/ folder."
        )
    try:
        return pd.read_parquet(dataset_path)
    except Exception as exc:
        raise RuntimeError(
            f"ERROR in load_products_dataframe() [path={dataset_path}]: {exc}. "
            "Fix: Confirm 'pyarrow' is installed and the file is a valid Parquet file."
        ) from exc


def build_product_request(row: pd.Series, default_price: float = 79.99) -> ProductRequest:
    product_id = row.get("id", "unknown")
    encoded_image = encode_image_to_base64(row.get("image"), product_id=product_id)
    payload = {
        "name": str(row.get("productDisplayName", "")),
        "price": default_price,
        "category": str(row.get("masterCategory", "")),
        "additional_info": (
            f"Subcategory: {row.get('subCategory', 'N/A')}; "
            f"Article type: {row.get('articleType', 'N/A')}; "
            f"Colour: {row.get('baseColour', 'N/A')}; "
            f"Usage: {row.get('usage', 'N/A')}"
        ),
        "image_base64": encoded_image,
    }
    try:
        return ProductRequest.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(
            f"ERROR in build_product_request() [product_id={product_id}]: {exc}. "
            "Fix: Check product metadata and price before calling the API."
        ) from exc


def generate_listing_for_product(
    client: OpenAI,
    row: pd.Series,
    model_name: str = DEFAULT_MODEL,
    max_retries: int = 2,
) -> dict[str, Any]:
    product_id = row.get("id", "unknown")
    request = build_product_request(row)
    prompt = create_product_prompt(request)
    image_url = f"data:image/jpeg;base64,{request.image_base64}"

    for attempt in range(max_retries + 1):
        try:
            response = client.responses.create(
                model=model_name,
                input=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "input_text", "text": prompt},
                            {"type": "input_image", "image_url": image_url},
                        ],
                    }
                ],
            )
            validated = parse_and_validate_listing(response.output_text, product_id)
            return validated.model_dump()
        except Exception as exc:
            if attempt < max_retries:
                time.sleep(2**attempt)
            else:
                raise RuntimeError(
                    f"ERROR in generate_listing_for_product() [product_id={product_id}, "
                    f"attempt={attempt + 1}]: {exc}. "
                    "Fix: Check OPENAI_API_KEY, network connection, or product input data."
                ) from exc

    raise RuntimeError(f"ERROR in generate_listing_for_product() [product_id={product_id}].")


def process_product_batch(
    client: OpenAI,
    df: pd.DataFrame,
    batch_size: int = DEFAULT_BATCH_SIZE,
    model_name: str = DEFAULT_MODEL,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    subset = df.head(batch_size)

    for idx, (_, row) in enumerate(subset.iterrows(), start=1):
        name = row.get("productDisplayName", "Unnamed")
        print(f"Processing product {idx}/{len(subset)}: {name}")
        record: dict[str, Any] = {
            "product_id": int(row["id"]) if pd.notna(row.get("id")) else None,
            "product_name": name,
        }
        try:
            record["listing"] = generate_listing_for_product(
                client, row, model_name=model_name
            )
            record["status"] = "success"
            print("Status: success")
        except Exception as exc:
            record["status"] = "error"
            record["error"] = str(exc)
            print(f"Status: error -> {exc}")

        results.append(record)
        time.sleep(1)

    return results


def save_results_to_json(
    results: list[dict[str, Any]], output_file: Path = DEFAULT_OUTPUT_FILE
) -> Path:
    try:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(
            json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return output_file
    except Exception as exc:
        raise RuntimeError(
            f"ERROR in save_results_to_json() [path={output_file}]: {exc}. "
            "Fix: Verify output folder permissions and serializable fields."
        ) from exc


def main(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    output_file: Path = DEFAULT_OUTPUT_FILE,
    batch_size: int = DEFAULT_BATCH_SIZE,
    model_name: str = DEFAULT_MODEL,
) -> None:
    try:
        client = init_openai_client()
        df = load_products_dataframe(dataset_path)
        results = process_product_batch(
            client, df, batch_size=batch_size, model_name=model_name
        )
        saved_path = save_results_to_json(results, output_file=output_file)
        print(f"Saved {len(results)} results to {saved_path}")
    except Exception as exc:
        print(exc)


if __name__ == "__main__":
    main()