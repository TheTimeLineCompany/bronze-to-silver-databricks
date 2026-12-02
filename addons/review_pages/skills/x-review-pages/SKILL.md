---
name: x-review-pages
description: Build the review pages of one application (add-on): ontology, data profiling, dependencies, process, conceptual model, logical model and mapping, drawn like a data-modelling tool (tables in a grid, keys, crow's-foot lines). Use before a checkpoint (CP1–CP4), after a model gets a new version, or when the worker asks to see the model.
---

# @x-review-pages — review pages in the style of a data-modelling tool (add-on)

This is an add-on. It reads the framework's files and writes pages to `apps/<app>/review/pages/`. It never changes a
framework file, a version file or a model.

## When to run
- Before an approval request: CP1 (profiling), CP2 (conceptual model, process, dependencies), CP3 (logical model),
  CP4 (mapping).
- After a model YAML or the P1 baseline gets a new version.
- When the worker asks to see the tables, keys, relationships or the ontology.

## Command
```
python -m b2s_review --project <project folder> build <app>
python -m b2s_review --project <project folder> build <app> --only logical
```
`--only`: ontology, profiling, dependencies, process, conceptual, logical, mapping (comma list).

## What it writes
| Page | From | Checkpoint |
|---|---|---|
| `ontology.html`, `ontology-model.html` | `_project/*.yaml` (business, data, information layers, entities) | P0 |
| `profiling-vNNN.html` | `baseline/summary.vNNN.json` and the table profiles | CP1 |
| `dependencies-`, `process-`, `conceptual-vNNN.html` | `models/<name>.vNNN.yaml` | CP2 |
| `logical-vNNN.html` | `models/logical.vNNN.yaml` | CP3 |
| `mapping-vNNN.html` | `models/mapping.vNNN.yaml` | CP4 |
| `index.html` | all pages in the folder | — |

Each model page holds the same graph and the same Mermaid as `<model>.vNNN.mmd`. The command checks this with the
framework's own view check and prints `FAIL` with the differences when they do not match.

## Report to the worker
- The link to `index.html` and to the page for the checkpoint.
- One line: tables, relationships, assumed and unknown counts (shown in the status bar of the page).
- On `FAIL`: the differences. Do not continue to an approval; run `python -m b2s view <app>` and this skill again.

## Rules
- Never edit a page by hand. Change the YAML through `python -m b2s save`, then build again.
- The pages are not version files and not evidence. The approval still names the model version (`logical.v004`).
- The profiling page shows no value of a sensitive column. Never paste values from a page into the chat or a file.
- Moving a box on a page only changes the view in that browser. It does not change the model.
