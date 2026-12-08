"""
Product listing generator - REFACTORED.

Pipeline (one job per function):
    find_images -> encode_image -> call_vision_api -> parse_listing_json
    -> validate_listing -> save_json

Rule: DO NOT FAIL SILENTLY. Every handler prints WHAT / WHERE / WHY and then
re-raises, so a problem is never swallowed.

The OpenAI call lives in ONE function (call_vision_api), at the edge. Everything
else can run and be tested without the API.
"""

import argparse
import base64
import json
import logging
import os
import re
import sys
import time
import traceback
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel, Field, ValidationError, field_validator

load_dotenv()

# ----------------------------------------------------------------------------
# Constants (no hardcoded values buried inside functions)
# ----------------------------------------------------------------------------
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")
IMAGE_FOLDER = "product_images"
MAX_RETRIES = 3
REQUEST_TIMEOUT_SECONDS = 30
MIME_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}

# ADAPT: paste the prompt from your original notebook here, and keep the JSON
# keys in sync with the Listing model below.
PROMPT = """You are writing an online-shop product listing from a product photo.
Return ONLY a JSON object with exactly these keys:
- "product_name": short product name (string)
- "description": 2-3 sentence marketing description (string)
- "category": one product category (string)
- "keywords": 5 to 8 search keywords (list of strings)
No markdown, no code fences, nothing before or after the JSON."""

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.FileHandler("product_generator.log")],
)
logger = logging.getLogger("product_generator")


# ----------------------------------------------------------------------------
# Data model (ADAPT the fields to match your original JSON output)
# ----------------------------------------------------------------------------
class Listing(BaseModel):
    product_name: str = Field(min_length=1)
    description: str = Field(min_length=10)
    category: str = Field(min_length=1)
    keywords: List[str] = Field(min_length=1)

    @field_validator("product_name", "description", "category")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value.strip()


# ----------------------------------------------------------------------------
# Error reporting helpers: ONE format for every error (WHAT / WHERE / WHY)
# ----------------------------------------------------------------------------
def format_error(func_name, error, context="", suggestion="", message=None):
    """Build the standard error message. Pure function, easy to test."""
    lines = [
        f"ERROR in {func_name}(): {type(error).__name__}",
        f"  Location: {context}" if context else "  Location: (see traceback line below)",
    ]
    frames = traceback.extract_tb(error.__traceback__)
    own = [f for f in frames if Path(f.filename).name == Path(__file__).name]
    where = (own or frames or [None])[-1]  # prefer OUR code over library code
    if where:
        lines.append(f"  Raised at: {Path(where.filename).name}, line {where.lineno}, in {where.name}()")
    lines.append(f"  Message: {message if message is not None else error}")
    lines.append(f"  Suggestion: {suggestion}")
    return "\n".join(lines)


def report_error(func_name, error, context="", suggestion="", message=None):
    """Print AND log the error, so it can never be silent."""
    text = format_error(func_name, error, context, suggestion, message)
    print(text)
    logger.error(text)


def failing_function(error):
    """Name of the last function in THIS file that the error passed through."""
    this_file = Path(__file__).name
    frames = [f for f in traceback.extract_tb(error.__traceback__) if Path(f.filename).name == this_file]
    return frames[-1].name if frames else "unknown"


# ----------------------------------------------------------------------------
# Helpers: each does ONE thing
# ----------------------------------------------------------------------------
def get_client() -> OpenAI:
    """Create the API client from OPENAI_API_KEY. Never hardcode the key."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        error = RuntimeError("OPENAI_API_KEY is not set")
        report_error(
            "get_client", error,
            context=f"environment / .env file (current directory: {os.getcwd()})",
            suggestion="Add OPENAI_API_KEY=... to your .env file and run again",
        )
        raise error
    # max_retries=0: our own wrapper below controls retries, so they are not doubled.
    return OpenAI(api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS, max_retries=0)


def find_images(folder) -> List[Path]:
    """Return the sorted list of image files in a folder."""
    folder = Path(folder)
    if not folder.is_dir():
        error = FileNotFoundError(f"folder '{folder}' does not exist")
        report_error(
            "find_images", error,
            context=f"folder '{folder}' (current directory: {os.getcwd()})",
            suggestion="Check the folder name and run the script from the project folder",
        )
        raise error
    images = sorted(p for p in folder.iterdir() if p.suffix.lower() in MIME_TYPES)
    if not images:
        error = ValueError(f"no images found in '{folder}'")
        report_error(
            "find_images", error, context=f"folder '{folder}'",
            suggestion=f"Add files with these extensions: {', '.join(MIME_TYPES)}",
        )
        raise error
    return images


def encode_image(path):
    """Read an image file and return (base64_text, mime_type)."""
    path = Path(path)
    mime_type = MIME_TYPES.get(path.suffix.lower())
    if mime_type is None:
        error = ValueError(f"unsupported image type '{path.suffix}'")
        report_error(
            "encode_image", error, context=f"file '{path}'",
            suggestion=f"Use one of: {', '.join(MIME_TYPES)}",
        )
        raise error
    try:
        data = path.read_bytes()
    except FileNotFoundError as error:
        report_error(
            "encode_image", error,
            context=f"file '{path}' not found (current directory: {os.getcwd()})",
            suggestion="Check that the file name and path are correct",
        )
        raise
    except PermissionError as error:
        report_error(
            "encode_image", error, context=f"file '{path}'",
            suggestion="Check the file permissions",
        )
        raise
    return base64.b64encode(data).decode("utf-8"), mime_type


def call_vision_api(client, prompt, encoded_image, mime_type, max_retries=MAX_RETRIES) -> str:
    """The ONLY function that talks to the API. Retries temporary problems."""
    for attempt in range(1, max_retries + 1):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url",
                         "image_url": {"url": f"data:{mime_type};base64,{encoded_image}", "detail": "low"}},
                    ],
                }],
                max_completion_tokens=800,
                response_format={"type": "json_object"},
            )
            return response.choices[0].message.content
        except AuthenticationError as error:  # wrong key: retrying cannot help
            report_error(
                "call_vision_api", error,
                context=f"model '{MODEL}', HTTP status {error.status_code}",
                suggestion="Check OPENAI_API_KEY in .env (no quotes, no spaces) or create a new key",
            )
            raise
        except (RateLimitError, APIConnectionError, APIStatusError) as error:
            status = getattr(error, "status_code", None)
            retryable = isinstance(error, (RateLimitError, APIConnectionError)) or (status or 0) >= 500
            if retryable and attempt < max_retries:
                wait = 2 ** attempt  # exponential backoff: 2s, 4s, ...
                print(f"  [retry {attempt}/{max_retries - 1}] {type(error).__name__}; waiting {wait}s ...")
                logger.warning("retry %s after %s", attempt, type(error).__name__)
                time.sleep(wait)
                continue
            report_error(
                "call_vision_api", error,
                context=f"model '{MODEL}', HTTP status {status if status else 'none (network)'}, "
                        f"attempt {attempt}/{max_retries}",
                suggestion="Network: check your internet. Status 429: wait or check rate limits. "
                           "Status 4xx: check the request. Status 5xx: try again later",
            )
            raise
    raise RuntimeError("max_retries must be at least 1")  # only reachable if max_retries < 1


def parse_listing_json(raw_text: str) -> dict:
    """Turn the model's text into a dict. Accepts JSON wrapped in code fences."""
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as error:
        near = cleaned[max(0, error.pos - 20): error.pos + 20]
        report_error(
            "parse_listing_json", error,
            context=f"model output, line {error.lineno}, column {error.colno}, near {near!r}",
            message=error.msg,
            suggestion="The model did not return valid JSON. Tighten the prompt or lower the temperature",
        )
        raise
    if not isinstance(data, dict):
        error = ValueError(f"expected a JSON object, got {type(data).__name__}")
        report_error(
            "parse_listing_json", error, context="model output",
            suggestion="The prompt must ask for ONE JSON object with the listing keys",
        )
        raise error
    return data


def validate_listing(data: dict, item_name: str = "unknown") -> Listing:
    """Check the dict against the Listing model; show WHICH fields are invalid."""
    try:
        return Listing(**data)
    except ValidationError as error:
        invalid = "\n".join(
            f"    - {'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in error.errors()
        )
        report_error(
            "validate_listing", error,
            context=f"item '{item_name}'\n  Invalid fields:\n{invalid}",
            message=f"{error.error_count()} invalid field(s)",
            suggestion="Fix the prompt or the model so these fields are returned correctly",
        )
        raise


def save_json(data, output_path) -> None:
    """Write data to a JSON file."""
    output_path = Path(output_path)
    try:
        output_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError as error:
        report_error(
            "save_json", error, context=f"file '{output_path}'",
            suggestion="Check that the folder exists and you may write there",
        )
        raise


# ----------------------------------------------------------------------------
# Modules: combine helpers, still no API details inside
# ----------------------------------------------------------------------------
def generate_listing(client, image_path) -> Listing:
    """One image in, one validated Listing out."""
    encoded_image, mime_type = encode_image(image_path)
    raw_text = call_vision_api(client, PROMPT, encoded_image, mime_type)
    data = parse_listing_json(raw_text)
    return validate_listing(data, item_name=Path(image_path).name)


def process_images(client, image_paths, delay=0.5):
    """Run every image. A bad image is recorded in `failures`; the run goes on."""
    results, failures = [], []
    for path in image_paths:
        path = Path(path)
        print(f"Processing {path.name} ...")
        try:
            listing = generate_listing(client, path)
            results.append({"image": path.name, **listing.model_dump()})
        except AuthenticationError:
            raise  # a wrong key breaks every image: stop the whole run loudly
        except Exception as error:  # already printed where it happened; record it too
            failures.append({
                "image": path.name,
                "failed_in": failing_function(error),
                "error_type": type(error).__name__,
                "message": str(error)[:300],
            })
        time.sleep(delay)
    return results, failures


# ----------------------------------------------------------------------------
# Orchestration only
# ----------------------------------------------------------------------------
def main(image_folder=IMAGE_FOLDER, limit=None) -> int:
    logger.info("Run started: folder=%s limit=%s model=%s", image_folder, limit, MODEL)
    try:
        client = get_client()
        images = find_images(image_folder)
        if limit:
            images = images[:limit]
        results, failures = process_images(client, images)
        save_json(results, "listings.json")
        save_json(failures, "failures.json")
    except Exception as error:
        print(f"\nRun aborted in {failing_function(error)}(). See the error above and product_generator.log")
        logger.error("Run aborted in %s: %s", failing_function(error), error)
        return 2
    print(f"\nDone: {len(results)} succeeded, {len(failures)} failed. Files: listings.json, failures.json")
    logger.info("Run finished: %s ok, %s failed", len(results), len(failures))
    return 0 if not failures else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate product listings from images")
    parser.add_argument("--folder", default=IMAGE_FOLDER)
    parser.add_argument("--limit", type=int, default=None, help="only process the first N images")
    args = parser.parse_args()
    sys.exit(main(args.folder, args.limit))
