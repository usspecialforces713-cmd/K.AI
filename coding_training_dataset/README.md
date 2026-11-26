# Coding Model Training Dataset — Starter Pack

This dataset is designed for a raw text/code completion model.

Folders:
- 01_html: HTML structure and semantics
- 02_css: CSS syntax and styling
- 03_javascript: JavaScript syntax and browser logic
- 04_php: PHP syntax, sessions, PDO examples
- 05_python: Python syntax and functions
- 06_sql: SQL schema and queries
- 07_grammar: explicit grammar/rule examples in JSONL
- 08_completion_pairs: prompt -> completion examples
- 09_bug_fixing: broken code -> fixed code
- 10_explanations: code -> explanation
- 11_mixed_projects: small multi-file projects

Important:
1. Do not train only on grammar descriptions. Real code should dominate.
2. Keep a consistent tokenizer between training and inference.
3. Keep validation/test examples separate from training data in a real experiment.
4. For a next-token completion model, completion pairs and ordinary source code are especially useful.
5. This is a starter dataset, not a substitute for a large licensed code corpus.
6. Review licensing before adding external source-code datasets.

Suggested first experiment:
- Train on 01–06 plus 08.
- Add 07, 09 and 10 after the basic syntax starts improving.
- Keep a small fixed evaluation set that the model never sees during training.
