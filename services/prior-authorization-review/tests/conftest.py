"""Shared fixtures: settings, an isolated copy of the prompt registry, a store and the scripted fake model."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from pa_review.config import SERVICE_ROOT, Settings
from pa_review.fake import ScriptedLLM
from pa_review.pipeline import Reviewer
from pa_review.registry import Registry
from pa_review.store import Store

CASES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((SERVICE_ROOT / "regression" / "cases").glob("*.json"))}


@pytest.fixture
def prompts_dir(tmp_path) -> Path:
    dst = tmp_path / "prompts"
    shutil.copytree(SERVICE_ROOT / "prompts", dst)
    return dst


@pytest.fixture
def settings(tmp_path, prompts_dir) -> Settings:
    return Settings(prompts_dir=prompts_dir, db_path=tmp_path / "pa.db")


@pytest.fixture
def registry(prompts_dir) -> Registry:
    return Registry(prompts_dir)


@pytest.fixture
def store(settings) -> Store:
    return Store(settings.db_path)


def case(name: str) -> dict:
    return copy.deepcopy(CASES[name])


def run(settings, store, registry, c: dict, llm: ScriptedLLM | None = None):
    llm = llm or ScriptedLLM([c])
    result = Reviewer(settings, llm, store, registry).submit(c["submission"]["request"], c["submission"]["documents"], "intake.lee")
    return result, llm
