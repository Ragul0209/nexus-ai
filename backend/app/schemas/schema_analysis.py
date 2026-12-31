from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.code_intelligence.schema_checks import RelationshipKind, Severity
from app.code_intelligence.schema_parser import SqlDialect
from app.services.schema_service import SchemaAnalysis

MAX_IGNORED = 50


class SchemaRequest(BaseModel):
    # CREATE TABLE statements, for example from "pg_dump --schema-only".
    sql: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200_000)
    ]
    dialect: SqlDialect = SqlDialect.POSTGRES
    # False: only the facts, without waiting for the language model.
    describe: bool = True


class _FromAttributes(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ColumnResponse(_FromAttributes):
    name: str
    type: str
    nullable: bool
    default: str | None


class ForeignKeyResponse(_FromAttributes):
    columns: list[str]
    table: str
    target_columns: list[str]  # empty: the primary key of the table


class IndexResponse(_FromAttributes):
    name: str | None
    columns: list[str]
    is_complete: bool  # False: there is also an expression or a condition


class TableResponse(_FromAttributes):
    name: str
    columns: list[ColumnResponse]
    primary_key: list[str]
    unique_keys: list[list[str]]
    foreign_keys: list[ForeignKeyResponse]
    indexes: list[IndexResponse]
    purpose: str | None = None  # written by the language model


class RelationshipResponse(_FromAttributes):
    kind: RelationshipKind
    from_table: str
    from_columns: list[str]
    to_table: str
    to_columns: list[str]
    is_optional: bool
    through: str | None  # many-to-many only: the table in between


class FindingResponse(_FromAttributes):
    severity: Severity
    rule: str
    table: str
    columns: list[str]
    message: str


class SchemaResponse(BaseModel):
    # Facts, read from the SQL.
    tables: list[TableResponse]
    relationships: list[RelationshipResponse]
    findings: list[FindingResponse]  # found by fixed rules; problems first
    ignored_count: int  # statements that were not analysed
    ignored: list[str]  # the start of the first of them
    # Written by the language model. It can be wrong.
    summary: str | None
    # False: too many tables, so the summary is based on the first ones only.
    summary_is_complete: bool
    description_error: str | None  # why the description is missing

    @classmethod
    def from_analysis(cls, analysis: SchemaAnalysis) -> Self:
        description = analysis.description
        purposes = description.purposes if description else {}
        tables = [TableResponse.model_validate(t) for t in analysis.schema.tables]
        for table in tables:
            table.purpose = purposes.get(table.name)
        return cls(
            tables=tables,
            relationships=[
                RelationshipResponse.model_validate(r) for r in analysis.relationships
            ],
            findings=[FindingResponse.model_validate(f) for f in analysis.findings],
            ignored_count=len(analysis.schema.ignored),
            ignored=analysis.schema.ignored[:MAX_IGNORED],
            summary=(description.summary or None) if description else None,
            summary_is_complete=description.is_complete if description else True,
            description_error=description.error if description else None,
        )
