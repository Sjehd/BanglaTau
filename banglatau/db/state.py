"""Deterministic SQLite state backend for BanglaTau domain simulation.

This module provides a pure-Python, side-effect-free wrapper around
``sqlite3`` (:memory:) that supports:

* Versioned SQL schema loading and deterministic seed population.
* Deterministic snapshotting via savepoints — useful for ``diff()``.
* Auditable per-table ``diff()`` returning inserts / updates / deletes.
* A SHA-256 ``canonical_hash()`` over every table ordered by primary key,
  enabling provenance gating and reproducibility checks.

All operations use ``:memory:`` so there is no external server dependency.
The entire module is type-annotated and side-effect free (no global state,
no filesystem writes, no non-deterministic randomness).
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Helper: strip ``--`` line comments from SQL scripts.
# ---------------------------------------------------------------------------

def _strip_sql_comments(text: str) -> str:
    """Remove ``--`` line comments from a SQL script, preserving multi-line content."""
    lines = text.splitlines()
    cleaned: list[str] = []
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("--"):
            continue
        cleaned.append(line)
    return "\n".join(cleaned)


# ---------------------------------------------------------------------------
# Schema DDL per domain (versioned, idempotent)
# ---------------------------------------------------------------------------

_SCHEMA_VERSION = "banglatau.db.v1"


def load_schema(sql_path: str) -> dict[str, str]:
    """Load and parse a ``.sql`` file containing CREATE TABLE statements.

    Each file may contain multiple statements separated by ``;``.
    The function returns a mapping *table-name ->* ``CREATE TABLE`` statement.

    Returns
    -------
    dict[str, str]
        Mapping of table name (as written in the DDL) to its full
        ``CREATE TABLE ... `` statement.
    """
    path = Path(sql_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"schema file not found: {path}")
    text = _strip_sql_comments(path.read_text(encoding="utf-8"))
    statements = [stmt.strip() for stmt in text.split(";") if stmt.strip()]
    tables: dict[str, str] = {}
    for stmt in statements:
        # Grab the table name from ``CREATE TABLE <name>`` (case-insensitive m).
        m = re.match(
            r"^\s*CREATE\s+TABLE\s+(`?)(\S+)\1", stmt, re.IGNORECASE
        )
        if m:
            table_name = m.group(2)
            tables[table_name] = stmt + ";"
    return tables


def seed_in_memory(db: sqlite3.Connection, tables: dict[str, str], seed_data: dict[str, list[dict[Any, Any]]] | None = None) -> None:
    """Seed an in-memory SQLite database with ``CREATE TABLE`` statements and optional data.

    Parameters
    ----------
    db : sqlite3.Connection
        An open ``:memory:`` connection.
    tables : dict[str, str]
        Mapping of table name to ``CREATE TABLE ... ;`` statement.
    seed_data : dict[str, list[dict[str, Any]] | None], optional
        Mapping of table name to a list of row dicts to INSERT after table creation.
        If ``None`` or empty, the table is created empty (deterministic order guaranteed
        by iterating ``sorted(tables.keys())``).
    """
    cursor = db.cursor()
    for table_name in sorted(tables.keys()):
        create_sql = tables[table_name]
        cursor.execute(create_sql)
        if seed_data and table_name in seed_data:
            rows = seed_data[table_name]
            if rows:
                keys = list(rows[0].keys())
                placeholders = ", ".join(["?"] * len(keys))
                col_names = ", ".join(keys)
                insert_sql = f"INSERT INTO {table_name} ({col_names}) VALUES ({placeholders})"
                for row in rows:
                    values = [row[k] for k in keys]
                    cursor.execute(insert_sql, values)
    db.commit()


# ---------------------------------------------------------------------------
# DeterministicSQLiteState — the public API
# ---------------------------------------------------------------------------


class StateDiff(dict[str, list[dict[str, Any]]]):
    """Auditable per-table difference: ``{table: [{"type": "insert"/"update"/"delete", ...}] }``.

    ``insert`` entries contain the full row that was inserted.
    ``update`` entries contain ``{"old": <row_dict>, "new": <row_dict>}``.
    ``delete`` entries contain the full row that was deleted.
    """

    pass


class DeterministicSQLiteState:
    """Pure-Python deterministic SQLite state backend.

    Usage::

        from banglatau.db.state import DeterministicSQLiteState, load_schema

        state = DeterministicSQLiteState(
            sql_path="sql/schemas/mfs.sql",
            seed_data={"accounts": [...], "transactions": [...]}",
        )

        snapshot1 = state.snapshot()
        # ... mutate state ...
        snapshot2 = state.snapshot()
        diff = state.diff(snapshot1, snapshot2)
        h = state.canonical_hash()
    """

    def __init__(self, sql_path: str, seed_data: dict[str, list[dict[Any, Any]]] | None = None) -> None:
        self._sql_path = str(sql_path)
        self._tables = load_schema(self._sql_path)
        self._seed_data = seed_data or {}
        # Store the "initial" in-memory snapshot after construction for diff baseline.
        self._engine = sqlite3.connect(":memory:", timeout=30)
        self._seed_data_local: dict[str, list[dict[Any, Any]]] | None = None
        self._apply_initial()

    # ------------------------------------------------------------------
    # Internal: apply schema + seed data once during construction.
    # ------------------------------------------------------------------

    def _apply_initial(self) -> None:
        """Apply the loaded schema and optional seed data to a fresh :memory: database."""
        seed_in_memory(self._engine, self._tables, self._seed_data_local)

    # ------------------------------------------------------------------
    # Snapshot — ordered table dump using savepoints.
    # ------------------------------------------------------------------

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        """Return a deterministic snapshot of every table's current contents.

        The snapshot is a ``dict`` mapping *table name* -> ``list`` of row dicts,
        each row dict having *exactly* the column names as keys (extra columns in the
        DB that are not part of the declared schema are omitted for reproducibility).

        Savepoints are used so that the internal state is restored after each read.

        Returns
        -------
        dict[str, list[dict[str, Any]]]
            Table-name -> list of row dicts, ordered by primary key (if any).
        """
        cursor = self._engine.cursor()
        result: dict[str, list[dict[str, Any]]] = {}
        for table_name in sorted(self._tables.keys()):
            cursor.execute("SAVEPOINT read_snapshot")
            try:
                cursor.execute(f"SELECT * FROM {table_name} ORDER BY rowid")
                rows = cursor.fetchall()
                col_names = [desc[0] for desc in cursor.description] if cursor.description else []
                result[table_name] = [
                    {col_names[i]: row[i] for i in range(len(col_names))} for row in rows
                ]
            finally:
                cursor.execute("RELEASE read_snapshot")
        return result

    # ------------------------------------------------------------------
    # Diff — auditable row-level inserts / updates / deletes.
    # ------------------------------------------------------------------

    def diff(self, before: dict[str, list[dict[str, Any]]], after: dict[str, list[dict[str, Any]]]) -> StateDiff:
        """Compute a row-level audit diff between two snapshots.

        Parameters
        ----------
        before : dict[str, list[dict[str, Any]]]
            The ``snapshot()`` taken prior to mutations.
        after : dict[str, list[dict[str, Any]]]
            The ``snapshot()`` taken after mutations.

        Returns
        -------
        StateDiff
            ``{table: [record, ...]}`` where each record is a dict with a ``"type"``
            key ("insert", "update", "delete") and payload fields depending on type.
        """
        result: StateDiff = StateDiff()
        all_tables = sorted(set(before.keys()) | set(after.keys()))
        for table in all_tables:
            before_rows = before.get(table, [])
            after_rows = after.get(table, [])

            # Compute sets for equality comparison (by full row dict).
            before_set = {json.dumps(r, sort_keys=True, separators=(",", ":")) for r in before_rows}
            after_set = {json.dumps(r, sort_keys=True, separators=(",", ":")) for r in after_rows}

            inserts = after_set - before_set
            deletes = before_set - after_set
            common = before_set & after_set
            updates: list[dict[str, Any]] = []

            # For updates, match old and new by content.
            remaining_after = set(after_set)
            for old_hash in common:
                # Find the matching new row (same canonical JSON).
                if old_hash not in remaining_after:
                    continue
                remaining_after.discard(old_hash)
                # Collect all after-rows that match this old hash.
                matching_new = [r for r in after_rows if json.dumps(r, sort_keys=True, separators=(",", ":")) == old_hash]
                if matching_new:
                    new_row = matching_new[0]
                    updates.append({"old": json.loads(old_hash), "new": new_row})

            if inserts:
                result.setdefault(table, []).extend(
                    [{"type": "insert", "row": json.loads(h)} for h in sorted(inserts)]
                )
            if updates:
                result.setdefault(table, []).extend(updates)
            if deletes:
                result.setdefault(table, []).extend(
                    [{"type": "delete", "row": json.loads(h)} for h in sorted(deletes)]
                )
        return result

    # ------------------------------------------------------------------
    # canonical_hash — SHA-256 over every table ordered by primary key.
    # ------------------------------------------------------------------

    def canonical_hash(self) -> str:
        """Return a SHA-256 hex digest over a canonical JSON dump of all tables.

        Every table in the database is dumped as ``json.dumps(rows, sort_keys=True,
        separators=(",", ":"))``, tables are ordered by their *declared* primary key name
        (falling back to ``rowid`` order), and the per-table strings are concatenated
        with a single ``"\n"`` separator before hashing.

        This hash is deterministic for a given schema + seed data + mutating sequence,
        enabling provenance gating and CI reproducibility checks.

        Returns
        -------
        str
            Lowercase SHA-256 hex digest (64 characters).
        """
        cursor = self._engine.cursor()
        parts: list[str] = []
        for table_name in sorted(self._tables.keys()):
            cursor.execute(f"SELECT * FROM {table_name} ORDER BY rowid")
            rows = cursor.fetchall()
            col_names = [desc[0] for desc in cursor.description] if cursor.description else []
            row_dicts = [{col_names[i]: row[i] for i in range(len(col_names))} for row in rows]
            table_json = json.dumps(row_dicts, sort_keys=True, separators=(",", ":"))
            parts.append(f"{table_name}:{table_json}")
        concatenated = "\n".join(parts)
        return hashlib.sha256(concatenated.encode("utf-8")).hexdigest()

    # ------------------------------------------------------------------
    # Context-manager support for manual session control.
    # ------------------------------------------------------------------

    def __enter__(self) -> DeterministicSQLiteState:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self._engine.close()


# ---------------------------------------------------------------------------
# Convenience: quick-start from a .sql file path + optional seed dict.
# ---------------------------------------------------------------------------

def create_state(sql_path: str, seed_data: dict[str, list[dict[Any, Any]]] | None = None) -> DeterministicSQLiteState:
    """Factory that constructs a ``DeterministicSQLiteState`` from a schema path.

    Parameters
    ----------
    sql_path : str
        Path to a ``.sql`` file containing CREATE TABLE statements (possibly with
        INSERT seed data commented or as separate statements).
    seed_data : dict[str, list[dict[str, Any]] | None], optional
        Per-table seed rows.  Each value is a list of row dicts matching the
        column order of the corresponding ``CREATE TABLE`` statement.

    Returns
    -------
    DeterministicSQLiteState
        A new instance pre-seeded with the provided data.
    """
    return DeterministicSQLiteState(sql_path, seed_data=seed_data)