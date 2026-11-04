"""Run all test functions and unittest cases in ``test_*.py`` and ``*_testscript.py`` files.

Run with: ``python -m tests.test_scripts``.
"""

import importlib.util
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def find_test_files():
    """Find test scripts, skipping this runner and hidden/cache folders."""
    runner = Path(__file__).resolve()
    paths = set()

    for pattern in ("test_*.py", "*_testscript.py"):
        for path in PROJECT_ROOT.rglob(pattern):
            if path.resolve() == runner:
                continue

            parts = path.relative_to(PROJECT_ROOT).parts
            if any(part.startswith(".") or part == "__pycache__" for part in parts):
                continue

            paths.add(path)

    return sorted(paths)


def find_tests(module):
    """Return test functions defined in the module, sorted by name."""
    tests = []
    for name, function in vars(module).items():
        if not name.startswith("test_") or not callable(function):
            continue
        if getattr(function, "__module__", None) == module.__name__:
            tests.append((name, function))

    return sorted(tests)


def find_test_cases(module):
    """Return unittest.TestCase tests defined in the module as callables."""
    tests = []
    for class_name, cls in vars(module).items():
        if not (isinstance(cls, type) and issubclass(cls, unittest.TestCase)):
            continue
        if cls.__module__ != module.__name__:
            continue
        for method in unittest.defaultTestLoader.getTestCaseNames(cls):
            tests.append((f"{class_name}.{method}", make_case_runner(cls, method)))

    return tests


def make_case_runner(cls, method):
    """Wrap a TestCase method so setUp/tearDown run and failures raise."""
    def run():
        result = unittest.TestResult()
        cls(method).run(result)
        problems = result.errors + result.failures
        if problems:
            raise AssertionError(problems[0][1].strip().splitlines()[-1])

    return run


def main():
    """Discover test modules and run every test, even after a failure."""
    sys.path.insert(0, str(PROJECT_ROOT))
    test_files = find_test_files()
    passed = 0
    failed = 0
    module_errors = 0

    for index, path in enumerate(test_files):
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

        for name, function in find_tests(module) + find_test_cases(module):
            try:
                function()
                passed += 1
                print(f"PASS  {name}")
            except (Exception, SystemExit) as error:
                failed += 1
                print(f"FAIL  {name}: {type(error).__name__}: {error}")

    print(
        f"\n{passed}/{passed + failed} tests passed; "
        f"{module_errors} module loading errors"
    )
    if not test_files:
        print("ERROR No test modules found.")

    if failed or module_errors or passed == 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
