import json

import pytest

from app.code_intelligence.schema_checks import find_problems, find_relationships
from app.code_intelligence.schema_parser import (
    InvalidSqlError,
    SqlDialect,
    parse_schema,
)
from app.llm import generator
from app.llm.generator import (
    GeneratedSchemaDescription,
    GeneratedTablePurpose,
    LanguageModelError,
)

URL = "/api/v1/engineering/analyse-schema"

SHOP = """
CREATE TABLE users (id serial PRIMARY KEY, email varchar(320) NOT NULL UNIQUE);
CREATE TABLE products (id int PRIMARY KEY, name text DEFAULT 'new');
CREATE TABLE orders (
    id int PRIMARY KEY,
    user_id int NOT NULL REFERENCES users (id)
);
CREATE INDEX ON orders (user_id, id);
CREATE TABLE order_items (
    order_id int REFERENCES orders,
    product_id int REFERENCES products,
    PRIMARY KEY (order_id, product_id)
);
CREATE INDEX ix_items_product ON order_items (product_id);
CREATE TABLE profiles (user_id int PRIMARY KEY REFERENCES users);
"""


def parse(sql, dialect=SqlDialect.POSTGRES):
    return parse_schema(sql, dialect)


def rules(sql, dialect=SqlDialect.POSTGRES):
    return [(f.rule, f.table, f.columns) for f in find_problems(parse(sql, dialect))]


def test_tables_and_columns():
    users, products, *_ = parse(SHOP).tables
    assert (users.name, users.primary_key, users.unique_keys) == (
        "users", ("id",), [("email",)],
    )
    assert [(c.name, c.type, c.nullable) for c in users.columns] == [
        ("id", "SERIAL", False),
        ("email", "VARCHAR(320)", False),
    ]
    assert (products.columns[1].default, products.columns[1].nullable) == ("'new'", True)


def test_relationships():
    found = [
        (r.kind, r.from_table, r.to_table, r.to_columns, r.is_optional, r.through)
        for r in find_relationships(parse(SHOP))
    ]
    assert found == [
        ("many-to-one", "orders", "users", ("id",), False, None),
        ("many-to-one", "order_items", "orders", ("id",), False, None),
        ("many-to-one", "order_items", "products", ("id",), False, None),
        ("many-to-many", "orders", "products", ("id",), True, "order_items"),
        ("one-to-one", "profiles", "users", ("id",), False, None),
    ]


def test_a_good_schema_has_no_findings():
    assert rules(SHOP) == []


def test_keys_and_indexes_of_a_dump_are_added_later():
    schema = parse(
        r"""
        \restrict abc
        SET lock_timeout = 0;
        ALTER TABLE ONLY public.a ADD CONSTRAINT a_pkey PRIMARY KEY (id);
        CREATE TABLE public.a (id int, b_id int);
        CREATE TABLE public.b (id int NOT NULL);
        ALTER TABLE ONLY public.b ADD CONSTRAINT b_u UNIQUE (id);
        ALTER TABLE ONLY a ADD CONSTRAINT f FOREIGN KEY (b_id) REFERENCES public.b(id);
        ALTER TABLE a ADD COLUMN note text;
        CREATE UNIQUE INDEX i ON public.a USING btree (b_id);
        ALTER TABLE a OWNER TO me;
        """
    )
    a, b = schema.tables
    assert (a.name, a.primary_key, a.unique_keys) == ("a", ("id",), [("b_id",)])
    assert not a.column("id").nullable
    assert a.column("NOTE")
    assert [r.kind for r in find_relationships(schema)] == ["one-to-one"]
    assert len(schema.ignored) == 2


def test_mysql_and_sqlite():
    mysql = """CREATE TABLE `b` (`id` int PRIMARY KEY) ENGINE=InnoDB;
        CREATE TABLE `a` (`id` int AUTO_INCREMENT, `b_id` int, PRIMARY KEY (`id`),
        KEY `k` (`b_id`), FOREIGN KEY (`b_id`) REFERENCES `b` (`id`));"""
    assert parse(mysql, SqlDialect.MYSQL).tables[1].indexes[0].columns == ("b_id",)
    # MySQL makes the index of a foreign key by itself.
    without_index = mysql.replace("KEY `k` (`b_id`), ", "")
    assert rules(without_index, SqlDialect.MYSQL) == []

    sqlite = "CREATE TABLE b (id INTEGER PRIMARY KEY); CREATE TABLE a (id PRIMARY KEY, b_id TEXT UNIQUE REFERENCES b)"
    assert rules(sqlite, SqlDialect.SQLITE) == []


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("CREATE TABLE a (x int)", ("no_primary_key", "a", ())),
        (
            "CREATE TABLE a (id int PRIMARY KEY); CREATE TABLE A (id int)",
            ("repeated_table", "A", ()),
        ),
        (
            "CREATE TABLE a (id int PRIMARY KEY, b int UNIQUE REFERENCES other)",
            ("table_not_in_text", "a", ("b",)),
        ),
        (
            "CREATE TABLE a (id int PRIMARY KEY REFERENCES b (nope)); CREATE TABLE b (id int PRIMARY KEY)",
            ("unknown_column", "a", ("id",)),
        ),
        (
            "CREATE TABLE a (id int PRIMARY KEY, FOREIGN KEY (nope) REFERENCES a)",
            ("unknown_column", "a", ("nope",)),
        ),
        (
            "CREATE TABLE a (id int PRIMARY KEY REFERENCES b (x)); CREATE TABLE b (id int PRIMARY KEY, x int)",
            ("target_not_unique", "a", ("id",)),
        ),
        (
            "CREATE TABLE a (id int PRIMARY KEY REFERENCES b); CREATE TABLE b (id uuid PRIMARY KEY)",
            ("different_types", "a", ("id",)),
        ),
        (
            "CREATE TABLE a (id int PRIMARY KEY REFERENCES b); CREATE TABLE b (x int, y int, PRIMARY KEY (x, y))",
            ("different_column_count", "a", ("id",)),
        ),
        (
            "CREATE TABLE a (id int PRIMARY KEY, b int REFERENCES a)",
            ("foreign_key_without_index", "a", ("b",)),
        ),
        (
            "CREATE TABLE a (id int PRIMARY KEY, category_id int); CREATE TABLE categories (id int PRIMARY KEY)",
            ("maybe_missing_foreign_key", "a", ("category_id",)),
        ),
        (
            "CREATE TABLE a (id int PRIMARY KEY, total_price float, height float)",
            ("inexact_money", "a", ("total_price",)),
        ),
        (
            "CREATE TABLE a (id int PRIMARY KEY); CREATE INDEX i ON a (id)",
            ("repeated_index", "a", ("id",)),
        ),
    ],
)
def test_each_rule_finds_exactly_its_problem(sql, expected):
    assert rules(sql) == [expected]


@pytest.mark.parametrize(
    "index",
    [
        "CREATE INDEX i ON a (id, b)",  # b is not first
        "CREATE INDEX i ON a (b) WHERE id > 5",
        "CREATE INDEX i ON a (lower(b))",
    ],
)
def test_indexes_that_do_not_help_a_foreign_key(index):
    sql = f"CREATE TABLE a (id int PRIMARY KEY, b int REFERENCES a); {index}"
    assert ("foreign_key_without_index", "a", ("b",)) in rules(sql)


def test_a_partial_unique_index_does_not_make_a_column_unique():
    sql = """CREATE TABLE a (id int PRIMARY KEY, b int REFERENCES a);
        CREATE UNIQUE INDEX i ON a (b) WHERE id > 5"""
    assert [r.kind for r in find_relationships(parse(sql))] == ["many-to-one"]


def test_tables_with_the_same_name_in_two_schemas():
    schema = parse(
        "CREATE TABLE x.t (id int PRIMARY KEY); CREATE TABLE y.t (id int PRIMARY KEY);"
        "CREATE TABLE a (id int PRIMARY KEY REFERENCES y.t);"
        "CREATE TABLE b (id int PRIMARY KEY REFERENCES t);"  # which one?
    )
    assert [r.to_table for r in find_relationships(schema)] == ["y.t"]
    assert [f.rule for f in find_problems(schema)] == ["table_not_in_text"]


def test_mistakes_name_the_line():
    with pytest.raises(InvalidSqlError, match="Line 2") as error:
        parse("CREATE TABLE a (\nid int")
    assert "\x1b" not in str(error.value)  # no terminal colors
    with pytest.raises(InvalidSqlError):
        parse("CREATE TABLE a (x int DEFAULT " + "(" * 50_000)


@pytest.fixture
def model(monkeypatch):
    prompts = []

    def generate(instructions, prompt, form):
        prompts.append(json.loads(prompt))
        return GeneratedSchemaDescription(
            summary=" A shop. ",
            tables=[
                GeneratedTablePurpose(name="Users", purpose="One customer."),
                GeneratedTablePurpose(name="invented", purpose="Does not exist."),
            ],
        )

    monkeypatch.setattr(generator, "generate", generate)
    return prompts


def analyse(api, user, sql=SHOP, **extra):
    return api.post(URL, json={"sql": sql, **extra}, headers=user)


def test_endpoint_with_description(api, alice, model):
    body = analyse(api, alice).json()
    assert body["summary"] == "A shop."
    purposes = {table["name"]: table["purpose"] for table in body["tables"]}
    assert purposes["users"] == "One customer."
    assert purposes["orders"] is None
    assert "invented" not in purposes
    assert len(body["relationships"]) == 5
    [prompt] = model
    assert prompt["tables"][2] == "orders (id INT, user_id INT -> users)"
    assert body["summary_is_complete"] is True


def test_endpoint_without_description(api, alice, model):
    body = analyse(api, alice, describe=False).json()
    assert (body["summary"], body["description_error"]) == (None, None)
    assert model == []


def test_facts_arrive_even_if_the_model_is_off(api, alice, monkeypatch):
    def off(*_):
        raise LanguageModelError("Ollama is not running")

    monkeypatch.setattr(generator, "generate", off)
    response = analyse(api, alice)
    assert response.status_code == 200
    assert response.json()["description_error"] == "Ollama is not running"
    assert len(response.json()["tables"]) == 5


def test_large_schemas_are_cut_for_the_model(api, alice, model):
    sql = ";".join(f"CREATE TABLE t{n} (id int PRIMARY KEY)" for n in range(30))
    body = analyse(api, alice, sql).json()
    assert (len(body["tables"]), body["summary_is_complete"]) == (30, False)
    assert len(model[0]["tables"]) == 20


def test_endpoint_errors(api, alice, model):
    assert analyse(api, None).status_code == 401
    assert analyse(api, alice, " ").status_code == 422
    assert analyse(api, alice, dialect="oracle").status_code == 422
    assert "Line 1" in analyse(api, alice, "CREATE TABLE a (").json()["detail"]
    assert "no CREATE TABLE" in analyse(api, alice, "SELECT 1").json()["detail"]
    assert model == []


def test_the_sql_is_not_written_to_the_log(api, alice, caplog):
    analyse(api, alice, "CREATE EXTENSION my_secret; CREATE TABLE a (id int)", describe=False)
    assert "my_secret" not in caplog.text
