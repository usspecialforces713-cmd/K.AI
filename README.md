# Local coding model: first training milestone

This project trains a small GPT-style language model **from random
initialization** and runs it locally. It is a learning prototype, not a
Codex-level assistant. The model is byte-level, so it can represent code in
many languages, and the current pipeline covers Python, JavaScript, PHP, HTML,
CSS, and SQL.

## Why the first model answered in the wrong language

The original corpus (`data\train.txt`) was 140.6 MB, but **127.5 MB (90.7%)**
came from one Unity/C++ project. In the first 5 MB alone, `using UnityEngine`
appeared 429 times, `namespace` 921 times, and `#include` 955 times, while
`def` appeared only 239 times. The model learned to continue C# even when the
prompt said `# Language: Python`.

The instruction envelope used by the dashboard and evaluator appeared only
twice in the entire corpus, and the model has roughly **0.85M parameters with
a 128-byte context**. More training steps cannot fix a data mismatch that
large: the best old checkpoint reached step 45,000 and still scored 0/60 on the
benchmark, with 31 of 60 outputs in the wrong language.

The repository now ships a balanced pipeline:

```powershell
python create_instruction_corpus.py
python build_balanced_corpus.py
```

`build_balanced_corpus.py` excludes the Unity dump, removes near-duplicate
generated code, drops mostly non-ASCII blocks, keeps `planning-app` fully held
out, and mixes `instruction-code-v2` into training several times. It writes
`data\kai-balanced-v1\` with about 0.9 MB of training text, 36 KB of
validation text, and a 48 KB held-out project test file.

Clean data fixes the language collapse, but a 0.85M-parameter byte model still
cannot reliably answer free-form requests. Use the LoRA path below when you
need correct code, and treat the from-scratch model as the learning baseline.

Measured results are in [`docs/RESULTS.md`](docs/RESULTS.md). In short: the
balanced checkpoint scored 22.20/100 on the main benchmark and 19.45/100 on the
unseen holdout, and a further instruction-tuned checkpoint scored 15.07 and
12.96. None of them passed a single task. Instruction tuning lowered validation
loss to 0.5956 while making the output worse, because the model memorized 56
examples. More steps on this architecture will not produce a usable assistant.

The pretrained `Qwen/Qwen2.5-Coder-0.5B-Instruct` engine, which is the
recommended answer engine, scored **83.43/100 (36/60)** on the main benchmark
and **85.19/100 (12/18)** on the holdout. After fixing PHP language detection
and the PHP runtime lookup, the PHP subset rose from 51.12% to **86.67%**
(7/10).

## Quick start: the pretrained engine (recommended)

The dashboard and the evaluator can call a pretrained coding model directly.
Install the optional dependencies and start the dashboard:

```powershell
python -m pip install -r requirements-finetune.txt
python web_app.py
```

Then choose **qwen-coder (préentraîné)** in the checkpoint list. The first run
downloads `Qwen/Qwen2.5-Coder-0.5B-Instruct` (about 1 GB) and caches it locally.
On CPU an answer takes a few seconds to a minute.

Evaluate the same engine from the command line:

```powershell
python -m evaluator run --checkpoint qwen-coder --engine pretrained
python -m evaluator run --checkpoint qwen-coder --engine pretrained `
  --benchmark benchmarks\holdout_v1.json
```

The evaluator gives the pretrained engine the exact function names required by
each benchmark case. Twenty-one of the sixty main tasks require a name that the
original prompt never states, so pretrained and from-scratch scores are not
directly comparable: the pretrained run receives the full API specification.

PHP and JavaScript syntax checks use `php` and `node` from `PATH`. On Windows
the evaluator also looks for `C:\xampp\php\php.exe`, so a standard XAMPP install
is detected automatically. Set `PHP_BINARY` or `NODE_BINARY` to override it.

## Run on Kaggle

Kaggle cannot mount Google Drive, so both notebooks detect the environment
themselves:

- `ia.ipynb` trains the from-scratch baseline. Attach `kai-balanced-v1` with
  **Add Input**; the notebook reads `/kaggle/input` and writes checkpoints to
  `/kaggle/working/checkpoints`.
- `kaggle_qwen_coder.ipynb` runs the pretrained answer engine and an optional
  LoRA fine-tune. Enable **Settings -> Internet** so the model can download
  from Hugging Face.

Create the Kaggle dataset from the balanced corpus:

```powershell
Compress-Archive -Path data\kai-balanced-v1\* `
  -DestinationPath kai-balanced-v1.zip -Force
```

Then in Kaggle choose **Datasets -> New Dataset**, upload `kai-balanced-v1.zip`,
set it to **Private**, and attach it to the notebook with **Add Input**. The
notebook finds `train.txt` and `val.txt` anywhere under `/kaggle/input`, and
extracts the zip automatically if you upload it as a single archive.

### If Kaggle has no internet

`Temporary failure in name resolution` means the notebook cannot reach the
network. Fix it in one of two ways:

1. Open **Settings** (right sidebar) and enable **Internet**. If the toggle is
   disabled, verify your phone number in your Kaggle account settings.
2. Attach the model without internet: choose **Add Input -> Models**, search for
   `qwen-lm/qwen2.5-coder`, attach the **0.5b-instruct** variation, and rerun the
   model-loading cell. Kaggle mounts it at
   `/kaggle/input/qwen2.5-coder/transformers/0.5b-instruct/1`, and the notebook
   loads that path directly.

## Recommended workflow

Use this order for each improvement cycle:

1. Build the curated instruction set and the balanced corpus:

   ```powershell
   python create_instruction_corpus.py
   python build_balanced_corpus.py
   ```

   This creates `data\instruction-code-v2\` and `data\kai-balanced-v1\`.
   The builder holds out `planning-app` completely and records every source,
   dropped block, and excluded dataset in
   `data\kai-balanced-v1\manifest.json`.

2. Train a checkpoint on `kai-balanced-v1`, then run **Évaluer un checkpoint**
   in the dashboard or `python -m evaluator run --checkpoint <name>`. Read
   *Priorité de la prochaine itération*: it identifies the weakest language
   and the most frequent failure mode.

3. Add new, reviewed prompt/code examples for that weak language, rebuild, and
   repeat. Do not add benchmark answers verbatim to the training corpus,
   otherwise the score stops measuring generalization.

4. Check real generalization with the held-out benchmark, whose tasks are not
   in `instruction-code-v2`:

   ```powershell
   python -m evaluator run --checkpoint <name> --benchmark benchmarks\holdout_v1.json
   ```

5. Use the Qwen LoRA workflow below when you need a model that can actually
   answer requests. The from-scratch model is the learning baseline.

## Requirements

- Python 3.10+
- PyTorch 2.1+
- A CUDA-capable NVIDIA GPU is recommended. CPU training works for experiments
  but can be very slow. No model or data is downloaded by these scripts.

Install the dependency in your chosen environment:

```powershell
python -m pip install -r requirements.txt
```

## Prepare data

The current files in `data\` may be only tiny examples for testing the training
pipeline. They are not enough to teach useful coding behavior. Build a larger
corpus from local code projects that you have permission to use:

```powershell
python prepare_data.py --source "C:\path\to\permitted\code-projects"
```

The script reads Python files locally by default and rejects files that fail
Python syntax parsing; it does not download or send data anywhere. This
Python-focused default avoids mixing unrelated language syntax into the small
prototype's corpus. Each source gets a separate folder such as
`data\naelsshinobis\train.txt` and `data\naelsshinobis\val.txt`, plus an
`data\catalog.json` summary. Use `--dataset-name` if two source folders have the
same name. Preparing the same dataset name again replaces only that dataset's
train/validation files and catalog entry; other dataset folders remain intact.
The catalog stores dataset names, counts, sizes, split fraction, and seed, but
not full source paths. It also prints an overall totals table after each run.

The script excludes common environment/build folders, skips files under 128
bytes and non-UTF-8 files, removes exact duplicates, filters generated/minified
files, and ignores files over 2 MiB by default. It then deterministically
splits whole files. For every accepted file, its complete UTF-8 byte contents
are retained, including comments, whitespace, and original line endings; blank
line separators are added between files. Both splits must exceed the trainer's
128-byte context size. It requires at least two distinct valid source files. Use
`--extensions .py,.pyi` to include Python stubs too, or explicitly select
other languages when needed. For example:

```powershell
python prepare_data.py --source "C:\path\to\permitted\code-projects" `
  --dataset-name my-project `
  --extensions .py,.pyi `
  --validation-fraction 0.1 --min-file-bytes 128 --seed 1337
```

The preparation command is not scheduled and does not automatically resume an
interrupted run; run it again to rebuild that named dataset deterministically.

### Combine project datasets for training and project-held-out testing

To train on selected cataloged projects while reserving one or more entire
projects for a final test set, build a combined corpus:

```powershell
python combine_data.py --datasets kai-python `
  --holdout-datasets naelsshinobis-python `
  --output-dir data\combined-python-v1
```

This writes `train.txt` and `val.txt` from the training projects, plus
`test.txt` containing both stored splits from the held-out projects. Keep the
held-out test file out of training and use it only for a final evaluation.
The local dashboard's “Build combined data” section also lets you mark each
project as Train or Test; selecting one role unselects the other.
If `--datasets` is omitted, every cataloged project except those listed in
`--holdout-datasets` is selected for training. Without a held-out project, the
usual default is every cataloged dataset:

```powershell
python combine_data.py
```

Then train using the training and validation files and save a separate
checkpoint:

```powershell
python train.py --train-file data\combined\train.txt `
  --val-file data\combined\val.txt --output checkpoints\combined-v1
```

Combining data does not train or update model weights. Review the licenses and
contents of every selected dataset before combining them. Corpus preparation
and combination retain the complete byte contents of accepted source files;
the combiner adds separators between source datasets.

### Rebuild the balanced corpus (recommended)

The original `data\train.txt` mixed every cataloged project, and one 127 MB
Unity/C++ folder drowned out the six target languages. The balanced builder
replaces that file with a deduplicated, instruction-aware corpus:

```powershell
python create_instruction_corpus.py
python build_balanced_corpus.py
```

`create_instruction_corpus.py` writes 66 reviewed prompt/code examples to
`data\instruction-code-v2\` (56 train, 10 validation). Every example uses the
same `# Language: ...; Request: ...` envelope as the dashboard.

`build_balanced_corpus.py`:

- reads `my-python-project`, `kai-python`, `nlium-website-source`, and
  `coding data set`;
- excludes the Unity dump, the aggregate that contains the holdout, and the
  duplicate datasets with inverted splits (all listed in the manifest);
- removes exact and digit-normalized duplicates, which collapses the 500
  generated `calculate_N` copies;
- drops blocks that are more than 10% non-ASCII (translation tables);
- keeps `planning-app` entirely out of training and validation;
- mixes the instruction set into training four times;
- writes `train.txt`, `val.txt`, `test.txt`, and `manifest.json` under
  `data\kai-balanced-v1\`.

The resulting corpus is small but balanced. It teaches the prototype the
prompt envelope and the target languages; it is not a substitute for a large
licensed code corpus.

## Local browser dashboard

Start the local interface from PowerShell:

```powershell
python web_app.py
```

Open `http://127.0.0.1:8000` in your browser. The dashboard can add a local
source folder to the dataset catalog, show saved projects and corpus sizes,
combine selected datasets, start a fresh training run, and generate text from
an existing checkpoint. It binds only to `127.0.0.1`; it is not a public web
server. Data and checkpoints persist on disk after closing the browser or
stopping the server.

The catalog is a JSON index, not a database containing learned model weights.
The source texts and combined corpora are the saved training data. The dashboard
can generate with a from-scratch checkpoint or with the pretrained `qwen-coder`
engine. Training and generated code are untrusted, and generated code is
displayed as text rather than executed.

## Fine-tune a pretrained coding model in Colab or Kaggle

The from-scratch byte-level model is kept as an educational baseline. For a
more capable starting point, the optional `finetune.py` path adapts
`Qwen/Qwen2.5-Coder-0.5B` with LoRA, so the original model weights are not
modified and only a small adapter is saved. This downloads the public base
model when run and requires a GPU for a practical experiment. If quality
matters more than speed, pass `--model-id Qwen/Qwen2.5-Coder-1.5B`; the LoRA
code is model-agnostic as long as the tokenizer and adapter settings fit.

`kaggle_qwen_coder.ipynb` automates this workflow on Kaggle: it loads the
pretrained instruct model, generates answers, and includes an optional LoRA
section that clones this repository and runs `finetune.py` with
`/kaggle/input` and `/kaggle/working` paths. For a private repository, add a
Kaggle Secret named `GITHUB_TOKEN` so the clone can authenticate.

Fine-tuning a 0.5B instruct model on the small project corpus will usually make
its answers **worse**, not better. Use the pretrained engine unless you are
studying the LoRA workflow.

First prepare Python-focused project datasets as above, reserving at least one
entire project for testing. For example, combine two training projects and one
held-out project:

```powershell
python combine_data.py --datasets project-a,project-b `
  --holdout-datasets project-c `
  --output-dir data\combined-python-v1
```

On Colab, select a GPU runtime, mount Drive, and upload `finetune.py` from this
project (or copy it into Drive). On Kaggle, use `kaggle_qwen_coder.ipynb`
instead; it clones the repository and runs the same script.

The Colab setup is:

```python
from google.colab import drive, files
drive.mount("/content/drive")
files.upload()  # Select finetune.py from this project
```

Install the fine-tuning libraries:

```python
!pip install "transformers>=4.45" "peft>=0.13" "accelerate>=1.0"
```

Run the training command in Colab, adjusting the Drive paths if needed:

```python
!python finetune.py \
  --train-file "/content/drive/MyDrive/K.AI/data/kai-balanced-v1/train.txt" \
  --val-file "/content/drive/MyDrive/K.AI/data/kai-balanced-v1/val.txt" \
  --test-file "/content/drive/MyDrive/K.AI/data/kai-balanced-v1/test.txt" \
  --output "/content/drive/MyDrive/K.AI/checkpoints/qwen-python-v1" \
  --steps 1000 --eval-interval 100 --max-seq-length 512 \
  --batch-size 2 --gradient-accumulation-steps 8
```

Validation loss chooses the best adapter. The separately held-out project is
measured only after training and does not select checkpoints. The output
contains `best_adapter/` for generation and `latest/` for resuming. If a Colab
run is interrupted, rerun with `--resume-from` pointing to
`/content/drive/MyDrive/K.AI/checkpoints/qwen-python-v1/latest` and set
`--steps` higher than the saved step. For example:

```python
!python finetune.py --train-file "/content/drive/MyDrive/K.AI/data/kai-balanced-v1/train.txt" \
  --val-file "/content/drive/MyDrive/K.AI/data/kai-balanced-v1/val.txt" \
  --test-file "/content/drive/MyDrive/K.AI/data/kai-balanced-v1/test.txt" \
  --output "/content/drive/MyDrive/K.AI/checkpoints/qwen-python-v1" \
  --resume-from "/content/drive/MyDrive/K.AI/checkpoints/qwen-python-v1/latest" \
  --steps 1500 --eval-interval 100 --max-seq-length 512 \
  --batch-size 2 --gradient-accumulation-steps 8
```

To generate locally or in Colab, install
the optional dependencies and run:

```powershell
python generate_adapter.py --adapter checkpoints\qwen-python-v1\best_adapter `
  --prompt "def add(a, b):`n    " --max-new-tokens 100
```

The adapter is specific to its base model; keep using the same `--model-id`
when generating. This is code-completion fine-tuning on raw source, not
instruction/chat training. Review licenses for the base model and every
training project, and treat all generated code as untrusted.

## Train the from-scratch baseline in Colab or Kaggle

The `ia.ipynb` notebook contains a self-contained workflow for the original
from-scratch model. It detects Kaggle, Colab, and a local checkout:

- **Kaggle:** attach the `kai-balanced-v1` dataset with **Add Input**, then run
  the cells. Data is read from `/kaggle/input` and checkpoints are written to
  `/kaggle/working/checkpoints/Model-1/best.pt`.
- **Colab:** copy `data\kai-balanced-v1\` to
  `MyDrive/K.AI/data/kai-balanced-v1/`, then run the cells. The first cell
  mounts Drive and checkpoints are written to `MyDrive/K.AI/checkpoints/`.
- **Local:** run from the project root; the notebook reads `data\` and writes
  `checkpoints\`.

The default run is 2,000 steps with an evaluation every 100 steps. Lower
`STEPS` for a quick test. Each run reserves a new folder such as `Model-1` or
`Model-2` and saves its best checkpoint as `best.pt` inside it; existing run
folders are not overwritten. Change `DATA_DIR` or `CHECKPOINT_ROOT` in the
notebook to use different folders.

Each run starts from random weights; the notebook preserves the dataset and
best checkpoint, but it does not resume model or optimizer state. The small
model and current dataset sizes are learning experiments, not a competitive
coding assistant.

## Next interface milestone

The existing local browser dashboard manages datasets, training runs, and text
completion; it is not yet a conversational coding workspace. Model generation
can be guided with a selected language, a short task description, and an
optional code prefix. These are added as a language-specific code comment, not
as instruction tuning, so the prototype may still ignore requests. Its context
window is only 128 bytes by default. The next visible AI-interface milestone
should be a local chat page that selects a checkpoint, keeps conversation
context, streams or displays completions, and shows code in a reviewable editor.
Later, add project-file context and user-approved edits. Generated code should
remain untrusted and must not run automatically. First evaluate held-out
prompts and manually reviewed tests so the interface makes the prototype's
limitations clear.

## Code generation evaluator

The separate `evaluator\` package compares the existing byte-level checkpoints
with one fixed benchmark. It loads the actual `model.py` architecture and the
existing `checkpoints\<name>\best.pt` checkpoint format (plus the legacy
`checkpoints\best.pt` as `default`). It does not change the training pipeline.

No new Python packages are required beyond the existing PyTorch dependency.
The benchmark is `benchmarks\code_generation.json`, with at least 50 initial
tasks across Python, JavaScript, PHP, HTML, CSS, and SQL. Each case has a stable
ID, request, optional code prefix, expected behavior, difficulty, and
declarative validation checks. Keep this benchmark fixed when comparing
training runs; compare only results whose `benchmark_tests` match.

From the project root in PowerShell:

```powershell
python -m evaluator list-checkpoints
python -m evaluator run --checkpoint coding-run-3
python -m evaluator run --all
python -m evaluator compare coding-run-1 coding-run-3
python -m evaluator report coding-run-3
python -m evaluator test --language Python
```

### Held-out generalization benchmark

`benchmarks\code_generation.json` overlaps the curated instruction concepts,
so a high score there is mostly a sanity check that the model learned the
format and the target languages. `benchmarks\holdout_v1.json` contains 18
different tasks (rectangle area, temperature conversion, first item, joining
words, median) that do not appear in `instruction-code-v2`. Run it separately:

```powershell
python -m evaluator run --checkpoint kai-balanced-v1 `
  --benchmark benchmarks\holdout_v1.json
```

Report both numbers. The main benchmark measures format and language learning;
the holdout benchmark measures whether the model can handle new requests.

`compare` reuses each checkpoint's latest report only if its benchmark test IDs
match; otherwise it evaluates it again. Checkpoint prompts and per-test random
seeds are consistent, so every model receives the same benchmark requests.
Scores are 0–100 with configurable weights in `evaluator\config.json`.
Inapplicable score dimensions are omitted and remaining weights are
renormalized. Automatic syntax and structural checks take priority; optional
AI-judge feedback is recorded separately and never changes a deterministic
syntax/runtime failure or the final correctness flag.

The local dashboard is available at `http://127.0.0.1:8000/evaluator` when
`web_app.py` is running. It displays saved checkpoint scores, per-language
performance, error counts, comparisons, and generated output for each test.
Every evaluation is written to a unique
`results\<checkpoint>\<timestamp-and-id>\` directory containing
`summary.json`, `detailed_results.json`, `errors.json`, and
`generated_outputs.json`. Earlier reports are not overwritten.

Validators use Python AST parsing, Node's `node --check` and PHP's `php -l`
when those executables are installed, Python's standard HTML parser, a focused
CSS rule parser, and SQLite `:memory:` for SQL syntax. Generated Python/JS/PHP
is not executed in the evaluator process. Optional Python behavior tests run
only with `--sandbox-behavior`, in a Docker container with no network or host
mounts, a read-only root filesystem, memory/CPU/process limits, and a timeout.
The configured Docker image must already be available locally; the evaluator
does not pull it. This sandbox assumes a correctly isolated, up-to-date Docker
engine. Without it, behavioral execution remains unverified.

The optional remote AI judge is off by default. To enable it, set
`CODEFORGE_JUDGE_BASE_URL`, `CODEFORGE_JUDGE_MODEL`, and
`CODEFORGE_JUDGE_API_KEY`, then pass `--ai-judge`. This sends benchmark requests
and generated code to that configured service; do not enable it for private
code without approval. Judge results are stored separately from deterministic
validation.

To add tests, edit `benchmarks\code_generation.json`, assign a new unique ID,
include all required fields, and add declarative `checks`. Keep prompts short
enough for the checkpoint's byte context window (currently 128 bytes). To add
a language, register it in `evaluator\benchmarks.py`, add prompt formatting and
a validator, add it to the dashboard language list, then add tests. Scores from
different benchmark revisions are not directly comparable.

Only include data you have permission to use. Review the source projects'
licenses and obligations for your intended training and distribution, and
remove secrets, personal data, vendored dependencies, generated code, and
private code you do not want in the corpus. Automated filters cannot reliably
determine whether code is licensed appropriately or contains credentials. A
project-held-out test set gives a more honest estimate than only a file-level
split; validation loss measures next-token prediction, not whether generated
code works.

## Train from scratch

```powershell
python train.py --train-file data\train.txt --val-file data\val.txt
```

Training automatically uses CUDA when available, otherwise CPU. Defaults make
a small experiment with a 128-byte context. For a quick pipeline check, use
small files and fewer steps:

```powershell
python train.py --train-file data\train.txt --val-file data\val.txt `
  --steps 20 --eval-interval 10 --eval-batches 2 `
  --batch-size 4 --context-size 64 --embedding-size 64 `
  --num-heads 4 --num-layers 2
```

The best validation-loss checkpoint is written to `checkpoints\best.pt`.
Training data, validation data, and checkpoints are ignored by Git by default.

### Instruction-tune the balanced checkpoint

The balanced corpus teaches code and the prompt envelope, but a single stage
still drifts after a few tokens. A short second stage on the curated examples
strengthens the request-to-code switch without discarding the code knowledge
from the first stage:

```powershell
python train.py --resume-from checkpoints\kai-balanced-v1\best.pt `
  --train-file data\instruction-code-v2\train.txt `
  --val-file data\instruction-code-v2\val.txt `
  --output checkpoints\kai-instruct-v1 `
  --steps 600 --eval-interval 50 --eval-batches 5 `
  --batch-size 16 --context-size 128 --embedding-size 128 `
  --num-heads 4 --num-layers 4 --learning-rate 1e-4
```

`--resume-from` validates that the architecture arguments match the saved
checkpoint. The second stage overfits the 56 examples by design, so judge it
with the held-out benchmark, not only with its validation loss.

## Generate a completion

```powershell
python generate.py --checkpoint checkpoints\best.pt `
  --prompt "def add(a, b):" --max-new-tokens 100
```

Generated code is untrusted. Review it before use; do not execute it with
unrestricted access to your files, network, or computer.

## Test

```powershell
python -m unittest discover -s tests
```

## Scope and next milestones

This prototype demonstrates a from-scratch training loop, validation, a
checkpoint, and local generation. Its byte-level representation is simple but
inefficient, and the default model is far too small and undertrained to be a
useful general coding assistant. A real coding assistant also needs much larger
permissioned datasets, instruction and fill-in-the-middle training, reliable
code benchmarks, and substantial compute. Add image understanding and
project-editing tools only after the text model and evaluation pipeline work.

## License

MIT. See [LICENSE](LICENSE). Training data and checkpoints are not distributed
with this repository; review the license of every corpus you add.
