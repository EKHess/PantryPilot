# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

PantryPilot is a locally run Flask + SQLite app for tracking household grocery inventory and producing shopping lists. It is server-rendered with Jinja and vanilla JS; there is no build step, linter, or ORM.

## Commands

```bash
python3 -m pip install -r requirements.txt   # Flask + pytest
python3 app.py [--port 1234]                 # http://127.0.0.1:8888 by default, debug/reload on
python3 -m pytest                            # all tests
python3 -m pytest tests/test_app.py::test_add_item_persists_and_uses_item_minimum_status
python3 -m pytest -k grocery_lists           # by keyword
```

`environment.yml` (conda env `PantryPilot`, Python 3.12) does not include pytest; install it from `requirements.txt`.

The live database is `instance/pantrypilot.db` (gitignored), set in `config.py`. The README's `data/finance.db` is wrong. Importing `app` runs `create_app()` at module level, so even running the tests creates and migrates that database. The tests themselves use a `tmp_path` database through `create_app({"DATABASE": ...})`.

## Architecture

- `app.py`: every route, defined as closures inside `create_app()`. Routes parse the request, call `services.grocery`, then flash and redirect.
- `services/grocery.py`: all validation, business logic and SQL. Functions return plain dicts, return `None` when the row is missing (routes turn that into a 404), and raise `StoreValidationError`, `ItemValidationError`, `CategoryValidationError` or `SettingsValidationError` with user-facing messages. Each function commits its own changes.
- `services/pdf.py`: a hand-written PDF generator with no dependencies. `grocery_list_pdf()` flows `grocery.grocery_lists()` through three newspaper-style columns under a title block. `inventory_checklist_pdf()` is a separate, compact two-column renderer for `grocery.inventory_checklist()`. Both finish in `_assembled()`.
- `database.py`: per-request connection on `flask.g`, schema, migrations and import validation.

### Schema changes

There is no migration framework. `initialize_schema()` runs at startup and after a backup import: it executes `SCHEMA` (`CREATE TABLE IF NOT EXISTS`), then adds missing columns with `PRAGMA table_info` checks and `ALTER TABLE`. A new column needs an `ALTER` branch there so existing databases and older imported backups gain it. `REQUIRED_IMPORT_COLUMNS` is deliberately minimal so that old backups stay importable.

Settings (`username`, `item_minimum`, `pdf_font_size`) and the one-time seed flags are key/value rows in `app_metadata`; the `Config` values are only fallbacks.

### Domain rules

- Status is computed, not stored: quantity 0 is Out, at or below the minimum is Low, otherwise In Stock. The minimum is the item's own `item_minimum`, or the global setting when that is NULL.
- Grocery lists contain active Out items, plus Low items unless `include_low=0` is passed. Inactive items are left out of these lists only; tables and autocomplete suggestions show them dimmed so they can be found and edited.
- The inventory checklist (`/inventory/checklist/download`) lists every item, including inactive ones, by category then name with stores combined. The store is shown in brackets only when a name occurs more than once. It has no title or page header, to save paper.
- The `misc` category always exists and cannot be renamed or deleted. Deleting a category moves its items to `misc`; deleting a store sets its items' `store_id` to NULL, shown as "Unassigned".
- Item names are unique per store, case-insensitively. Only `create_item` checks this; there is no database constraint and `update_item` does not check.

### Item forms and redirects

Item tables on the dashboard, inventory and store/category pages share `templates/_item_rows.html`, and the add/edit/delete item modals live in `base.html`. Edit and delete buttons carry their values in `data-*` attributes, which `app.js` copies into the modal. A new item field therefore touches the row partial, both modals, `app.js`, the create/edit routes and the service functions.

Item forms post `return_to` (an endpoint name) and `return_query` so that `item_redirect()` can return to the same filtered view. Store and category pages (`store_items`, `category_items`, both rendered by `scoped_items_page()`) also need `scope_id` in that query, or the redirect falls back to the dashboard.

### Front end

- `POST /items` and `POST /items/<id>/{edit,quantity,delete}` return JSON when `Accept: application/json` is sent, and otherwise flash and redirect. Keep both paths working, and do not `flash()` on the JSON path or the message appears on a later page.
- After a change, `refreshInventory()` re-fetches the current page and replaces `.inventory-panel` (on the dashboard: `.stat-grid`, `.lookup-panel .table-wrap` and `.stores-panel`) while keeping the scroll position; other tabs are told through `BroadcastChannel` and `localStorage`. Clearing a search similarly swaps `.alphabet`, `.table-wrap` and `.table-footer`. Because of this, handlers for row content must be delegated from `document`, and those class names are load-bearing.
- `autocomplete.js` is the generic widget; `inventory.js` attaches it to `[data-inventory-autocomplete]` elements and re-attaches it on the `pantrypilot:inventory-refreshed` event. `data-suggestions-url` scopes suggestions to a store or category.
