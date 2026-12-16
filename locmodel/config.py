"""YAML configuration loader for study pipelines (`configs/{hair,beauty,driving}.yaml`)."""

from __future__ import annotations

import os
from typing import Any

import yaml

from locmodel import REPO_ROOT

REQUIRED_TOP_KEYS = ("study", "naf_codes", "paths", "features", "ranking")


def config_path(study: str) -> str:
    return os.path.join(REPO_ROOT, "configs", f"{study}.yaml")


def list_studies() -> list[str]:
    cdir = os.path.join(REPO_ROOT, "configs")
    if not os.path.isdir(cdir):
        return []
    return sorted(fn[:-5] for fn in os.listdir(cdir) if fn.endswith(".yaml"))


def load_config(study: str) -> dict[str, Any]:
    path = config_path(study)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Unknown study {study!r}: expected config at {path}")
    with open(path, encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    if not isinstance(cfg, dict):
        raise ValueError(f"Invalid YAML config in {path}: expected mapping")
    missing = [k for k in REQUIRED_TOP_KEYS if k not in cfg]
    if missing:
        raise ValueError(f"Config {path} missing required keys: {missing}")
    return cfg
