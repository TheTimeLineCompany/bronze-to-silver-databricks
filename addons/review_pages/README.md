# Review pages (add-on)

Review pages for Bronze-to-Silver, drawn like a data-modelling tool: tables on a grid instead of one long row,
right-angle connectors in their own lanes, keys and crow's-foot ends. One page per level, from the ontology to the
mapping.

This is an add-on. **It does not change the framework.** It reads the framework's files and writes HTML pages to
`apps/<app>/review/pages/`. Remove the folder and everything works as before.

## Levels

| Page | What the reviewer sees | Checkpoint |
|---|---|---|
| Ontology | Domains and processes; the business objects as a diagram; processes × objects (C = creates, U = uses); business rules; vocabulary; data classes; conformed entities; information layer | P0 |
| Data profiling | Tiles (tables, rows, keys found, copies, empty, sensitive columns, open points); one row per bronze table; per table the columns with class, nulls, ≈ distinct, shapes, min … max, meaning from P2.3 | CP1 |
| Dependencies | Upstream and downstream systems around the application | CP2 |
| Process | Steps in one swimlane per process | CP2 |
| Conceptual model | Business objects with crow's-foot relationships and verbs; optional source tables | CP2 |
| Logical model | Silver tables: header, key area (PK) above a line, other columns below; PK / FK / BK chips; data types; crow's-foot ends; three display levels | CP3 |
| Mapping | Business object → silver ← bronze, with the column pairs | CP4 |

## What the diagram pages do

- **Layout.** Linked tables sit next to each other on a 2D grid. Groups that are not linked are placed apart, and
  large models keep each business object (subject area) together.
- **Connectors.** Right angles only, each in its own track in the gutter between rows and columns. No two lines run
  on top of each other, and labels never cover a table.
- **Notation (IE).**
  - Two bars mean exactly one; a circle and fork mean zero or many.
  - A table with square corners stands alone; rounded corners mean its primary key holds a foreign key (dependent).
- **Status.**
  - Assumed items are dashed and show their `A-` id.
  - Unknown items are red and dashed and show `?` and their `Q-` id.
  - Every status mark also has text, so it never depends on colour alone.
- **Workspace.**
  - Model explorer with search, grouped by subject area, process or layer.
  - Properties panel: grain, keys, evidence ids, links.
  - Status bar with counts, and an overview map.
  - Zoom: wheel, +/−, Fit, 100%. Pan by dragging the background.
- **Interaction.**
  - Click a table to highlight its neighbours.
  - Hover a relationship to highlight its FK column and the parent's PK.
  - Drag a table to move it; its lines follow. Moves are remembered in that browser only, and **Reset layout** puts
    them back.
- **Logical model display levels:** All columns, Keys only, Tables only.
- **Filters:** known / assumed / unknown; subject areas on large models.
- **Tabs:** Diagram, Report (the same content as tables) and Mermaid (the exact source).
- **Output:** light and dark themes (contrast tested) and print.
- **Self-contained:** one HTML file, no CDN and no external scripts, so it works on a Databricks workspace.

**Same graph as the Mermaid.** Each model page embeds the graph and the Mermaid of its model version. The build
runs the framework's own check (`b2s.viewer.check_views`) on every page and reports `FAIL` if they differ.

**Privacy.** The profiling page never shows a value of a sensitive column (personal data, secrets, logs, free text).
For other columns it shows the min … max that the profile already holds, and never top values.

## Bring it in

1. Copy the folder `review_pages/` next to the framework, for example `/Workspace/Users/<me>/Frameworks/review_pages`.
2. Put both folders on the Python path. For example, from the framework folder:
   ```
   PYTHONPATH=../review_pages python -m b2s_review --project <project folder> build S01_app
   ```
3. For Genie Code, install the skill once:
   ```
   python -m b2s_review install-skill /Workspace/Users/<me>/.assistant/skills
   ```
   Then `@x-review-pages` builds the pages before a checkpoint.

To see a sample without a project: `python -m b2s_review preview <folder>`.

## Commands

```
python -m b2s_review --project <folder> build <app>                 # all pages that have inputs
python -m b2s_review --project <folder> build <app> --only logical  # one level (index stays complete)
python -m b2s_review install-skill <Genie skill folder>
python -m b2s_review preview <folder>
```

## Files

```
apps/<app>/review/pages/
  index.html
  ontology.html, ontology-model.html
  profiling-v001.html
  dependencies-v001.html, process-v001.html, conceptual-v001.html
  logical-v003.html
  mapping-v002.html
```

The pages can be built again at any time from the version files. They are not version files themselves: there is
no `.vNNN.` in the name and no `.meta.json`. Approvals still name the model version (`logical.v003`).

## Tests

```
cd addons/review_pages && python -m pytest tests
```

The tests check:
- no overlapping boxes or labels, and no shared stretches of line;
- every segment at a right angle, and every line ending on its table's border;
- placement on a 2D grid, with display levels that keep the same placement;
- the framework view check on every page, and that an edited page fails it;
- no sensitive values on the profiling page (the fake application);
- contrast in both themes;
- the page script parses (needs Node; skipped without it);
- the build writes only pages and keeps the index complete.

## Limits

- Dashed lines mean *assumed* (the framework's status), not a non-identifying relationship as in classic IE.
  Dependent tables are shown by rounded corners instead.
- Moving a table changes the view in one browser only. The layout is generated, not stored in the model.
- Very large models (hundreds of tables) are readable but dense. Use the subject-area filter and search.
