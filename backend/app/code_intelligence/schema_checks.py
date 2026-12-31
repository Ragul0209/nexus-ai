"""Relationships and possible problems of a database schema.

These are fixed rules, so the same schema always gives the same result.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

from app.code_intelligence.schema_parser import (
    ForeignKey,
    Schema,
    SqlDialect,
    Table,
)


class RelationshipKind(StrEnum):
    ONE_TO_ONE = "one-to-one"
    MANY_TO_ONE = "many-to-one"
    MANY_TO_MANY = "many-to-many"  # through a table in between


@dataclass(frozen=True)
class Relationship:
    kind: RelationshipKind
    from_table: str
    from_columns: tuple[str, ...]
    to_table: str
    to_columns: tuple[str, ...]
    is_optional: bool  # the reference can be empty (NULL)
    through: str | None = None  # many-to-many only


class Severity(StrEnum):
    PROBLEM = "problem"  # wrong, or will cause trouble
    HINT = "hint"  # can be right; worth a look


@dataclass(frozen=True)
class Finding:
    severity: Severity
    rule: str
    table: str
    columns: tuple[str, ...]
    message: str


_MONEY = re.compile(
    r"(^|_)(price|amount|cost|total|balance|salary|fee|tax|discount)(_|$)", re.IGNORECASE
)
_INEXACT = {"FLOAT", "DOUBLE"}
# Different words for types that fit together.
_SAME_KIND = {
    "SERIAL": "INT",
    "BIGSERIAL": "BIGINT",
    "SMALLSERIAL": "SMALLINT",
    "VARCHAR": "TEXT",
    "CHAR": "TEXT",
}


def find_relationships(schema: Schema) -> list[Relationship]:
    """Only foreign keys that lead to a table in the text."""
    relationships = []
    for table in schema.tables:
        direct = []
        for key in table.foreign_keys:
            target = schema.table(key.table)
            if target is None:
                continue
            columns = [table.column(name) for name in key.columns]
            direct.append(
                Relationship(
                    RelationshipKind.ONE_TO_ONE
                    if _is_unique(table, key.columns)
                    else RelationshipKind.MANY_TO_ONE,
                    table.name,
                    key.columns,
                    target.name,
                    key.target_columns or target.primary_key,
                    is_optional=any(c is not None and c.nullable for c in columns),
                )
            )
        relationships += direct
        if len(direct) == 2 and len(table.foreign_keys) == 2:
            first, second = direct
            both = _names(first.from_columns) | _names(second.from_columns)
            # Every pair exists once, and each side alone can repeat.
            if any(_names(key) == both for key in _unique_keys(table)) and all(
                item.kind == RelationshipKind.MANY_TO_ONE for item in direct
            ):
                relationships.append(
                    Relationship(
                        RelationshipKind.MANY_TO_MANY,
                        first.to_table,
                        first.to_columns,
                        second.to_table,
                        second.to_columns,
                        is_optional=True,
                        through=table.name,
                    )
                )
    return relationships


def find_problems(schema: Schema) -> list[Finding]:
    """Problems first."""
    findings = [
        Finding(
            Severity.PROBLEM, "repeated_table", name, (),
            "The text creates this table twice. Only the first one was analysed.",
        )
        for name in schema.repeated
    ]
    for table in schema.tables:
        findings += _check_primary_key(table)
        for key in table.foreign_keys:
            findings += _check_foreign_key(schema, table, key)
        findings += _check_missing_references(schema, table)
        findings += _check_money(table)
        findings += _check_repeated_indexes(table)
    return sorted(findings, key=lambda finding: finding.severity != Severity.PROBLEM)


def _check_primary_key(table: Table) -> Iterator[Finding]:
    if not table.primary_key:
        yield Finding(
            Severity.PROBLEM, "no_primary_key", table.name, (),
            "The table has no primary key, so a row cannot be named reliably.",
        )


def _check_foreign_key(
    schema: Schema, table: Table, key: ForeignKey
) -> Iterator[Finding]:
    def finding(severity: Severity, rule: str, message: str) -> Finding:
        return Finding(severity, rule, table.name, key.columns, message)

    unknown = [name for name in key.columns if table.column(name) is None]
    if unknown:
        yield finding(
            Severity.PROBLEM, "unknown_column",
            f"The foreign key uses {', '.join(unknown)}, which the table does not have.",
        )
        return
    # MySQL makes this index by itself.
    if schema.dialect != SqlDialect.MYSQL and not _has_index(table, key.columns):
        yield finding(
            Severity.HINT, "foreign_key_without_index",
            f"There is no index that starts with {', '.join(key.columns)}. Finding "
            f"the rows of one {key.table} entry, and deleting it, can be slow.",
        )

    target = schema.table(key.table)
    if target is None:
        yield finding(
            Severity.HINT, "table_not_in_text",
            f"The referenced table {key.table} is not in the text, "
            "so this key could not be checked.",
        )
        return
    target_columns = key.target_columns or target.primary_key
    if len(target_columns) != len(key.columns):
        yield finding(
            Severity.PROBLEM, "different_column_count",
            f"The key has {len(key.columns)} column(s), "
            f"but refers to {len(target_columns)} in {target.name}.",
        )
        return
    missing = [name for name in target_columns if target.column(name) is None]
    if missing:
        yield finding(
            Severity.PROBLEM, "unknown_column",
            f"The table {target.name} has no column {', '.join(missing)}.",
        )
        return
    wanted = _names(target_columns)
    if not any(_names(unique) == wanted for unique in _unique_keys(target)):
        yield finding(
            Severity.PROBLEM, "target_not_unique",
            f"{target.name} ({', '.join(target_columns)}) is neither a primary key "
            "nor unique, so the key could mean several rows.",
        )
    if schema.dialect == SqlDialect.SQLITE:
        return  # its types are only suggestions
    for name, target_name in zip(key.columns, target_columns, strict=True):
        own, other = table.column(name), target.column(target_name)
        if _comparable(own.kind) != _comparable(other.kind):
            yield finding(
                Severity.PROBLEM, "different_types",
                f"{name} is {own.type}, but {target.name}.{target_name} is {other.type}.",
            )


def _check_missing_references(schema: Schema, table: Table) -> Iterator[Finding]:
    """user_id without a foreign key, although there is a table "users"."""
    used = {name.lower() for key in table.foreign_keys for name in key.columns}
    for column in table.columns:
        name = column.name.lower()
        if not name.endswith("_id") or name in used:
            continue
        word = name.removesuffix("_id")
        names = [word, f"{word}s", f"{word}es"]
        if word.endswith("y"):
            names.append(f"{word[:-1]}ies")
        for candidate in names:
            target = schema.table(candidate)
            if target is not None and target is not table:
                yield Finding(
                    Severity.HINT, "maybe_missing_foreign_key", table.name,
                    (column.name,),
                    f"{column.name} looks like a reference to {target.name}, but there "
                    "is no foreign key. The database will not check it.",
                )
                break


def _check_money(table: Table) -> Iterator[Finding]:
    for column in table.columns:
        if column.kind in _INEXACT and _MONEY.search(column.name):
            yield Finding(
                Severity.HINT, "inexact_money", table.name, (column.name,),
                f"{column.type} cannot store values like 0.10 exactly. "
                "If this is money, use NUMERIC.",
            )


def _check_repeated_indexes(table: Table) -> Iterator[Finding]:
    seen = {tuple(name.lower() for name in key) for key in [table.primary_key] if key}
    for index in table.indexes:
        columns = tuple(name.lower() for name in index.columns)
        if not index.is_complete:
            continue
        if columns in seen:
            yield Finding(
                Severity.HINT, "repeated_index", table.name, index.columns,
                f"The index {index.name or ''} has the same columns as the primary "
                "key or another index. It only makes writing slower.",
            )
        seen.add(columns)


def _has_index(table: Table, columns: tuple[str, ...]) -> bool:
    """The columns must come first in the index, in any order."""
    ordered = [table.primary_key, *table.unique_keys]
    ordered += [index.columns for index in table.indexes if index.is_complete]
    wanted = _names(columns)
    return any(_names(item[: len(columns)]) == wanted for item in ordered)


def _is_unique(table: Table, columns: tuple[str, ...]) -> bool:
    return any(_names(key) <= _names(columns) for key in _unique_keys(table))


def _unique_keys(table: Table) -> list[tuple[str, ...]]:
    return [key for key in [table.primary_key, *table.unique_keys] if key]


def _names(columns: tuple[str, ...]) -> set[str]:
    return {name.lower() for name in columns}


def _comparable(kind: str) -> str:
    return _SAME_KIND.get(kind, kind)
