import nbformat
import tempfile
from pathlib import Path
import pandas as pd


NOTEBOOK_PATH = Path("product_generator_refactored.ipynb")
namespace = {}
nb = nbformat.read(NOTEBOOK_PATH, as_version=4)


def execute_cell(cell_id):
    cell = next(cell for cell in nb.cells if cell.get("id") == cell_id)
    exec("".join(cell.source), namespace)


execute_cell("b082ea0c")

# Execute dataset helper definitions without loading the remote dataset.
dataset_cell = next(cell for cell in nb.cells if cell.get("id") == "72b8ce78")
dataset_source = "".join(dataset_cell.source)
dataset_definitions = dataset_source.split("# Load products once; later cells operate on this normalized dataframe.", 1)[0]
exec(dataset_definitions, namespace)

execute_cell("c1d3966e")
execute_cell("a527de65")

persistence_cell = next(cell for cell in nb.cells if cell.get("id") == "c8890f0f")
persistence_source = "".join(persistence_cell.source)
persistence_definitions = persistence_source.split(
    "# Save and reload successful results; preserve any existing file when the batch has no successes.",
    1,
)[0]
exec(persistence_definitions, namespace)


def check(name, function):
    try:
        function()
    except Exception as exc:
        print(f"PASS {name}: {type(exc).__name__}: {exc}")
    else:
        raise AssertionError(f"FAIL {name}: expected an exception")


def malformed_model_json():
    namespace["parse_listing"]("{not json")


check("malformed model JSON", malformed_model_json)


def invalid_listing_fields():
    namespace["parse_listing"](
        '{"title":"Shirt","description":"Too short","features":[],"keywords":"shirt"}'
    )


check("invalid listing fields", invalid_listing_fields)


def remote_schema_mismatch():
    namespace["_normalize_dataset"](pd.DataFrame([{"unexpected": "value"}]))


check("remote schema mismatch", remote_schema_mismatch)


def missing_fallback_image():
    namespace["_load_fallback_image"]("images/does-not-exist.jpg")


check("missing fallback image", missing_fallback_image)


def malformed_saved_file():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "bad.json"
        path.write_text("{not json", encoding="utf-8")
        namespace["load_results"](path)


check("malformed saved result file", malformed_saved_file)


def empty_save():
    namespace["save_results"]([], "unused.json")


check("empty batch persistence guard", empty_save)
