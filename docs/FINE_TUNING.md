# Fine-tuning a model on your family's data

Yusri itself never trains an AI model. You can do it **by hand**, on your own computer, with open-source tools: teach
the same open model Yusri already uses your family's own words or receipts. Then Yusri uses the result like any other
Ollama model, once you choose it, and only if it measures better. Nothing leaves your home at any step.

This page goes end to end: when it's worth it, collecting the data during normal use, choosing the model, getting the
data out of Yusri, training on a Mac, Linux or Windows, putting the result into Ollama, measuring it, switching Yusri
over, and sharing a receipt model with other families in your country.

```mermaid
flowchart LR
  A["1 Choose the base model"] --> B["2 Export and check the data"]
  B --> C["3 Train a LoRA adapter"]
  C --> D["4 Merge, convert to GGUF,<br/>ollama create"]
  D --> E["5 Measure against today's model"]
  E -- "better" --> F["6 Choose it under More → Settings → AI model"]
  E -- "not better" --> G["Keep today's model"]
```

> Tools here change often. The commands show the shape of each step; check each tool's own README for its current
> options before you run them. Installing them needs several GB of disk, and training needs a lot of memory: plan it.

## When it's worth it

| What you'd improve | You need | Try first |
|---|---|---|
| **Ask** understands the family's own wording | 200 or more questions, each checked by a person | Rephrase the guide, or a bigger model |
| **Receipts** read better for your shops | 100 to 200 receipt photos with answer files, from many shops | A bigger model under More → Settings → AI model, or Read twice |

A fine-tune helps most with a **small** model and a **narrow** job, such as your shops' receipts. With little data
it learns nothing useful, or it gets worse at everything else. That's why step 5 measures it.

## Collect the data during normal use (optional)

Off by default. Most families never need it, and a family that never switches it on sees no change at all. An admin
switches it on under **More → Settings → Data and backup → Training data**:

- **Collect training data.** Ask Yusri shows **✓** and **✗** under each answer. ✓ says Yusri understood the question;
  ✗ opens a short list of what you meant (the Ask actions in plain words) and saves your choice. *Not sure* is saved
  too, but never trained on. Only a grown-up's own questions are kept, on the same `requests` rows as before; a
  child's questions are never collected, and a phone marks only the questions of the person signed in on it.
- **Keep receipt photos for training**, a separate choice. When you **confirm** a receipt, its photo is written to
  `data/training/receipts/` beside an answer file built from what you saved after correcting (store, date, total,
  items with name and price), named by the receipt's number (`41.jpg` and `41.json`). A scan you throw away is never
  written; the photo waits in memory only until you confirm, so one confirmed after Yusri restarted has no photo.
  A PDF or a child's scan is never kept. Correcting a receipt later updates its answer file; deleting it deletes both.

The page counts what you have against what's worth training on (about 200 checked questions, 100 to 200 receipts),
shows how much room the photos take, and **Delete everything collected** removes every ✓ / ✗ and every kept photo
with its answer file (your questions and receipts themselves stay).

**Privacy.** The photos stay in `data/training/receipts/` on Yusri's computer. They are never in the daily backups, the
move-out file, the CSV exports, git or any upload: those hold the database only, and the photos are files beside it.
Receipt photos can show your card digits, a loyalty number or an address, so treat the folder like the photos on your
phone. Because no backup holds them, **moving to a new computer leaves them behind**: copy `data/training/` into the
new computer's data folder yourself (the ✓ / ✗ marks are in the database and move with the backup).

## 1. Choose the base model

- **The same model Yusri runs today** (by default `qwen3.5:4b`), so the comparison is fair. You train its original
  weights from Hugging Face, not Ollama's file: the model's page on ollama.com names where it comes from. Check that
  its licence allows changing it.
- **One your computer can train.** A LoRA adapter trains only a small add-on, and in 4-bit (QLoRA) a 4B model needs
  far less memory:

| Computer | What fits, roughly |
|---|---|
| Mac with Apple silicon, 16 GB | A 4B model for Ask (text), with MLX. Receipts (photos) are tight |
| Mac, 32 GB or more | A 4B model for receipts, or 8 to 9B for text |
| Linux or Windows with an NVIDIA card, 12 to 16 GB | A 4B model, text or photos, with Unsloth |
| NVIDIA card with 24 GB | 8 to 9B |
| No graphics chip, such as the server | Not practical: it would take days |

- **One every tool supports**: the trainer, llama.cpp (to convert) and Ollama (to run). For a model that reads
  photos, check that llama.cpp and Ollama can run its image part (the "mmproj" file) **before** you train.

## 2. Export and check the data

Always from a **copy** of Yusri's database. The files go into `data/training/`, which git ignores: they hold your
family's words and receipts, and never go into git or any upload. Delete them when you're done.

```bash
T=$(mktemp -d) && sqlite3 data/household.db ".backup $T/household.db"
```

**Ask questions you marked in the app.** With Training data on, `--checked` builds the files straight from the
questions marked ✓ (the action that answered) or ✗ (the action you chose). Nothing to edit:

```bash
.venv/bin/python scripts/export_training.py ask --db $T/household.db --checked --out data/training/export/ask
```

**Or check them in a CSV.** Without `--checked`, the first run writes `ask_review.csv`: every question with the action
that answered it.

```bash
.venv/bin/python scripts/export_training.py ask --db $T/household.db --out data/training/export/ask
```

Open the CSV, correct the `action` column where Yusri got it wrong, and delete rows you don't want. The script lists
the actions. Then build the training files from what you checked:

```bash
.venv/bin/python scripts/export_training.py ask --ask-csv data/training/export/ask/ask_review.csv --out data/training/export/ask
```

Either way a child's questions are never exported.

**Receipts.** With *Keep receipt photos for training* on, Yusri fills `data/training/receipts/` itself. Otherwise keep
a folder yourself: each photo with an answer file beside it, such as `IMG_1.jpeg` and `IMG_1.json` with `store`,
`date`, `total` and `items` (`name`, `price`), exactly as printed. That's the format of `proof/receipts`. Turn PDF
pages into images first.

```bash
.venv/bin/python scripts/export_training.py receipts --photos data/training/receipts --out data/training/export/receipts
```

Each export writes `train.jsonl` (to learn from) and `valid.jsonl` (the newest fifth, held back to check on), one
chat per line. Some trainers want a slightly different layout: their README shows it.

## 3. Train a LoRA adapter

### On a Mac (MLX)

```bash
python3 -m venv ~/finetune && source ~/finetune/bin/activate && pip install mlx-lm
```

```bash
mlx_lm.lora --model <the model's Hugging Face name> --train --data data/training/export/ask --batch-size 1 --num-layers 8 --iters 600 --adapter-path adapters
```

It prints the loss on `valid.jsonl` as it goes: it should fall and then level out. If it rises again, train fewer
iterations. Then merge the adapter into a full model with `mlx_lm.fuse` (its `--help` shows how to save full-precision
weights for converting). For receipts, `mlx-vlm` trains models that read photos, with the same idea; on 16 GB it may
not fit.

### On Linux with an NVIDIA card (Unsloth)

```bash
python3 -m venv ~/finetune && source ~/finetune/bin/activate && pip install unsloth
```

Unsloth's notebook for your model is the best start. The steps, in short:

```python
from unsloth import FastLanguageModel  # FastVisionModel for a model that reads photos
from datasets import load_dataset
from trl import SFTTrainer, SFTConfig

model, tokenizer = FastLanguageModel.from_pretrained("<the model's Hugging Face name>", load_in_4bit=True)
model = FastLanguageModel.get_peft_model(model, r=16)
data = load_dataset("json", data_files={"train": "data/training/export/ask/train.jsonl", "test": "data/training/export/ask/valid.jsonl"})
SFTTrainer(model=model, tokenizer=tokenizer, train_dataset=data["train"], eval_dataset=data["test"],
           args=SFTConfig(per_device_train_batch_size=1, max_steps=600, output_dir="out")).train()
model.save_pretrained_gguf("gguf", tokenizer, quantization_method="q4_k_m")  # ready for Ollama, skip step 4's convert
```

### On Windows

Use WSL2: `wsl --install` in PowerShell, then the NVIDIA driver with WSL support, and follow the Linux steps inside
Ubuntu. Training on Windows without WSL is possible with some tools, but harder to set up.

## 4. Into Ollama

Skip the convert if Unsloth already wrote a `.gguf`. Otherwise, with llama.cpp:

```bash
git clone https://github.com/ggml-org/llama.cpp && pip install -r llama.cpp/requirements.txt
```

```bash
python llama.cpp/convert_hf_to_gguf.py fused --outfile family.gguf --outtype f16
```

Then make it small with llama.cpp's `llama-quantize` (built with cmake, see its README): `Q4_K_M` is what most
Ollama models use. Take the chat template from the model you started from, so the new one talks the same way:

```bash
ollama show qwen3.5:4b --modelfile > Modelfile
```

In `Modelfile`, change the `FROM` line to `FROM ./family-q4.gguf`, then:

```bash
ollama create yusri-family:4b -f Modelfile
```

A model that reads photos also needs its image part converted (llama.cpp's `--mmproj`). That's the hardest step:
check it works with the base model first.

## 5. Measure before you switch

Run the same tests as for every model, on the same computer, and compare with the proof test:

```bash
.venv/bin/python proof/typed.py yusri-family:4b
```

```bash
.venv/bin/python proof/bench_receipts.py run --model yusri-family:4b
```

Switch only if it is **better on what you trained it for and no worse on the rest**: the held-back questions and
the planning, routine and how-to sets too. Write the result in the proof test.

## 6. Switch Yusri over

Under **More → Settings → AI model**, the new model is listed with the others installed: choose it. If the AI runs on the AI
server, run `ollama create` there instead. Your old model stays installed: switch back the same way.

## Share a model for your country

Receipts look alike within a country: the same chains, the same layouts, the same words for deposit and discounts. So
one person with the hardware can help every Yusri family there:

1. **Fine-tune on receipts from shops in your country**, as above, from as many chains and layouts as you can.
2. **Measure it** with `proof/bench_receipts.py` against the base model, and write the numbers down honestly,
   including what got worse.
3. **Publish it**, for example on [ollama.com](https://ollama.com) (`ollama push`), with a clear name such as
   `yourname/receipts-de:4b`, the base model, its licence and your measured results.
4. Other families install it and choose it under **More → Settings → AI model**. They can switch back at any time.

**Be careful with privacy before you share anything:**

- A receipt photo can show the shop's address, the last digits of a card, a loyalty or customer number, the time you
  shopped and sometimes a name. **A model can memorise some of what it saw** and repeat it later.
- **Only share a model trained on photos you checked yourself.** Go through every photo first: crop or cover the
  personal parts (card digits, loyalty numbers, names, your own address), and leave out any photo you aren't sure of.
- **Never train a shared model on another family's photos**, even if they gave you their folder, unless each of them
  checked and agreed to it for exactly this.
- Publishing is your own decision and your own step. **Yusri never uploads anything itself**: not photos, not
  questions, not models.

## Keep in mind

- An adapter fits **one exact base model**. When you change the base model, train again.
- Learned helpers in Yusri (the product matcher, categories, forecasts) don't depend on the model and keep working.
- What a person confirmed is the only good teacher: unchecked rows teach the model its own mistakes.
- Everything stays at home: the copy, the training files, the trained model. Delete `data/training/` and the copy
  when you're done.
