# school-portraits

Homework 3 (Production AI Agents for Generative Media): draw one school-scene illustration for
each of 200 children on Nebius Spot GPUs, interrupt one group on purpose, resume it with a
replacement Job, judge the pictures, and record everything in `summary.json`.

## Setup

```bash
uv sync --group notebook
cp .env.example .env            # fill in NEBIUS_API_KEY and BUCKET
uv run prepare-orders           # data/raw/*.csv -> data/orders.csv (200 validated rows)
uv run pytest                   # no network, no cost
```

You also need, outside this repo (same as Module 3's own setup):

- the **Nebius CLI**, logged in, with `nebius config get parent-id` pointing at your project;
- an **AWS profile** (`aws configure`) holding your Nebius Object Storage keys;
- **Spot quota** for at least one H100 GPU.

## Run

```bash
uv run jupyter lab   # or open notebooks/homework3.ipynb in your editor
```

Run `notebooks/homework3.ipynb` top to bottom. Choose your limits (section 1) before the first
Job. Section 4 is the first paid step. Re-running a `submit` cell reuses its Job receipt.

## Layout

| Path                                                                                        | What it is                                                               |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| `data/raw/`                                                                                 | the CSV you started from                                                 |
| `data/orders.csv`                                                                           | generated: the worker's columns plus `characteristics`, `visible_traits` |
| `src/school_portraits/orders.py`                                                            | raw CSV -> worker order CSV, with the worker's row validation            |
| `src/school_portraits/brief.py`                                                             | the judge's checklist for a school scene                                 |
| `src/school_portraits/homework.py`                                                          | limits, peak parallelism, cost, `summary.json`                           |
| `src/school_portraits/batch_jobs.py`, `spot_resume.py`, `batch_costs.py`, `pause_worker.py` | course code, copied; only imports and the `runs/` location changed       |
| `src/school_portraits/module2.py`                                                           | course judge, **fixed** for Gemma (see the git log)                      |
| `runs/`                                                                                     | job receipts, pictures, judge traces (git-ignored)                       |

## Notes

- The worker validates every row and requires `wishlist`, `wish`, `greeting` and `prompt`.
  `wishlist` holds the school activity here.
- 46 traits that cannot be drawn ("nose that whistles when breathing") stay in `characteristics`
  but are left out of the prompts and the judge's checklist. See `NON_VISUAL` in `orders.py`.
- The judge fix: the course agent sent two `system` messages, which Gemma rejects with
  "Conversation roles must alternate". `tests/test_judge_payload.py` records the real request.
