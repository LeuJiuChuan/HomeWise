"""Run all function-based tests with: python -m tests.test_scripts."""

import importlib.util
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    """Discover test modules and run every test, even after a failure."""
    sys.path.insert(0, str(PROJECT_ROOT))
    runner = Path(__file__).resolve()
    paths = sorted({
        path
        for pattern in ("test_*.py", "*_testscript.py")
        for path in PROJECT_ROOT.rglob(pattern)
        if path.resolve() != runner
        and not any(part.startswith(".") or part == "__pycache__"
                    for part in path.relative_to(PROJECT_ROOT).parts)
    })
    passed = failed = module_errors = 0
    for index, path in enumerate(paths):
        relative_path = path.relative_to(PROJECT_ROOT)
        print(f"\nRunning {relative_path}")
        module_name = f"_project_tests_{index}"
        spec = importlib.util.spec_from_file_location(module_name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
        except (Exception, SystemExit) as error:
            module_errors += 1
            print(f"ERROR {relative_path}: {type(error).__name__}: {error}")
            continue
        tests = sorted(
            (name, func) for name, func in vars(module).items()
            if name.startswith("test_") and callable(func)
            and getattr(func, "__module__", None) == module_name
        )
        for name, func in tests:
            try:
                func()
                passed += 1
                print(f"PASS  {name}")
            except (Exception, SystemExit) as error:
                failed += 1
                print(f"FAIL  {name}: {type(error).__name__}: {error}")
    print(f"\n{passed}/{passed + failed} tests passed; "
          f"{module_errors} module loading errors")
    if not paths:
        print("ERROR No test modules found.")
    return 1 if failed or module_errors or not passed else 0


if __name__ == "__main__":
    sys.exit(main())
