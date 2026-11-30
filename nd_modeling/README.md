# ND Modeling

Python classes are in matching PascalCase modules; package folders use snake_case.
The app has 28 selectable model types in seven menus.

## Run

From the nd_modeling directory:
```bash
/home/donkarlo/phd-venv/bin/python -m src
/home/donkarlo/phd-venv/bin/python -m src /path/to/database.sqlite3
/home/donkarlo/phd-venv/bin/python -m unittest discover -s tests -v
```

Requirements: PySide6, NetworkX, Python SQLite (tested 3.31.1).
Compile TikZ with LuaLaTeX: lualatex diagram.tex.

## Relational editor

- Open SQLite loads tables, fields, primary keys, foreign keys and indexes.
- Export TikZ creates a standalone diagram plus lossless schema metadata.
- Open TikZ restores metadata and offline edit history.
- Import visual TikZ reconstructs a new approximate schema from supported tabular
  nodes and labelled FK arrows, even without metadata. Arbitrary TikZ is not a
  schema language. Ambiguous composite keys, unsupported drawing formats and
  expression indexes are rejected; defaults, hidden constraints and triggers
  cannot be inferred. Use Open TikZ for lossless roundtrips.
- Double-click a table or field to rename. Add table/field/index/FK field.
- Advanced: add FK to existing fields (including composite FKs), remove FK,
  set ON DELETE/UPDATE actions, change field type, drop field/table/index.
- Foreign key dependencies, view validity, rollback and schema conflicts are checked.
  The migration engine rebuilds tables for SQLite 3.31; it retains writable columns,
  rowids where accessible, indexes, triggers and AUTOINCREMENT sequence. It rejects
  unsupported or dependent operations rather than silently dropping constraints.
- Destructive live operations and offline destructive changes applied to a live DB
  create a local sibling .nd-backup-* file. SQLite type affinity may convert values;
  review backups before discarding them.
- Live changes commit immediately; after choosing a TikZ destination, it is updated
  automatically. Offline changes are stored in the selected document and applied to
  a matching database atomically. New databases are created without overwriting.
- SQLiteAdapter implements DatabaseAdapter. PostgreSQL/MySQL remain future adapters,
  per the initial SQLite-only scope. No server integration has been tested.

## Other models

The remaining 27 classes extend GraphModel and specify typed nodes and relationships.
All are accessible in the main window's tabbed UI. Add/edit/delete elements, inspect
the element tree, zoom, auto-layout, save/load JSON, and export/load metadata-bearing
TikZ. Save first to activate autosave. Petri net edges are checked for place/transition
alternation. These are general-purpose diagram editors with domain-specific palettes,
not full UML/BPMN/SysML/OWL standard implementations or mathematical simulators.
Sequence/timing diagrams use the generic graph layout rather than timeline semantics.

## Validation

Nine unit tests include all 27 general model JSON/TikZ roundtrips, SQLite migrations,
existing data, FK checks, conflicting schemas, rollback, backups and visual import.
Qt was tested offscreen, including all 27 tabs and relational double-click rename;
sample TikZ documents compiled with LuaLaTeX.

For important production databases, use a test copy first. A database commit and a
separate TikZ file write cannot be atomic together; the editor reports save errors.

## Canvas navigation

Ctrl + mouse wheel zooms around the mouse pointer on all diagram canvases.
Ordinary scrolling is unchanged. Toolbar zoom uses the same bounded zoom logic.
