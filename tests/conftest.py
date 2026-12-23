"""Build a throwaway bundle from the fictional fixture vault."""
import atexit
import functools
import shutil
import tempfile
from pathlib import Path

import pytest

from sndelivery.build import build

REPO = Path(__file__).resolve().parent.parent
MINIVAULT = Path(__file__).parent / "fixtures" / "minivault"
CODE_DIRS = ("sndelivery", "skills", "agents", "harness", "tools")
CODE_FILES = ("VERSION", "install.ps1")


def copy_code(dest: Path) -> None:
    """Copy the repository code (no bundle) into dest."""
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "runs")
    for name in CODE_DIRS:
        shutil.copytree(REPO / name, dest / name, ignore=ignore)
    for name in CODE_FILES:
        shutil.copy2(REPO / name, dest / name)


@functools.lru_cache(maxsize=None)
def bundle_dir() -> Path:
    """Repository code plus a bundle built from the fixture vault.

    A function as well as a fixture, because some test modules need the
    bundle at import time.
    """
    root = Path(tempfile.mkdtemp(prefix="sndelivery-bundle-"))
    atexit.register(shutil.rmtree, root, ignore_errors=True)
    copy_code(root)
    build(MINIVAULT, root)
    return root


@pytest.fixture(scope="session")
def bundle() -> Path:
    return bundle_dir()
