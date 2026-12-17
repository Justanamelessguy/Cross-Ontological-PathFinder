"""Shared pytest fixtures for the monster evaluation pipeline."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from monster_eval.config import RunConfig  # noqa: E402
from monster_eval.graph import build_graph  # noqa: E402
from monster_eval.loader import adapt_pf2e  # noqa: E402
from monster_eval.normalize import build_ir  # noqa: E402

# Import test modules for auto-discovery
import tests.test_cat2_transformations  # noqa: F401


@pytest.fixture(scope="session")
def config() -> RunConfig:
    return RunConfig.load()


@pytest.fixture(scope="session")
def sample_raw(config: RunConfig):
    path = REPO_ROOT / "monster_data/pf2e/pf2e_aapoph_serpentfolk_799.json"
    with path.open(encoding="utf-8") as handle:
        return adapt_pf2e(path, json.load(handle))


@pytest.fixture(scope="session")
def sample_ir(config: RunConfig, sample_raw):
    return build_ir(sample_raw, str(config.get("ir_schema_version")))


@pytest.fixture(scope="session")
def sample_graph(sample_ir):
    return build_graph(sample_ir)
