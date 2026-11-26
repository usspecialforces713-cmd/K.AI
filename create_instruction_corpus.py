"""Build a curated instruction/code dataset that covers all six languages.

Every example uses the same prompt envelope as the dashboard and evaluator:

    # Language: Python; Request: Create a function named add ...
    def add(a, b):
        return a + b

The examples are intentionally simple and general. They teach the model to
switch language and to answer a request instead of continuing arbitrary code.
This is not a benchmark answer key: the evaluator's requests use different
wording, and the separate holdout benchmark uses different tasks entirely.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from create_instruction_dataset import format_example

PYTHON = [
    ("Create a function named add that returns the sum of two numbers.",
     "def add(a, b):\n    return a + b\n"),
    ("Write a function named subtract that returns the difference between two numbers.",
     "def subtract(a, b):\n    return a - b\n"),
    ("Create a function named multiply that returns the product of two numbers.",
     "def multiply(a, b):\n    return a * b\n"),
    ("Write a function named divide that returns a divided by b, or None when b is zero.",
     "def divide(a, b):\n    if b == 0:\n        return None\n    return a / b\n"),
    ("Create a function named greet that returns a greeting for the given name.",
     'def greet(name):\n    return f"Hello, {name}!"\n'),
    ("Write a function named average that returns the mean of a list of numbers.",
     "def average(numbers):\n    if not numbers:\n        return 0\n    return sum(numbers) / len(numbers)\n"),
    ("Create a function named max_value that returns the largest number in a list.",
     "def max_value(numbers):\n    return max(numbers)\n"),
    ("Write a function named min_value that returns the smallest number in a list.",
     "def min_value(numbers):\n    return min(numbers)\n"),
    ("Create a function named is_even that checks whether a number is even.",
     "def is_even(number):\n    return number % 2 == 0\n"),
    ("Write a function named factorial that returns the factorial of a positive integer.",
     "def factorial(number):\n    result = 1\n    for value in range(2, number + 1):\n        result *= value\n    return result\n"),
    ("Create a function named reverse_string that returns the text backwards.",
     "def reverse_string(text):\n    return text[::-1]\n"),
    ("Write a function named count_vowels that counts the vowels in a string.",
     'def count_vowels(text):\n    return sum(1 for character in text.lower() if character in "aeiou")\n'),
    ("Create a function named sum_digits that adds the digits of a number.",
     "def sum_digits(number):\n    return sum(int(digit) for digit in str(abs(number)))\n"),
    ("Write a function named length_of_list that returns how many items a list contains.",
     "def length_of_list(items):\n    return len(items)\n"),
    ("Create a function named is_palindrome that checks whether text reads the same backwards.",
     'def is_palindrome(text):\n    cleaned = text.lower().replace(" ", "")\n    return cleaned == cleaned[::-1]\n'),
    ("Write a function named clamp that keeps a value between low and high.",
     "def clamp(value, low, high):\n    return max(low, min(value, high))\n"),
]

JAVASCRIPT = [
    ("Create a function named add that returns the sum of two numbers.",
     "function add(a, b) {\n  return a + b;\n}\n"),
    ("Write a function named subtract that returns the difference between two numbers.",
     "function subtract(a, b) {\n  return a - b;\n}\n"),
    ("Create a function named multiply that returns the product of two numbers.",
     "function multiply(a, b) {\n  return a * b;\n}\n"),
    ("Write a function named divide that returns a divided by b, or null when b is zero.",
     "function divide(a, b) {\n  if (b === 0) {\n    return null;\n  }\n  return a / b;\n}\n"),
    ("Create a function named greet that returns a greeting for the given name.",
     'function greet(name) {\n  return `Hello, ${name}!`;\n}\n'),
    ("Write a function named average that returns the mean of a list of numbers.",
     "function average(numbers) {\n  if (numbers.length === 0) {\n    return 0;\n  }\n  const total = numbers.reduce((sum, value) => sum + value, 0);\n  return total / numbers.length;\n}\n"),
    ("Create a function named max_value that returns the largest number in a list.",
     "function max_value(numbers) {\n  return Math.max(...numbers);\n}\n"),
    ("Write a function named min_value that returns the smallest number in a list.",
     "function min_value(numbers) {\n  return Math.min(...numbers);\n}\n"),
    ("Create a function named is_even that checks whether a number is even.",
     "function is_even(number) {\n  return number % 2 === 0;\n}\n"),
    ("Write a function named factorial that returns the factorial of a positive integer.",
     "function factorial(number) {\n  let result = 1;\n  for (let value = 2; value <= number; value += 1) {\n    result *= value;\n  }\n  return result;\n}\n"),
    ("Create a function named reverse_string that returns the text backwards.",
     'function reverse_string(text) {\n  return text.split("").reverse().join("");\n}\n'),
    ("Write a function named count_vowels that counts the vowels in a string.",
     'function count_vowels(text) {\n  const matches = text.toLowerCase().match(/[aeiou]/g);\n  return matches ? matches.length : 0;\n}\n'),
    ("Create a function named sum_digits that adds the digits of a number.",
     'function sum_digits(number) {\n  return String(Math.abs(number))\n    .split("")\n    .reduce((sum, digit) => sum + Number(digit), 0);\n}\n'),
    ("Write a function named length_of_list that returns how many items a list contains.",
     "function length_of_list(items) {\n  return items.length;\n}\n"),
    ("Create a function named is_palindrome that checks whether text reads the same backwards.",
     'function is_palindrome(text) {\n  const cleaned = text.toLowerCase().replace(/\\s/g, "");\n  return cleaned === cleaned.split("").reverse().join("");\n}\n'),
    ("Write a function named clamp that keeps a value between low and high.",
     "function clamp(value, low, high) {\n  return Math.max(low, Math.min(value, high));\n}\n"),
]

PHP = [
    ("Create a function named add that returns the sum of two numbers.",
     "<?php\nfunction add($a, $b) {\n    return $a + $b;\n}\n"),
    ("Write a function named subtract that returns the difference between two numbers.",
     "<?php\nfunction subtract($a, $b) {\n    return $a - $b;\n}\n"),
    ("Create a function named multiply that returns the product of two numbers.",
     "<?php\nfunction multiply($a, $b) {\n    return $a * $b;\n}\n"),
    ("Write a function named divide that returns a divided by b, or null when b is zero.",
     "<?php\nfunction divide($a, $b) {\n    if ($b == 0) {\n        return null;\n    }\n    return $a / $b;\n}\n"),
    ("Create a function named greet that returns a greeting for the given name.",
     "<?php\nfunction greet($name) {\n    return \"Hello, \" . $name . \"!\";\n}\n"),
    ("Write a function named average that returns the mean of a list of numbers.",
     "<?php\nfunction average($numbers) {\n    if (count($numbers) === 0) {\n        return 0;\n    }\n    return array_sum($numbers) / count($numbers);\n}\n"),
    ("Create a function named max_value that returns the largest number in a list.",
     "<?php\nfunction max_value($numbers) {\n    return max($numbers);\n}\n"),
    ("Write a function named min_value that returns the smallest number in a list.",
     "<?php\nfunction min_value($numbers) {\n    return min($numbers);\n}\n"),
    ("Create a function named is_even that checks whether a number is even.",
     "<?php\nfunction is_even($number) {\n    return $number % 2 === 0;\n}\n"),
    ("Write a function named factorial that returns the factorial of a positive integer.",
     "<?php\nfunction factorial($number) {\n    $result = 1;\n    for ($value = 2; $value <= $number; $value++) {\n        $result *= $value;\n    }\n    return $result;\n}\n"),
    ("Create a function named reverse_string that returns the text backwards.",
     "<?php\nfunction reverse_string($text) {\n    return strrev($text);\n}\n"),
    ("Write a function named count_vowels that counts the vowels in a string.",
     "<?php\nfunction count_vowels($text) {\n    return preg_match_all('/[aeiou]/i', $text);\n}\n"),
    ("Create a function named sum_digits that adds the digits of a number.",
     "<?php\nfunction sum_digits($number) {\n    $total = 0;\n    foreach (str_split((string) abs($number)) as $digit) {\n        $total += (int) $digit;\n    }\n    return $total;\n}\n"),
    ("Write a function named length_of_list that returns how many items a list contains.",
     "<?php\nfunction length_of_list($items) {\n    return count($items);\n}\n"),
    ("Create a function named is_palindrome that checks whether text reads the same backwards.",
     "<?php\nfunction is_palindrome($text) {\n    $cleaned = strtolower(str_replace(' ', '', $text));\n    return $cleaned === strrev($cleaned);\n}\n"),
    ("Write a function named clamp that keeps a value between low and high.",
     "<?php\nfunction clamp($value, $low, $high) {\n    return max($low, min($value, $high));\n}\n"),
]

HTML = [
    ("Create a section with a main heading and a short paragraph.",
     "<section>\n  <h1>Welcome</h1>\n  <p>This is a short introduction.</p>\n</section>\n"),
    ("Create a button labeled Save changes.",
     '<button type="button">Save changes</button>\n'),
    ("Create an unordered list with two items.",
     "<ul>\n  <li>First item</li>\n  <li>Second item</li>\n</ul>\n"),
    ("Create a form with an email field and a submit button.",
     '<form>\n  <label>Email <input type="email" name="email" required></label>\n  <button type="submit">Subscribe</button>\n</form>\n'),
    ("Create an image element with a source and alternative text.",
     '<img src="team.jpg" alt="Our team">\n'),
    ("Create a navigation bar with links to Home, About, and Contact.",
     '<nav>\n  <a href="/">Home</a>\n  <a href="/about">About</a>\n  <a href="/contact">Contact</a>\n</nav>\n'),
]

CSS = [
    ("Write CSS that makes paragraph text red.",
     "p {\n  color: red;\n}\n"),
    ("Write CSS that centers the text inside a container class.",
     ".container {\n  text-align: center;\n}\n"),
    ("Write CSS that gives the header a blue background and white text.",
     ".header {\n  background-color: blue;\n  color: white;\n}\n"),
    ("Write CSS that adds 16 pixels of padding to a card class.",
     ".card {\n  padding: 16px;\n}\n"),
    ("Write CSS that styles a button with a blue background and rounded corners.",
     ".button {\n  background: #2563eb;\n  color: white;\n  border-radius: 6px;\n  padding: 10px 16px;\n}\n"),
    ("Write CSS that displays elements in a three column grid with a gap.",
     ".grid {\n  display: grid;\n  grid-template-columns: repeat(3, 1fr);\n  gap: 12px;\n}\n"),
]

SQL = [
    ("Write SQL that creates a users table with an id, a name, and an email.",
     "CREATE TABLE users (\n  id INTEGER PRIMARY KEY,\n  name TEXT NOT NULL,\n  email TEXT NOT NULL\n);\n"),
    ("Write SQL that inserts a user named Alice with her email.",
     "INSERT INTO users (name, email)\nVALUES ('Alice', 'alice@example.com');\n"),
    ("Write SQL that selects the id, name, and email from users.",
     "SELECT id, name, email\nFROM users;\n"),
    ("Write SQL that updates the email of the user with id 1.",
     "UPDATE users\nSET email = 'new@example.com'\nWHERE id = 1;\n"),
    ("Write SQL that deletes the user with id 1.",
     "DELETE FROM users\nWHERE id = 1;\n"),
    ("Write SQL that counts users grouped by role.",
     "SELECT role, COUNT(*) AS total\nFROM users\nGROUP BY role;\n"),
]

CURATED = (
    [("Python", request, code) for request, code in PYTHON]
    + [("JavaScript", request, code) for request, code in JAVASCRIPT]
    + [("PHP", request, code) for request, code in PHP]
    + [("HTML", request, code) for request, code in HTML]
    + [("CSS", request, code) for request, code in CSS]
    + [("SQL", request, code) for request, code in SQL]
)


def build_dataset(
    data_root: Path,
    *,
    name: str = "instruction-code-v2",
    seed: int = 2026,
    validation_fraction: float = 0.15,
) -> dict[str, int]:
    if not name or Path(name).name != name:
        raise ValueError("dataset name must be a simple folder name")
    if not 0 < validation_fraction < 0.5:
        raise ValueError("validation-fraction must be between 0 and 0.5")

    examples = list(CURATED)
    random.Random(seed).shuffle(examples)
    validation_count = max(1, round(len(examples) * validation_fraction))
    validation = examples[:validation_count]
    training = examples[validation_count:]

    destination = data_root / name
    destination.mkdir(parents=True, exist_ok=True)
    train_text = "".join(format_example(*example) for example in training)
    val_text = "".join(format_example(*example) for example in validation)
    (destination / "train.txt").write_text(train_text, encoding="utf-8")
    (destination / "val.txt").write_text(val_text, encoding="utf-8")

    catalog_path = data_root / "catalog.json"
    catalog = (
        json.loads(catalog_path.read_text(encoding="utf-8"))
        if catalog_path.exists()
        else {"version": 1, "datasets": {}}
    )
    datasets = catalog.setdefault("datasets", {})
    datasets[name] = {
        "source_name": "curated-instruction-examples-v2",
        "seed": seed,
        "train_bytes": len(train_text.encode()),
        "val_bytes": len(val_text.encode()),
        "train_files": len(training),
        "val_files": len(validation),
        "unique_files": len(examples),
        "validation_fraction": round(validation_count / len(examples), 3),
    }
    catalog_path.write_text(
        json.dumps(catalog, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {
        "examples": len(examples),
        "train_examples": len(training),
        "val_examples": len(validation),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--name", default="instruction-code-v2")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--validation-fraction", type=float, default=0.15)
    args = parser.parse_args()
    result = build_dataset(
        args.data_root,
        name=args.name,
        seed=args.seed,
        validation_fraction=args.validation_fraction,
    )
    print(
        f"Created {args.name}: {result['train_examples']} training and "
        f"{result['val_examples']} validation examples "
        f"({result['examples']} total)."
    )


if __name__ == "__main__":
    main()
