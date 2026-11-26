"""Create a small, versioned instruction/code dataset for K.AI.

The examples deliberately use the same prompt envelope as the local dashboard.
They are training examples, not benchmark answers: their requests and code differ
from the evaluator's test prompts so the benchmark remains a useful signal.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path


EXAMPLES = [
    ("Python", "Create a function named multiply that returns the product of two values.", "def multiply(left, right):\n    return left * right\n"),
    ("Python", "Write a function named clamp that keeps a number between low and high.", "def clamp(value, low, high):\n    return max(low, min(value, high))\n"),
    ("Python", "Create a function named title_case that formats words with title casing.", "def title_case(text):\n    return text.title()\n"),
    ("Python", "Write a function named has_items that returns whether a collection has entries.", "def has_items(items):\n    return len(items) > 0\n"),
    ("JavaScript", "Create a function named square that returns the square of a number.", "function square(value) {\n  return value * value;\n}\n"),
    ("JavaScript", "Write a function named firstItem that returns the first array element or null.", "function firstItem(items) {\n  return items.length ? items[0] : null;\n}\n"),
    ("JavaScript", "Create a function named formatName that trims a name and converts it to upper case.", "function formatName(name) {\n  return name.trim().toUpperCase();\n}\n"),
    ("PHP", "Create a PHP function named isPositive that checks whether a number is greater than zero.", "<?php\nfunction isPositive($value) {\n    return $value > 0;\n}\n"),
    ("PHP", "Write a PHP function named fullName that joins a first name and last name.", "<?php\nfunction fullName($first, $last) {\n    return trim($first . ' ' . $last);\n}\n"),
    ("HTML", "Create a simple contact section with a heading, an email input, and a submit button.", "<section class=\"contact\">\n  <h2>Contact us</h2>\n  <form>\n    <label>Email <input type=\"email\" name=\"email\" required></label>\n    <button type=\"submit\">Send</button>\n  </form>\n</section>\n"),
    ("HTML", "Create an accessible navigation menu with links to Home, Projects, and Contact.", "<nav aria-label=\"Main navigation\">\n  <ul>\n    <li><a href=\"/\">Home</a></li>\n    <li><a href=\"/projects\">Projects</a></li>\n    <li><a href=\"/contact\">Contact</a></li>\n  </ul>\n</nav>\n"),
    ("CSS", "Write CSS that gives a panel rounded corners, white background, and a soft shadow.", ".panel {\n  background: white;\n  border-radius: 12px;\n  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);\n}\n"),
    ("CSS", "Write CSS that displays cards in a responsive grid.", ".cards {\n  display: grid;\n  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));\n  gap: 1rem;\n}\n"),
    ("SQL", "Write a query that selects a customer's name and email from a customers table ordered by name.", "SELECT name, email\nFROM customers\nORDER BY name ASC;\n"),
    ("SQL", "Write SQL to create a products table with an integer id, a name, and a decimal price.", "CREATE TABLE products (\n  id INTEGER PRIMARY KEY,\n  name TEXT NOT NULL,\n  price DECIMAL(10, 2) NOT NULL\n);\n"),
]


def format_example(language: str, request: str, code: str) -> str:
    if language == "HTML":
        prompt = f"<!-- Language: {language}; Request: {request} -->\n"
    elif language == "CSS":
        prompt = f"/* Language: {language}; Request: {request} */\n"
    else:
        marker = "#" if language == "Python" else "--" if language == "SQL" else "//"
        prompt = f"{marker} Language: {language}; Request: {request}\n"
    return prompt + code.rstrip() + "\n\n"


def build_dataset(data_root: Path, *, name: str = "instruction-code-v1", seed: int = 1337) -> dict[str, int]:
    if not name or Path(name).name != name:
        raise ValueError("dataset name must be a simple folder name")
    examples = list(EXAMPLES)
    random.Random(seed).shuffle(examples)
    validation_count = max(1, round(len(examples) * 0.2))
    validation = examples[:validation_count]
    training = examples[validation_count:]
    destination = data_root / name
    destination.mkdir(parents=True, exist_ok=True)
    train_text = "".join(format_example(*example) for example in training)
    val_text = "".join(format_example(*example) for example in validation)
    (destination / "train.txt").write_text(train_text, encoding="utf-8")
    (destination / "val.txt").write_text(val_text, encoding="utf-8")

    catalog_path = data_root / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {"version": 1, "datasets": {}}
    datasets = catalog.setdefault("datasets", {})
    datasets[name] = {
        "source_name": "curated-instruction-examples",
        "seed": seed,
        "train_bytes": len(train_text.encode()),
        "val_bytes": len(val_text.encode()),
        "train_files": len(training),
        "val_files": len(validation),
        "unique_files": len(examples),
        "validation_fraction": round(validation_count / len(examples), 3),
    }
    catalog_path.write_text(json.dumps(catalog, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"examples": len(examples), "train_examples": len(training), "val_examples": len(validation)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--name", default="instruction-code-v1")
    parser.add_argument("--seed", type=int, default=1337)
    args = parser.parse_args()
    result = build_dataset(args.data_root, name=args.name, seed=args.seed)
    print(f"Created {args.name}: {result['train_examples']} training and {result['val_examples']} validation examples.")


if __name__ == "__main__":
    main()
