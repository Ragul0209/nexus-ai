"""What is defined in a Python file, and which other definitions it uses.

Python's own parser (ast) reads the code. It never runs it. Names are followed
only as far as the imports say, so this is not a complete dependency analysis.
"""

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

from app.code_intelligence.python_splitter import MAX_CHARACTERS, Definition


class SymbolKind(StrEnum):
    FUNCTION = "function"
    METHOD = "method"
    CLASS = "class"


@dataclass(frozen=True)
class CodeSymbol:
    name: str  # "function", "Class" or "Class.method"
    kind: SymbolKind
    signature: str
    docstring: str | None
    start_line: int  # with decorators
    end_line: int
    node: Definition


@dataclass(frozen=True)
class Reference:
    """Something that a definition uses."""

    module: str | None  # "app/core/security"; None: the same file
    name: str  # as in CodeSymbol


@dataclass(frozen=True)
class _Import:
    module: str
    name: str | None  # None: the module itself was imported


class NotPythonError(Exception):
    pass


class PythonFile:
    def __init__(self, text: str) -> None:
        if len(text) > MAX_CHARACTERS:
            raise NotPythonError
        try:
            self._module = ast.parse(text)
            self.symbols = list(_find_symbols(self._module, None))
            self._imports = dict(_find_imports(self._module))
        except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
            raise NotPythonError from error
        self._lines = text.split("\n")

    def find(self, name: str) -> list[CodeSymbol]:
        """Usually one. A property and its setter have the same name."""
        return [symbol for symbol in self.symbols if symbol.name == name]

    def code_of(self, symbol: CodeSymbol) -> str:
        return self.lines(symbol.start_line, symbol.end_line)

    def lines(self, first: int, last: int) -> str:
        return "\n".join(self._lines[first - 1 : last])

    def references(self, symbol: CodeSymbol) -> list[Reference]:
        """What the definition uses, in the order of the code, each once."""
        nodes = sorted(
            (n for n in ast.walk(symbol.node) if isinstance(n, ast.Name | ast.Attribute)),
            key=lambda n: (n.lineno, n.col_offset),
        )
        # A variable or parameter hides an import or function with its name.
        local = {n.id for n in nodes if isinstance(n, ast.Name) and _is_changed(n)}
        local |= {n.arg for n in ast.walk(symbol.node) if isinstance(n, ast.arg)}
        own_names = {item.name for item in self.symbols} - {symbol.name}
        owner = symbol.name.rpartition(".")[0]

        found: dict[Reference, None] = {}  # a dict keeps the order
        for node in nodes:
            if isinstance(node, ast.Name):
                if node.id in local:
                    continue
                target = self._imports.get(node.id)
                if target is not None and target.name is not None:
                    found[Reference(target.module, target.name)] = None
                elif target is None and node.id in own_names:
                    found[Reference(None, node.id)] = None
            elif isinstance(node.value, ast.Name):
                base = node.value.id
                if base in ("self", "cls") and f"{owner}.{node.attr}" in own_names:
                    found[Reference(None, f"{owner}.{node.attr}")] = None
                elif base in self._imports and base not in local:
                    target = self._imports[base]
                    # "from app.services import auth_service" imports a module,
                    # but looks like the import of a function.
                    parts = [target.module, target.name] if target.name else [target.module]
                    found[Reference("/".join(filter(None, parts)), node.attr)] = None
        return list(found)


def _find_symbols(parent: ast.AST, owner: str | None) -> Iterator[CodeSymbol]:
    """Also inside "if" and "try", but not inside functions."""
    for node in ast.iter_child_nodes(parent):
        if isinstance(node, Definition):
            is_class = isinstance(node, ast.ClassDef)
            name = f"{owner}.{node.name}" if owner else node.name
            if is_class:
                kind = SymbolKind.CLASS
            else:
                kind = SymbolKind.METHOD if owner else SymbolKind.FUNCTION
            yield CodeSymbol(
                name=name,
                kind=kind,
                signature=_signature(node),
                docstring=ast.get_docstring(node),
                start_line=min(
                    [node.lineno, *(item.lineno for item in node.decorator_list)]
                ),
                end_line=node.end_lineno,
                node=node,
            )
            if is_class:
                yield from _find_symbols(node, name)
        elif isinstance(node, ast.stmt | ast.ExceptHandler | ast.match_case):
            yield from _find_symbols(node, owner)


def _signature(node: Definition) -> str:
    if isinstance(node, ast.ClassDef):
        bases = ", ".join(ast.unparse(base) for base in [*node.bases, *node.keywords])
        return f"class {node.name}({bases})" if bases else f"class {node.name}"
    word = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    returns = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    return f"{word} {node.name}({ast.unparse(node.args)}){returns}"


def _find_imports(module: ast.Module) -> Iterator[tuple[str, _Import]]:
    """(name in this file, what it means)"""
    for node in ast.walk(module):
        if isinstance(node, ast.Import):
            for item in node.names:
                # "import a.b" only makes "a" known, so it is skipped.
                if item.asname or "." not in item.name:
                    path = item.name.replace(".", "/")
                    yield item.asname or item.name, _Import(path, None)
        elif isinstance(node, ast.ImportFrom):
            path = (node.module or "").replace(".", "/")
            for item in node.names:
                yield item.asname or item.name, _Import(path, item.name)


def _is_changed(node: ast.Name) -> bool:
    return not isinstance(node.ctx, ast.Load)
