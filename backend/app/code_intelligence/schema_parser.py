"""Read CREATE TABLE statements. The SQL is only parsed, never executed."""

import logging
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from enum import StrEnum

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

# It would write the user's SQL into our log when it does not know a statement.
logging.getLogger("sqlglot").setLevel(logging.ERROR)

# pg_dump writes commands for the psql program, such as "\restrict ...".
_PSQL_COMMAND = re.compile(r"^[ \t]*\\.*$", re.MULTILINE)
MAX_IGNORED_CHARACTERS = 80


class SqlDialect(StrEnum):
    POSTGRES = "postgres"
    MYSQL = "mysql"
    SQLITE = "sqlite"


@dataclass
class Column:
    name: str
    type: str  # as written; empty in SQLite if there is none
    kind: str  # the type without its length, to compare types
    nullable: bool = True
    default: str | None = None


@dataclass(frozen=True)
class ForeignKey:
    columns: tuple[str, ...]
    table: str  # as written; it may be missing in the text
    target_columns: tuple[str, ...]  # empty: the primary key of the table


@dataclass(frozen=True)
class Index:
    name: str | None
    columns: tuple[str, ...]  # up to the first expression, such as lower(email)
    is_complete: bool  # False: with an expression or a condition


@dataclass
class Table:
    name: str
    columns: list[Column] = field(default_factory=list)
    primary_key: tuple[str, ...] = ()
    unique_keys: list[tuple[str, ...]] = field(default_factory=list)
    foreign_keys: list[ForeignKey] = field(default_factory=list)
    indexes: list[Index] = field(default_factory=list)

    def column(self, name: str) -> Column | None:
        return next((c for c in self.columns if same_name(c.name, name)), None)


@dataclass
class Schema:
    dialect: SqlDialect
    tables: list[Table] = field(default_factory=list)
    repeated: list[str] = field(default_factory=list)  # tables created twice
    # The start of each statement that says nothing about tables, or that we do
    # not understand. Users must be able to see what was left out.
    ignored: list[str] = field(default_factory=list)

    def table(self, name: str) -> Table | None:
        """Finds "shop.orders" also as "orders", if only one table fits."""
        for table in self.tables:
            if same_name(table.name, name):
                return table
        short = name.rpartition(".")[2]
        fitting = [
            table
            for table in self.tables
            if same_name(table.name.rpartition(".")[2], short)
            and ("." not in name or "." not in table.name)
        ]
        return fitting[0] if len(fitting) == 1 else None


class InvalidSqlError(Exception):
    """The message is safe to show to users."""


def same_name(first: str, second: str) -> bool:
    return first.lower() == second.lower()


def parse_schema(sql: str, dialect: SqlDialect) -> Schema:
    # Empty lines instead of nothing, so that line numbers in errors stay right.
    sql = _PSQL_COMMAND.sub("", sql)
    try:
        statements = [s for s in sqlglot.parse(sql, dialect=dialect.value) if s]
    except SqlglotError as error:
        raise InvalidSqlError(_describe(error)) from error
    except RecursionError as error:
        raise InvalidSqlError("The SQL is nested too deeply") from error

    schema = Schema(dialect)
    # Dumps can add keys and indexes before or after the tables.
    others = [s for s in statements if not _create_table(schema, s)]
    for statement in others:
        if not (_alter_table(schema, statement) or _create_index(schema, statement)):
            text = " ".join(statement.sql(dialect=dialect.value).split())
            schema.ignored.append(text[:MAX_IGNORED_CHARACTERS])
    for table in schema.tables:
        for name in table.primary_key:
            if column := table.column(name):
                column.nullable = False
    return schema


def _describe(error: SqlglotError) -> str:
    details = getattr(error, "errors", None)
    if not details or not details[0].get("line"):
        return "The SQL could not be read"
    first = details[0]
    return f"The SQL could not be read. Line {first['line']}: {first['description']}"


def _create_table(schema: Schema, statement: exp.Expression) -> bool:
    if not (
        isinstance(statement, exp.Create)
        and statement.kind == "TABLE"
        and isinstance(statement.this, exp.Schema)
    ):
        return False
    table = Table(_table_name(statement.this.this))
    if any(same_name(table.name, other.name) for other in schema.tables):
        schema.repeated.append(table.name)  # the first one counts
        return True
    for item in statement.this.expressions:
        _add_to_table(table, item, schema.dialect)
    schema.tables.append(table)
    return True


def _alter_table(schema: Schema, statement: exp.Expression) -> bool:
    if not (isinstance(statement, exp.Alter) and statement.args.get("kind") == "TABLE"):
        return False
    table = schema.table(_table_name(statement.this))
    if table is None:
        return False
    understood = [
        _add_to_table(table, item, schema.dialect)
        for action in statement.args.get("actions") or []
        for item in (
            action.expressions if isinstance(action, exp.AddConstraint) else [action]
        )
    ]
    return bool(understood) and all(understood)


def _create_index(schema: Schema, statement: exp.Expression) -> bool:
    if not (isinstance(statement, exp.Create) and statement.kind == "INDEX"):
        return False
    index = statement.this
    target = index.args.get("table")
    table = schema.table(_table_name(target)) if target else None
    if table is None:
        return False
    params = index.args.get("params")
    expressions = (params.args.get("columns") if params else None) or []
    columns = tuple(_leading_names(expressions))
    is_complete = len(columns) == len(expressions) and not params.args.get("where")
    table.indexes.append(Index(index.name or None, columns, is_complete))
    if statement.args.get("unique") and is_complete:
        table.unique_keys.append(columns)
    return True


def _add_to_table(table: Table, item: exp.Expression, dialect: SqlDialect) -> bool:
    """A column, key or index. False if we do not understand it."""
    if isinstance(item, exp.ColumnDef):
        _add_column(table, item, dialect)
    elif isinstance(item, exp.Constraint):  # "CONSTRAINT name ..."
        return all([_add_to_table(table, part, dialect) for part in item.expressions])
    elif isinstance(item, exp.PrimaryKey):
        table.primary_key = tuple(_leading_names(item.expressions))
    elif isinstance(item, exp.UniqueColumnConstraint):
        if item.this:
            table.unique_keys.append(tuple(_leading_names(item.this.expressions)))
    elif isinstance(item, exp.ForeignKey):
        reference = item.args.get("reference")
        columns = tuple(_leading_names(item.expressions))
        table.foreign_keys.append(_foreign_key(columns, reference))
    elif isinstance(item, exp.IndexColumnConstraint):  # MySQL: KEY name (column)
        columns = tuple(_leading_names(item.expressions))
        complete = len(columns) == len(item.expressions)
        table.indexes.append(Index(item.name or None, columns, complete))
    else:
        return isinstance(item, exp.CheckColumnConstraint)
    return True


def _add_column(table: Table, item: exp.ColumnDef, dialect: SqlDialect) -> None:
    data_type = item.args.get("kind")
    column = Column(
        name=item.name,
        type=data_type.sql(dialect=dialect.value) if data_type else "",
        kind=data_type.this.name if isinstance(data_type, exp.DataType) else "",
    )
    table.columns.append(column)
    for constraint in item.args.get("constraints") or []:
        kind = constraint.kind
        if isinstance(kind, exp.NotNullColumnConstraint):
            column.nullable = bool(kind.args.get("allow_null"))
        elif isinstance(kind, exp.PrimaryKeyColumnConstraint):
            table.primary_key = (column.name,)
        elif isinstance(kind, exp.UniqueColumnConstraint):
            table.unique_keys.append((column.name,))
        elif isinstance(kind, exp.DefaultColumnConstraint):
            column.default = kind.this.sql(dialect=dialect.value)
        elif isinstance(kind, exp.Reference):
            table.foreign_keys.append(_foreign_key((column.name,), kind))
    if column.kind.endswith("SERIAL"):
        column.nullable = False


def _foreign_key(columns: tuple[str, ...], reference: exp.Reference) -> ForeignKey:
    target = reference.this
    if isinstance(target, exp.Schema):  # with columns: users (id)
        return ForeignKey(
            columns, _table_name(target.this), tuple(_leading_names(target.expressions))
        )
    return ForeignKey(columns, _table_name(target), ())


def _table_name(table: exp.Expression) -> str:
    """"public" is PostgreSQL's default, so it only makes names longer."""
    owner = table.args.get("db")
    if owner is None or owner.name.lower() == "public":
        return table.name
    return f"{owner.name}.{table.name}"


def _leading_names(items: Iterable[exp.Expression]) -> Iterator[str]:
    """Column names, until something that is not a plain column."""
    for item in items:
        if isinstance(item, exp.Ordered):  # "created_at DESC"
            item = item.this
        if not isinstance(item, exp.Identifier | exp.Column):
            return
        yield item.name
