# EqualizeME catalog + measurement import pipeline

Three scripts that turn the squig.link `phone_book.json` catalog and
REW measurement `.txt` files into rows in your `iems` table.

- `catalog_parser.py` — flattens phone_book.json into normalized IEM
  records (handles the messy real data: array vs. string `file`
  fields, non-numeric `reviewScore` like "Tuned with Squiglink",
  placeholder prices like "$??"/"Free"/"Priceless")
- `measurement_parser.py` — parses a REW `.txt` sweep export and
  reduces it to `bass_gain` / `presence_gain` / `treble_gain`, plus
  `serialize_curve()` for storing the full curve for graphing
- `interpreter.py` — rule-based plain-language description from the
  3 gain values (e.g. "bass-boosted, balanced presence, smooth
  treble") — the "interpreter module" piece
- `import_to_db.py` — matches catalog entries to measurement files by
  filename and writes to MySQL (SQL preview by default, `--live` to
  actually execute); now also stores the full curve + description
- `migration.sql` — adds the 3 new columns this all depends on
- `interpreter_route_example.py` / `frontend_chart_example.html` —
  illustrative only, not wired into your real app (I don't have
  those files) — shows the shape of the Flask endpoint + Chart.js
  rendering to copy into your actual codebase

Tested against a subset of your real catalog data (all the edge
cases I spotted) and your real REW measurement file — both parse
correctly and the full pipeline produces valid SQL. See test output
above in the chat.

## Things to check before running this for real

0. **Schema migration needed first.** Run `migration.sql` — it adds
   `shop_link`, `fr_curve_json`, and `description` to `iems` (none of
   these existed before). `retailer_id` is left alone / untouched by
   this pipeline — IEMs imported this way get their buy link from
   `shop_link` instead.

1. **Band definition is an assumption.** I don't have the exact
   frequency ranges your adaptive test / `auditory_profiles` model
   uses for "bass" / "treble" / "presence". I used:
   - bass: 20–250 Hz
   - presence: 2000–6000 Hz
   - treble: 6000–16000 Hz
   - each measured as a deviation from a 500–2000 Hz flat reference
     (since raw SPL depends on measurement volume, not just tuning —
     a plain average would be meaningless as a "gain")

   If your bisection algorithm in `adaptive_test.py` defines these
   bands differently, edit the constants at the top of
   `measurement_parser.py` to match.

2. **`iems` table columns are a guess.** I went off what's in memory
   from earlier sessions (bass/treble/presence gain columns + a
   `retailer_id` FK), but haven't seen your live schema. Run
   `SHOW COLUMNS FROM iems;` and adjust `IEMS_TABLE_COLUMNS` in
   `import_to_db.py` if the names don't match.

3. **Only one measurement file so far.** The pipeline only imports
   IEMs whose filename (from the catalog's `"file"` field) has a
   matching `.txt` in your measurements folder. Right now that's
   just the one file you pasted. Drop the rest of your REW exports
   into a folder and point the script at it — everything else will
   report as "skipped" until then (the script tells you exactly
   which ones and what filename it expected).

4. **Variants are ignored.** Many IEMs have shallow/deep-insert or
   switch-position variants (multiple `file` entries). This only
   imports the first/primary one. Say the word if you want the
   others stored too — that'd need a separate `iem_variants` table
   rather than cramming multiple curves onto one `iems` row.

## Usage

```bash
# preview the SQL (safe, default)
python3 import_to_db.py phone_book.json measurements/

# actually write to the database (after checking DB_CONFIG + columns)
python3 import_to_db.py phone_book.json measurements/ --live
```

DB connection reads from env vars `DB_HOST` / `DB_USER` / `DB_PASS` /
`DB_NAME`, falling back to `localhost` / `root` / `` / `equalizeme`.
