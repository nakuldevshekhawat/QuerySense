"""Database schema inspection utilities using SQLAlchemy Inspector."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import pandas as pd
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


@dataclass
class ColumnInfo:
    name: str
    data_type: str
    nullable: bool
    primary_key: bool = False
    foreign_key: str | None = None


@dataclass
class TableSchema:
    name: str
    columns: list[ColumnInfo] = field(default_factory=list)
    primary_keys: list[str] = field(default_factory=list)
    foreign_keys: list[dict[str, Any]] = field(default_factory=list)
    row_count: int = 0


class SchemaInspector:
    """Inspects database tables, columns, keys, relationships, counts, and samples."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def get_table_names(self) -> list[str]:
        """Return sorted list of table names in the database."""
        inspector = inspect(self.engine)
        return sorted(inspector.get_table_names())

    def get_table_schema(self, table_name: str) -> TableSchema:
        """Inspect columns, primary keys, foreign keys, and row count for one table."""
        inspector = inspect(self.engine)
        pk_info = inspector.get_pk_constraint(table_name)
        pk_cols = list(pk_info.get("constrained_columns") or [])
        fk_list = inspector.get_foreign_keys(table_name)

        fk_lookup: dict[str, str] = {}
        formatted_fks: list[dict[str, Any]] = []
        for fk in fk_list:
            constrained = fk.get("constrained_columns") or []
            referred_table = fk.get("referred_table") or ""
            referred_cols = fk.get("referred_columns") or []
            for idx, col in enumerate(constrained):
                ref_col = referred_cols[idx] if idx < len(referred_cols) else ""
                target = f"{referred_table}.{ref_col}" if ref_col else referred_table
                fk_lookup[col] = target
                formatted_fks.append(
                    {
                        "column": col,
                        "referred_table": referred_table,
                        "referred_column": ref_col,
                    }
                )

        columns: list[ColumnInfo] = []
        for col in inspector.get_columns(table_name):
            col_name = col["name"]
            columns.append(
                ColumnInfo(
                    name=col_name,
                    data_type=str(col["type"]),
                    nullable=bool(col.get("nullable", True)),
                    primary_key=col_name in pk_cols,
                    foreign_key=fk_lookup.get(col_name),
                )
            )

        with self.engine.connect() as conn:
            row_count = int(
                conn.execute(text(f'SELECT COUNT(*) FROM "{table_name}"')).scalar_one()
            )

        return TableSchema(
            name=table_name,
            columns=columns,
            primary_keys=pk_cols,
            foreign_keys=formatted_fks,
            row_count=row_count,
        )

    def get_full_schema(self) -> list[TableSchema]:
        """Return TableSchema objects for all tables in the database."""
        return [self.get_table_schema(name) for name in self.get_table_names()]

    def get_total_records(self) -> int:
        """Return total number of records across all tables."""
        return sum(table.row_count for table in self.get_full_schema())

    def get_relationships(self) -> list[dict[str, str]]:
        """Return all foreign-key relationships across tables."""
        rels: list[dict[str, str]] = []
        for table in self.get_full_schema():
            for fk in table.foreign_keys:
                rels.append(
                    {
                        "from_table": table.name,
                        "from_column": fk["column"],
                        "to_table": fk["referred_table"],
                        "to_column": fk["referred_column"],
                    }
                )
        return rels

    def get_sample_rows(self, table_name: str, limit: int = 10) -> pd.DataFrame:
        """Return sample rows from the given table safely."""
        valid_tables = set(self.get_table_names())
        if table_name not in valid_tables:
            raise ValueError(f"Unknown table: {table_name}")
        safe_limit = max(1, min(100, int(limit)))
        query = text(f'SELECT * FROM "{table_name}" LIMIT :lim')
        with self.engine.connect() as conn:
            return pd.read_sql_query(query, conn, params={"lim": safe_limit})

    def get_valid_tables_and_columns(self) -> dict[str, set[str]]:
        """Return mapping of lowercase table_name -> set of lowercase column names."""
        mapping: dict[str, set[str]] = {}
        for table in self.get_full_schema():
            mapping[table.name.lower()] = {col.name.lower() for col in table.columns}
        return mapping

    def get_schema_prompt_text(self) -> str:
        """Build a concise, accurate schema specification for LLM prompts."""
        tables = self.get_full_schema()
        lines: list[str] = ["DATABASE SCHEMA:"]
        for table in tables:
            lines.append(f"\nTable: {table.name} ({table.row_count} rows)")
            for col in table.columns:
                flags: list[str] = []
                if col.primary_key:
                    flags.append("PK")
                if col.foreign_key:
                    flags.append(f"FK -> {col.foreign_key}")
                flag_str = f" [{', '.join(flags)}]" if flags else ""
                lines.append(f"  - {col.name}: {col.data_type}{flag_str}")

        rels = self.get_relationships()
        if rels:
            lines.append("\nRELATIONSHIPS:")
            for r in rels:
                lines.append(
                    f"  - {r['from_table']}.{r['from_column']} -> {r['to_table']}.{r['to_column']}"
                )

        # Include actual categorical domain values so the LLM uses accurate string filters
        domain_hints = self._get_categorical_hints()
        if domain_hints:
            lines.append("\nKNOWN DOMAIN VALUES:")
            lines.extend(domain_hints)

        return "\n".join(lines)

    def _get_categorical_hints(self) -> list[str]:
        """Fetch small distinct value sets for categorical columns when present."""
        hints: list[str] = []
        targets = [
            ("orders", "status"),
            ("products", "category"),
            ("payments", "payment_method"),
            ("payments", "payment_status"),
            ("customers", "city"),
        ]
        valid = self.get_valid_tables_and_columns()
        with self.engine.connect() as conn:
            for table, col in targets:
                if table in valid and col in valid[table]:
                    rows = conn.execute(
                        text(
                            f'SELECT DISTINCT "{col}" FROM "{table}" '
                            f'WHERE "{col}" IS NOT NULL ORDER BY "{col}" LIMIT 15'
                        )
                    ).fetchall()
                    vals = [str(r[0]) for r in rows]
                    if vals:
                        hints.append(f"  - {table}.{col}: {', '.join(vals)}")
        return hints
