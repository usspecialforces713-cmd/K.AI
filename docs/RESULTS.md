# Results: balanced corpus and instruction tuning

All scores come from the repository's own evaluator on CPU. "Main" is
`benchmarks/code_generation.json` (60 tasks, the prompts used during
development). "Holdout" is `benchmarks/holdout_v1.json` (18 tasks whose
requests never appear in the training corpus). A task passes only when its
generated code is syntactically valid, uses the requested language, and passes
the behavioral checks.

## Summary

| Checkpoint | Corpus | Main score | Main passed | Holdout score | Holdout passed |
| --- | --- | ---: | ---: | ---: | ---: |
| `recommended-cpu-v2` (old best) | mixed Unity-heavy | 23.50 | 0/60 | not run | — |
| `kai-balanced-v1` | balanced, no instructions | 22.20 | 0/60 | 19.45 | 0/18 |
| `kai-instruct-v1` | instruction-only fine-tune | 15.07 | 0/60 | 12.96 | 0/18 |

The balanced corpus fixed the language collapse in the aggregate statistics
(Python rose from roughly 8% to 16% on the main benchmark, and the share of
C#/PHP output fell), but **no from-scratch checkpoint passes a single task**.
Instruction tuning on 56 examples lowered the validation loss to 0.5956 while
making generated code worse, because the model memorized the tiny training set
instead of learning to follow new requests.

## What the model actually generates

Prompt: `# Language: Python; Request: Create a function that adds two numbers.`

`kai-balanced-v1`:

```text
inch.
def indin(in(streme):
     preser = parser.pardd_dirss()
      ef nummports.reargser_ort.sparsse_argumentath(
```

`kai-instruct-v1`:

```text
function multiply(numbers) {
  return mber = b;
}

# Language: Python; Request: Create a function named max_value that returns the manwith a def a vin lue
f greet(name) {
    return $nis + b
}
```

Both outputs are byte soup. The instruction-tuned model repeats fragments of its
training envelope and still switches to JavaScript and PHP.

## Benchmark caveat

Twenty-one of the sixty main tasks require an exact identifier (for example
`length_of_list`, `filterEvenNumbers`, or `toUpperCaseText`) that the request
never mentions. A correct solution using another name still fails. The
pretrained evaluator therefore passes each case's required names as part of the
specification; the from-scratch evaluator does not. Pretrained and from-scratch
scores are not directly comparable.

## Why more training will not fix this

- The model has about **0.85M parameters**, a **128-byte context**, and a
  **byte-level vocabulary**. It has no tokenizer and no pretrained knowledge.
- The balanced corpus is only ~0.9 MB. That is enough to demonstrate the
  pipeline, not enough to learn six languages and instruction following.
- Validation loss is not a quality signal here. The instruction-tuned run has
  the lowest validation loss (0.5956) and the worst benchmark score (15.07).

The from-scratch model is therefore kept as an **educational baseline**: it
shows how corpus composition, held-out evaluation, and validation loss behave
in a tiny model. It is not the answer engine.

## The answer engine

Correct code comes from the pretrained path (`finetune.py` /
`generate_adapter.py`, Qwen2.5-Coder). A 0.5B-parameter pretrained model already
contains the language knowledge that the 0.85M-parameter model would need
hundreds of gigabytes of text to approximate. Use the LoRA workflow in the
README when you need answers; use the from-scratch checkpoints only to study
training behavior.

## Reproducing

```powershell
python create_instruction_corpus.py
python build_balanced_corpus.py

python train.py --train-file data\kai-balanced-v1\train.txt `
  --val-file data\kai-balanced-v1\val.txt `
  --output checkpoints\kai-balanced-v1 --steps 2000 --context-size 128 `
  --embedding-size 128 --num-layers 4 --batch-size 16

python train.py --train-file data\instruction-code-v2\train.txt `
  --val-file data\instruction-code-v2\val.txt `
  --output checkpoints\kai-instruct-v1 --steps 600 --context-size 128 `
  --embedding-size 128 --num-layers 4 --batch-size 16 `
  --resume-from checkpoints\kai-balanced-v1\best.pt

python -m evaluator run --checkpoint kai-balanced-v1
python -m evaluator run --checkpoint kai-balanced-v1 --benchmark benchmarks\holdout_v1.json
python -m evaluator run --checkpoint kai-instruct-v1
python -m evaluator run --checkpoint kai-instruct-v1 --benchmark benchmarks\holdout_v1.json
```
