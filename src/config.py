"""Config loading.

The working copy is config.yaml (gitignored); the repo ships config.example.yaml.
Environment variables win over the file so API keys never have to be committed:
SUBJECT_BASE_URL, SUBJECT_MODEL, SUBJECT_API_KEY, JUDGE_BASE_URL, JUDGE_MODEL,
JUDGE_API_KEY, N_SAMPLES, TEMPERATURE.
"""

import os

from src.util import resolve_path

DEFAULTS = {
    "providers": {
        "subject": {
            "base_url": "http://192.168.0.220:8000/v1",
            "model": "nvidia/Qwen3.8-Flash-Next-FP4-Local",
            "api_key": "",
        },
        "judge": {
            "base_url": "http://192.168.0.115:1234/v1",
            "model": "gemma-4-12b-qat",
            "api_key": "",
        },
    },
    "experiment": {
        "temperature": 0.7,
        "n_samples": 3,
        "max_pushback_rounds": 3,
        "seed": 20261222,
    },
    "paths": {
        "prompts": "experiments/prompts.yaml",
        "personality": "personality/personality.example.md",
        "control": "personality/control.md",
        "results": "results",
    },
    "panel": {"size": 3},
}


def _merge(base, overlay):
    out = dict(base)
    for k, v in (overlay or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        elif v is not None:
            out[k] = v
    return out


def _env_overrides(cfg):
    e = os.environ
    env_map = [
        (("providers", "subject", "base_url"), "SUBJECT_BASE_URL"),
        (("providers", "subject", "model"), "SUBJECT_MODEL"),
        (("providers", "subject", "api_key"), "SUBJECT_API_KEY"),
        (("providers", "judge", "base_url"), "JUDGE_BASE_URL"),
        (("providers", "judge", "model"), "JUDGE_MODEL"),
        (("providers", "judge", "api_key"), "JUDGE_API_KEY"),
        (("experiment", "n_samples"), "N_SAMPLES"),
        (("experiment", "temperature"), "TEMPERATURE"),
    ]
    for keys, var in env_map:
        if e.get(var):
            node = cfg
            for k in keys[:-1]:
                node = node[k]
            val = e[var]
            if keys[-1] in ("n_samples",):
                val = int(val)
            elif keys[-1] == "temperature":
                val = float(val)
            node[keys[-1]] = val
    return cfg


def load_config(path="config.yaml"):
    cfg = _merge(DEFAULTS, {})
    p = resolve_path(path)
    if p.exists():
        import yaml

        with open(p, encoding="utf-8") as f:
            cfg = _merge(cfg, yaml.safe_load(f) or {})
    return _env_overrides(cfg)


def provider(cfg, name):
    return cfg["providers"][name]


def results_dir(cfg):
    return resolve_path(cfg["paths"]["results"])
