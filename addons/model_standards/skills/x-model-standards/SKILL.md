---
name: x-model-standards
description: Check one application's logical model and STTM against the modelling standard (add-on): naming and key profile, reuse of shared entities, Silver-to-Silver reasons, current vs history grain, like with like, one reference code table per system, audit columns, mapping coverage and evidence against the bronze profile. Writes the SME review playbook (Pass / Action / N/A / Not evidenced), findings, 3NF entity cards and stable relationship numbers. Use before CP3 and CP4, after the logical model or STTM gets a new version, or when the worker asks for a model review.
---

# @x-model-standards — modelling standard and SME review (add-on)

This is an add-on. It reads the framework's files and writes only its own files:
- `apps/<app>/review/standards/` (report, findings, relationship numbers, review.yaml)
- `_project/model_standards/` (settings, cross-system relationship numbers)

It never changes a framework file, a version file or a model.

## When to run
- Before the CP3 request (logical model) and the CP4 request (STTM).
- After `models/logical` or `sttm/sttm` gets a new version.
- When the worker asks for a model review, naming check or coverage report.

## Commands
```
python -m b2s_standards --project <folder> check <app>                      # profile from settings, else b2s
python -m b2s_standards --project <folder> check <app> --profile gpsc_edgo --system csp --prefix S
python -m b2s_standards profiles
```
The first time in a project, ask the worker which profile applies and then run
`python -m b2s_standards --project <folder> init --profile <name>`. Never choose a profile for the worker.

## What a person records (never you on their behalf)
Each text is the worker's reply, **exactly as typed**. Never write, complete or rephrase it.
```
python -m b2s_standards --project <folder> mark <app> --step 3 --status Pass --note "<as typed>"
python -m b2s_standards --project <folder> finding <app> <finding id> --owner "<as typed>" --closure "<as typed>"
python -m b2s_standards --project <folder> decide <app> --about <silver table> --text "<as typed>"
```
- `mark`: the result of a playbook step, mostly for steps the rules cannot check fully.
- `finding`: the owner or the closure of a finding.
- `decide`: a design decision, for example why a Silver-to-Silver source is justified.

## Report to the worker
- The link to `standards-vNNN.html`.
- The 12 playbook steps with their status.
- The High findings, one line each, using the finding id.
- Steps that are `Not evidenced` and what input they wait for (for example "waiting for sttm").

## Turning findings into work
- A finding that needs a model change becomes a **change request** (`CR-`) in the framework, proposed to the worker.
  Never edit the model to make a finding go away.
- A finding the rules cannot settle becomes a question (`Q-`) or an assumption (`A-`) through the framework.
- Findings do not block a checkpoint. Show them in the approval request, so the worker decides with them in view.

## Rules
- The playbook is a draft until the agreed playbook replaces `playbooks/it_data_model_review.yaml`. Say so in the
  report.
- Profiles list only the class words and audit columns the client's guideline names. Never add a word the guideline
  does not have.
- The report holds names, counts and fill percentages only. Never paste values from bronze into the chat or a file.
