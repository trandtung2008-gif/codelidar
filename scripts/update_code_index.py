"""Rebuild symbol locations from this checkout, without importing the application."""
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    symbols = []
    for path in sorted((ROOT / "src/hamlo").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                item = dict(symbol=node.name, kind="class" if isinstance(node, ast.ClassDef) else "function",
                            path=path.relative_to(ROOT).as_posix(), line=node.lineno)
                if isinstance(node, ast.ClassDef):
                    item["methods"] = [dict(symbol=method.name, line=method.lineno)
                                       for method in node.body
                                       if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))]
                symbols.append(item)
    (ROOT / "CODE_SYMBOLS.json").write_text(
        json.dumps(symbols, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Indexed {len(symbols)} top-level definitions.")


if __name__ == "__main__":
    main()
