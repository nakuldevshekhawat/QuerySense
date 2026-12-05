"""AST-based SQL validation and security enforcement module."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

import sqlglot
from sqlglot import exp
import sqlparse


FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "TRUNCATE",
    "CREATE",
    "REPLACE",
    "MERGE",
    "ATTACH",
    "DETACH",
    "PRAGMA",
    "VACUUM",
    "REINDEX",
    "GRANT",
    "REVOKE",
    "EXEC",
    "EXECUTE",
    "CALL",
    "COPY",
    "LOAD",
}

FORBIDDEN_TABLES = {
    "sqlite_master",
    "sqlite_temp_master",
    "sqlite_schema",
    "sqlite_temp_schema",
    "sqlite_sequence",
    "information_schema",
    "pg_catalog",
}

FORBIDDEN_AST_TYPES = tuple(
    t
    for t in (
        getattr(exp, "Insert", None),
        getattr(exp, "Update", None),
        getattr(exp, "Delete", None),
        getattr(exp, "Drop", None),
        getattr(exp, "Alter", None),
        getattr(exp, "Create", None),
        getattr(exp, "Merge", None),
        getattr(exp, "Pragma", None),
        getattr(exp, "Command", None),
        getattr(exp, "TruncateTable", None),
        getattr(exp, "Grant", None),
        getattr(exp, "Revoke", None),
    )
    if t is not None
)


@dataclass
class ValidationResult:
    """Result of validating and sanitizing an SQL query."""

    is_valid: bool
    sanitized_sql: str = ""
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    referenced_tables: list[str] = field(default_factory=list)
    referenced_columns: list[str] = field(default_factory=list)
    applied_limit: bool = False


class SQLValidator:
    """Enforces read-only, single-statement, schema-grounded SQL execution."""

    def __init__(
        self,
        valid_schema: dict[str, set[str]],
        dialect: str = "sqlite",
        max_rows: int = 500,
    ) -> None:
        self.valid_schema = {k.lower(): {c.lower() for c in v} for k, v in valid_schema.items()}
        self.dialect = dialect
        self.max_rows = max(1, int(max_rows))

    def validate(self, sql: str) -> ValidationResult:
        """Validate SQL syntax, read-only safety, single-statement rule, and schema refs."""
        if not sql or not sql.strip():
            return ValidationResult(is_valid=False, errors=["SQL query is empty."])

        cleaned = self._strip_markdown_fences(sql).strip()
        # Strip trailing single semicolon safely before parsing
        cleaned_no_semi = cleaned.rstrip().rstrip(";").strip()
        if not cleaned_no_semi:
            return ValidationResult(is_valid=False, errors=["SQL query is empty."])

        # 1. Defense-in-depth multi-statement check via sqlparse
        statements = [s for s in sqlparse.split(cleaned) if s and s.strip() and s.strip() != ";"]
        if len(statements) > 1:
            return ValidationResult(
                is_valid=False,
                errors=["Multiple SQL statements are not permitted. Only a single SELECT statement is allowed."],
            )

        # 2. Keyword sanity check on top-level command
        first_token_match = re.match(r"^\s*(?:--[^\n]*\n\s*|/\*[\s\S]*?\*/\s*)*([A-Za-z_]+)", cleaned_no_semi)
        if first_token_match:
            first_kw = first_token_match.group(1).upper()
            if first_kw in FORBIDDEN_KEYWORDS:
                return ValidationResult(
                    is_valid=False,
                    errors=[f"Destructive or non-read-only operation '{first_kw}' is blocked. Only SELECT queries are allowed."],
                )

        # 3. Parse AST with sqlglot
        try:
            parsed_list = sqlglot.parse(cleaned_no_semi, read=self.dialect)
        except Exception as exc:
            return ValidationResult(
                is_valid=False,
                errors=[f"SQL syntax error: {exc}"],
            )

        parsed_list = [node for node in parsed_list if node is not None]
        if len(parsed_list) != 1:
            return ValidationResult(
                is_valid=False,
                errors=["Expected a single valid SQL SELECT statement."],
            )

        root = parsed_list[0]

        # 4. Ensure root is SELECT / UNION / WITH-SELECT and no forbidden AST nodes exist anywhere
        if not isinstance(root, (exp.Select, exp.Union, exp.Intersect, exp.Except, exp.Subquery)):
            return ValidationResult(
                is_valid=False,
                errors=[f"Unauthorized SQL statement type '{type(root).__name__}'. Only SELECT queries are permitted."],
            )

        for node in root.walk():
            if isinstance(node, FORBIDDEN_AST_TYPES):
                return ValidationResult(
                    is_valid=False,
                    errors=[f"Unauthorized operation '{type(node).__name__}' detected in query. Only read-only SELECT queries are allowed."],
                )

        # Check raw keyword boundaries outside single-quoted string literals
        stripped_literals = re.sub(r"'([^']|'')*'", "''", cleaned_no_semi)
        for kw in FORBIDDEN_KEYWORDS:
            if re.search(rf"\b{kw}\b", stripped_literals, re.IGNORECASE):
                return ValidationResult(
                    is_valid=False,
                    errors=[f"Blocked SQL keyword '{kw}'. Only read-only SELECT queries are allowed."],
                )

        # 5. Validate table and column references against actual schema
        errors, ref_tables, ref_cols = self._validate_schema_references(root)
        if errors:
            return ValidationResult(
                is_valid=False,
                errors=errors,
                referenced_tables=ref_tables,
                referenced_columns=ref_cols,
            )

        # 6. Enforce row limit
        warnings: list[str] = []
        applied_limit = False
        root, applied_limit, limit_warning = self._enforce_limit(root)
        if limit_warning:
            warnings.append(limit_warning)

        sanitized_sql = root.sql(dialect=self.dialect, pretty=True)
        return ValidationResult(
            is_valid=True,
            sanitized_sql=sanitized_sql,
            warnings=warnings,
            referenced_tables=ref_tables,
            referenced_columns=ref_cols,
            applied_limit=applied_limit,
        )

    def _validate_schema_references(
        self, root: exp.Expression
    ) -> tuple[list[str], list[str], list[str]]:
        errors: list[str] = []

        # Collect CTE names
        cte_names: set[str] = set()
        for cte in root.find_all(exp.CTE):
            alias = cte.alias_or_name
            if alias:
                cte_names.add(alias.lower())

        # Collect table references and alias -> table mappings
        alias_to_table: dict[str, str] = {}
        referenced_tables: list[str] = []

        for tbl in root.find_all(exp.Table):
            tbl_name = (tbl.name or "").strip().lower()
            if not tbl_name:
                continue

            if tbl_name in FORBIDDEN_TABLES:
                errors.append(f"Access to system table '{tbl.name}' is prohibited.")
                continue

            if tbl_name in cte_names:
                alias = (tbl.alias or tbl_name).lower()
                alias_to_table[alias] = f"__cte__:{tbl_name}"
                continue

            if tbl_name not in self.valid_schema:
                errors.append(f"Unknown table '{tbl.name}'. Available tables: {', '.join(sorted(self.valid_schema))}.")
                continue

            if tbl_name not in referenced_tables:
                referenced_tables.append(tbl_name)

            alias_to_table[tbl_name] = tbl_name
            if tbl.alias:
                alias_to_table[tbl.alias.lower()] = tbl_name

        # Collect SELECT aliases (e.g., SUM(x) AS total_spent) so ORDER BY / GROUP BY can reference them
        select_aliases: set[str] = set()
        for alias_node in root.find_all(exp.Alias):
            if alias_node.alias:
                select_aliases.add(alias_node.alias.lower())

        referenced_columns: list[str] = []
        valid_cols_across_ref_tables: set[str] = set()
        for tbl_name in referenced_tables:
            valid_cols_across_ref_tables.update(self.valid_schema.get(tbl_name, set()))

        for col in root.find_all(exp.Column):
            col_name = (col.name or "").strip()
            if not col_name or col_name == "*":
                continue
            col_lower = col_name.lower()
            tbl_qual = (col.table or "").strip().lower()

            if tbl_qual:
                resolved = alias_to_table.get(tbl_qual)
                if resolved is None:
                    errors.append(f"Unknown table or alias '{col.table}' in column '{col.table}.{col_name}'.")
                    continue
                if resolved.startswith("__cte__:"):
                    continue
                if col_lower not in self.valid_schema.get(resolved, set()):
                    errors.append(
                        f"Column '{col_name}' does not exist in table '{resolved}'."
                    )
                    continue
                qual_ref = f"{resolved}.{col_lower}"
                if qual_ref not in referenced_columns:
                    referenced_columns.append(qual_ref)
            else:
                if col_lower in select_aliases:
                    continue
                if cte_names and not referenced_tables:
                    continue
                if referenced_tables and col_lower not in valid_cols_across_ref_tables:
                    # Allow CTE-defined column names if CTEs are present
                    if not cte_names:
                        errors.append(
                            f"Column '{col_name}' does not exist in referenced table(s): {', '.join(referenced_tables)}."
                        )
                        continue
                if col_lower not in referenced_columns:
                    referenced_columns.append(col_lower)

        return errors, referenced_tables, referenced_columns

    def _enforce_limit(self, root: exp.Expression) -> tuple[exp.Expression, bool, Optional[str]]:
        """Ensure outer query has a LIMIT <= max_rows."""
        target = root
        if isinstance(target, exp.Select):
            existing_limit = target.args.get("limit")
            if existing_limit is None:
                return target.limit(self.max_rows), True, f"Applied safety limit of {self.max_rows} rows."
            limit_expr = existing_limit.expression
            if isinstance(limit_expr, exp.Literal) and limit_expr.is_int:
                val = int(limit_expr.this)
                if val > self.max_rows:
                    target.set("limit", exp.Limit(expression=exp.Literal.number(self.max_rows)))
                    return target, True, f"Clamped LIMIT from {val} to {self.max_rows} rows."
        return target, False, None

    @staticmethod
    def _strip_markdown_fences(sql: str) -> str:
        match = re.search(r"```(?:sql)?\s*([\s\S]*?)```", sql, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return sql
