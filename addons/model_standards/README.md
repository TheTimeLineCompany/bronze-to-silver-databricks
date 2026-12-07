# Model standards (add-on)

Checks a Bronze-to-Silver application against a modelling standard. It writes an SME review report with:
- a 12-step playbook,
- findings,
- 3NF entity cards,
- mapping coverage,
- relationship numbers that stay the same across files and versions.

The rules come from the manual data-model reviews of ALPS, CPMS, CSP, CLIPS and DailyOps. This add-on runs them
on the framework's files.

This is an add-on. **It does not change the framework.** It reads the framework's files and writes its own files
only. Remove the folder and everything works as before.

## What it adds to the framework

| From the manual reviews | In this add-on |
|---|---|
| GPSC/EDGO naming: lowercase, singular, class words, 30 characters or fewer | Profiles; rules N1–N5 |
| `_id` keys, the source key as `<entity>_source_id`, role prefixes on FKs | Profile `gpsc_edgo`; rules K1–K3 |
| Hash key for a referenced composite grain; auto-increment where nothing points to the table | K1, K4 |
| A new key for each history version | K5 |
| Reuse existing Silver entities (supplier, plant, currency, country) | R1, against `_project/entities.yaml` |
| Like with like (main with main, reference with reference) | R2 |
| Keep current and history apart; never union and dedupe | R3, using the bronze keys from the baseline |
| Silver-to-Silver only when justified | R4: needs a recorded decision |
| One `reference_code_<system>` table | R5 |
| Audit columns (ALPS kept only the source update timestamp; CSP dropped `create_gmin`, `update_gmin`, `tcn`) | A1 |
| A reason for every unmapped table; attribute lineage with fill % | M1–M3; Mapping coverage tab |
| Checked against live bronze, with the evidence in the document | E1; every finding names its version files |
| 12-step SME playbook: Pass / Action / N/A / Not evidenced | Playbook config; each status computed from the rules |
| Findings as finding / evidence / impact / severity / action / owner / closure | Findings tab; a person enters owner and closure |
| Relationship numbers the same in every file (S/, D/, C/, X/) | Stable numbers: per application, plus X/ project-wide |
| ALPS 3NF cards: PK above the line, (AK1)/(FK), data types, NN, tags, no source column | Entities (3NF) tab |
| Numbered design decisions | Design decisions tab (scope decisions plus decisions you record) |

What the framework already had, and the manual reviews lacked:
- **Versioned files.** The reviews edited files in place.
- **One standard for all systems.** Audit columns differed between the reviews; a profile makes them the same.
- **A conceptual model for every system.** In the reviews only CLIPS had one.

## Profiles

| Profile | Use |
|---|---|
| `b2s` | The framework's conventions: `slv_` tables and `_sk` keys, read from `standards/naming.yaml` |
| `gpsc_edgo` | The GPSC/EDGO rules from the manual reviews: `_id` keys, `<entity>_source_id`, class words, `_<system>` suffix, `reference_code_<system>`, 30 characters |

The two profiles disagree on purpose (`_sk` and `_id`). Choose one per project:
```
python -m b2s_standards --project <folder> init --profile gpsc_edgo
```
This writes `_project/model_standards/config.yaml`. Set the system code and the relationship prefix for each
application there:
```yaml
profile: gpsc_edgo
systems:
  S03_csp:   {code: csp, prefix: S}
  S07_daily: {code: dailyops, prefix: D}
  S09_clips: {code: clips, prefix: C}
```

`gpsc_edgo` holds only the class words and audit columns the reviews name. Complete both lists from the client's
naming guideline. To make your own profile, copy a profile file and pass its path with `--profile`.

## The playbook

`b2s_standards/playbooks/it_data_model_review.yaml` lists 12 steps. Each step names the rules that check it.

The status of each step is worked out from its rules:
- **Action:** at least one High or Medium finding.
- **Not evidenced:** an input the step needs is missing, for example no STTM yet.
- **N/A:** there was nothing to check, for example no Silver-to-Silver source.
- **Pass:** none of the above.

A reviewer can record a result with `mark`; that result is shown next to the computed status.

> The 12 steps are a **draft built from the rules above**. They are not the original playbook text. Replace the
> titles and questions with the agreed playbook, and keep the ids and rule links.

## Bring it in

1. Copy the folder `model_standards/` next to the framework.
2. Put both folders on the Python path. For example, from the framework folder:
   ```
   PYTHONPATH=../model_standards python -m b2s_standards --project <project folder> check S01_app
   ```
3. For Genie Code, install the skill once:
   ```
   python -m b2s_standards install-skill /Workspace/Users/<me>/.assistant/skills
   ```
   After that, `@x-model-standards` runs the check before CP3 and CP4.

## Commands

```
python -m b2s_standards --project <folder> check <app> [--profile gpsc_edgo] [--system csp] [--prefix S]
python -m b2s_standards --project <folder> mark <app> --step 3 --status Pass --note "<as typed>"
python -m b2s_standards --project <folder> finding <app> <finding id> --owner "<name>" --closure "<as typed>"
python -m b2s_standards --project <folder> decide <app> --about <silver table> --text "<as typed>"
python -m b2s_standards --project <folder> init --profile <name>
python -m b2s_standards profiles
python -m b2s_standards install-skill <Genie skill folder>
```

## Files

```
apps/<app>/review/standards/
  standards-v003.html          report (named after the logical model version it checked)
  findings-v003.json           the same content as data
  relationship_ids.yaml        this application's relationship numbers; a number is never reused
  review.yaml                  step results, finding owners and closures, decisions (who and when)
_project/model_standards/
  config.yaml                  profile; system code and prefix per application
  cross_ids.yaml               X/ numbers: relationships from a system table to a conformed entity
```

The report and the JSON are generated. Run the check again at any time to rebuild them. They are not version
files: no `.vNNN.` in the name and no `.meta.json`.

The relationship numbers and `review.yaml` are kept between runs.

## Privacy

The report holds table names, column names, counts and fill percentages. It never shows a data value, a min or max,
a top value or a sample row. A test runs the check on the framework's fake application and confirms that no
sensitive value appears.

## Tests

```
cd addons/model_standards && python -m pytest tests
```

There are 26 tests. They cover:
- each rule, on a model that breaks it and on one that follows it;
- relationship numbers: kept across versions, never reused, and X/ for conformed parents;
- playbook statuses, including Not evidenced and N/A;
- a recorded note kept exactly as typed;
- privacy;
- the framework's `check`, which reports the same problems before and after the add-on runs;
- the command line;
- the page script parses (needs Node; skipped without it).

## Limits

- The 3NF cards show NN only for key columns and for columns the model declares `nullable: false`. NN is never
  guessed from the data.
- K4 (auto-increment keys) is reported as Low. The framework's code generation always derives a hash, so changing
  it means a framework change through `@fw-integrate`.
- The rules read the latest logical model and STTM, so findings point to those versions. Rebuild the report after
  each new version.
