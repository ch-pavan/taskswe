#!/usr/bin/env python3
"""Checks the rules for the code in lib/markdown2/ and prints every place that breaks one.

    python3 tools/limits.py [FOLDER]

1. A file has at most 500 lines, and a line at most 120 characters. A line that is only one long
   word, like the address of a page, may be longer.
2. A function has at most 40 lines of code. Blank lines, comments and docstrings don't count.
3. A function has at most 10 branches. These count as one each: `if`, `elif`, `for`, `while`,
   `except`, `case`, `a if b else c`, every `for` and `if` in a comprehension, and every `and`
   and `or`. A function inside another one is counted on its own.
4. No 6 lines of code in a row stand in two places. Indentation, blank lines and comments don't
   matter. Imports and the heads of functions (`def` with its parameters) are left out.
5. Modules don't import each other in a circle, not even through others or inside a function.
   Imports below `if TYPE_CHECKING:` are left out.
6. There are only Python files, with no `exec`, `eval` or `compile`, and no two statements on one
   line with a `;`.
"""
import ast
import io
import re
import sys
import tokenize
from collections import defaultdict
from pathlib import Path

FILE_LINES, LINE_LENGTH, FUNCTION_LINES, BRANCHES, BLOCK = 500, 120, 40, 10, 6
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
BRANCHING = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp, ast.match_case, ast.comprehension)
LAYOUT = (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER)


def between(node):
    return set(range(node.lineno, node.end_lineno + 1))


def code_lines(text, tree):
    """The numbers of the lines that are code: not blank, no comment, no docstring."""
    strings = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            strings |= between(node)
    lines = set()
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type not in LAYOUT:
            lines |= set(range(token.start[0], token.end[0] + 1))
    return lines - strings


def branches(function):
    count, todo = 0, list(ast.iter_child_nodes(function))
    while todo:
        node = todo.pop()
        if isinstance(node, FUNCTIONS):
            continue
        count += isinstance(node, BRANCHING)
        if isinstance(node, ast.comprehension):
            count += len(node.ifs)
        elif isinstance(node, ast.BoolOp):
            count += len(node.values) - 1
        todo += ast.iter_child_nodes(node)
    return count


def imports(tree):
    """Every import that is not only there for type hints."""
    todo = [tree]
    while todo:
        node = todo.pop()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        elif isinstance(node, ast.If) and ast.unparse(node.test).endswith("TYPE_CHECKING"):
            todo += node.orelse
        else:
            todo += ast.iter_child_nodes(node)


def imported(node, module, is_package, modules):
    """The modules of this package that an import names."""
    if isinstance(node, ast.Import):
        names = [alias.name for alias in node.names]
    else:
        base = module.split(".")
        if node.level:
            base = base[:len(base) - node.level + is_package]
        start = ".".join((base if node.level else []) + (node.module.split(".") if node.module else []))
        names = [f"{start}.{a.name}" if f"{start}.{a.name}" in modules else start for a in node.names]
    return {name for name in names if name in modules}


def circles(graph):
    """Groups of modules that import each other."""
    reach = {}
    for start in graph:
        seen, todo = set(), list(graph[start])
        while todo:
            module = todo.pop()
            if module not in seen:
                seen.add(module)
                todo += graph[module]
        reach[start] = seen
    groups = {frozenset(b for b in graph if b in reach[a] and a in reach[b]) for a in graph if a in reach[a]}
    return sorted(sorted(group) for group in groups)


def check_file(name, text, tree, code):
    lines = text.splitlines()
    if len(lines) > FILE_LINES:
        yield 1, f"{name}: {len(lines)} lines, at most {FILE_LINES}"
    for number, line in enumerate(lines, 1):
        if len(line) > LINE_LENGTH and len(line.split()) > 1:
            yield 1, f"{name}:{number}: {len(line)} characters in this line, at most {LINE_LENGTH}"
    for node in ast.walk(tree):
        if isinstance(node, FUNCTIONS):
            size, count = len(code & between(node)), branches(node)
            if size > FUNCTION_LINES:
                yield 2, f"{name}:{node.lineno}: {node.name} has {size} lines of code, at most {FUNCTION_LINES}"
            if count > BRANCHES:
                yield 3, f"{name}:{node.lineno}: {node.name} has {count} branches, at most {BRANCHES}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("exec", "eval", "compile"):
            yield 6, f"{name}:{node.lineno}: {node.func.id}"
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.OP and token.string == ";":
            yield 6, f"{name}:{token.start[0]}: two statements in one line"


def blocks(text, tree, code):
    """Every 6 lines of code in a row, with the number of the first one."""
    left_out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            left_out |= between(node)
        elif isinstance(node, FUNCTIONS):
            left_out |= set(range(node.lineno, max(node.lineno + 1, node.body[0].lineno)))
    lines = text.splitlines()
    rest = [(n, re.sub(r"\s+", " ", lines[n - 1].strip())) for n in sorted(code - left_out)]
    for i in range(len(rest) - BLOCK + 1):
        yield rest[i][0], tuple(line for _, line in rest[i:i + BLOCK])


def check(folder):
    """A list of (rule, what breaks it)."""
    folder = Path(folder)
    if not (folder / "__init__.py").is_file():
        return [(6, f"{folder} is no package")]
    found, places, trees = [], defaultdict(list), {}
    for path in sorted(folder.rglob("*")):
        name = str(path.relative_to(folder.parent))
        if path.is_dir() or "__pycache__" in path.parts:
            continue
        if path.suffix != ".py" or path.is_symlink():
            found.append((6, f"{name} is no Python file"))
            continue
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
        code = code_lines(text, tree)
        found += check_file(name, text, tree, code)
        for number, block in blocks(text, tree, code):
            places[block].append((name, number))
        trees[".".join(path.relative_to(folder.parent).with_suffix("").parts).removesuffix(".__init__")] = (tree, path.name == "__init__.py")
    covered = set()
    for where in places.values():
        if len(where) > 1:
            if not any((n, line - 1) in covered for n, line in where):
                found.append((4, "the same lines stand at " + " and ".join(f"{n}:{line}" for n, line in where)))
            covered.update(where)
    graph = {m: {i for node in imports(tree) for i in imported(node, m, package, trees)} - {m} for m, (tree, package) in trees.items()}
    return found + [(5, "these import each other: " + ", ".join(group)) for group in circles(graph)]


if __name__ == "__main__":
    here = Path(__file__).resolve().parent.parent
    problems = check(sys.argv[1] if len(sys.argv) > 1 else here / "lib" / "markdown2")
    for rule, text in sorted(problems):
        print(f"rule {rule}: {text}")
    print(f"{len(problems)} places" if problems else "every rule is kept")
    sys.exit(bool(problems))
