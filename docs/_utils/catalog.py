"""Generate documentation versions from stable ScyllaDB release tags."""

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "release_docs_catalog",
    ROOT / "scripts/release/docs_catalog.py",
)
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)
release_catalog = catalog.release_catalog
prepare = catalog.prepare


if __name__ == "__main__":
    prepare(ROOT)
