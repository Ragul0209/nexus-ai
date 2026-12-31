"""Analyse the structure of a database that a user pastes as SQL.

Tables, relationships and problems are found by our own code. The language model
only describes what the tables are probably for.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.code_intelligence.schema_checks import (
    Finding,
    Relationship,
    find_problems,
    find_relationships,
)
from app.code_intelligence.schema_parser import (
    Schema,
    SqlDialect,
    Table,
    parse_schema,
)
from app.ingestion.tokenizer import find_tokens
from app.llm import generator
from app.llm.generator import GeneratedSchemaDescription, LanguageModelError
from app.llm.prompts import SCHEMA_INSTRUCTIONS, build_schema_prompt

# What the model reads and writes takes time, so very large schemas are cut.
MAX_DESCRIBED_TABLES = 20
MAX_DESCRIBED_TOKENS = 2500


class NoTablesError(Exception):
    pass


@dataclass(frozen=True)
class Description:
    summary: str = ""
    purposes: dict[str, str] = field(default_factory=dict)  # by table name
    error: str | None = None  # why there is no description
    is_complete: bool = True  # False: the model did not see every table


@dataclass(frozen=True)
class SchemaAnalysis:
    schema: Schema
    relationships: Sequence[Relationship]
    findings: Sequence[Finding]
    description: Description | None  # None: not asked for


def analyse(sql: str, dialect: SqlDialect, describe: bool) -> SchemaAnalysis:
    """Raises InvalidSqlError or NoTablesError."""
    schema = parse_schema(sql, dialect)
    if not schema.tables:
        raise NoTablesError
    return SchemaAnalysis(
        schema,
        find_relationships(schema),
        find_problems(schema),
        _describe(schema.tables) if describe else None,
    )


def _describe(tables: Sequence[Table]) -> Description:
    lines: list[str] = []
    shown: list[str] = []
    tokens = 0
    for table in tables[:MAX_DESCRIBED_TABLES]:
        line = _in_one_line(table)
        tokens += len(find_tokens(line)[0])
        if tokens > MAX_DESCRIBED_TOKENS:
            break
        lines.append(line)
        shown.append(table.name)
    if not lines:
        return Description(error="The tables are too large to describe")
    try:
        generated = generator.generate(
            SCHEMA_INSTRUCTIONS,
            build_schema_prompt(lines),
            GeneratedSchemaDescription,
        )
    except LanguageModelError as error:
        return Description(error=str(error))  # the facts are still useful
    purposes = {
        item.name.lower(): item.purpose.strip()
        for item in generated.tables
        if item.purpose.strip()
    }
    return Description(
        generated.summary.strip(),
        # Only tables that exist, whatever the model wrote.
        {name: purposes[name.lower()] for name in shown if name.lower() in purposes},
        is_complete=len(lines) == len(tables),
    )


def _in_one_line(table: Table) -> str:
    """orders (id INT, user_id INT -> users)"""
    targets = {
        name.lower(): key.table for key in table.foreign_keys for name in key.columns
    }
    columns = []
    for column in table.columns:
        text = f"{column.name} {column.type}".strip()
        if column.name.lower() in targets:
            text += f" -> {targets[column.name.lower()]}"
        columns.append(text)
    return f"{table.name} ({', '.join(columns)})"
