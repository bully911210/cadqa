"""Core data types, unit handling, status logic and logging for the cadqa engine."""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field, asdict
from typing import Any

PASS, FAIL, WARNING, NOT_RUN = "PASS", "FAIL", "WARNING", "NOT RUN"

UNIT_TO_MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4, "inch": 25.4, "ft": 304.8, "um": 0.001}

# test name -> final-assessment category
CATEGORY = {
    "cad_validity": "CAD geometry validity",
    "dimensional": "Dimensional compliance",
    "holes": "Dimensional compliance",
    "clearance": "Dimensional compliance",
    "watertight": "Mesh validity",
    "manifold": "Mesh validity",
    "wall_thickness": "Printability",
    "overhang": "Printability",
    "build_volume": "Printability",
    "slicer": "Printability",
    "layers": "Printability",
    "orientation": "Printability",
    "structural": "Structural analysis",
    "mass_properties": "Dimensional compliance",
}
# informational tests: always run, never required, and only counted in a category when they flag something
INFORMATIONAL = {"mass_properties"}

log = logging.getLogger("cadqa")


def to_mm(value, unit: str | None):
    if value is None:
        return None
    unit = (unit or "mm").lower()
    if unit not in UNIT_TO_MM:
        raise ValueError(f"Unsupported unit '{unit}'. Supported: {sorted(UNIT_TO_MM)}")
    f = UNIT_TO_MM[unit]
    if isinstance(value, (list, tuple)):
        return [None if v is None else float(v) * f for v in value]
    return float(value) * f


def r(x, nd=4):
    """Round floats (recursively) for readable reports."""
    if isinstance(x, float):
        return round(x, nd)
    if isinstance(x, (list, tuple)):
        return [r(v, nd) for v in x]
    if isinstance(x, dict):
        return {k: r(v, nd) for k, v in x.items()}
    try:
        import numpy as np
        if isinstance(x, np.floating):
            return round(float(x), nd)
        if isinstance(x, np.integer):
            return int(x)
        if isinstance(x, np.ndarray):
            return r(x.tolist(), nd)
    except Exception:
        pass
    return x


@dataclass
class Check:
    """One measured item inside a test (one dimension, one hole, one defect class...)."""
    name: str
    status: str
    requested: Any = None
    actual: Any = None
    tolerance: Any = None
    deviation: Any = None
    location: Any = None
    explanation: str = ""
    critical: bool = True

    def to_dict(self):
        return r(asdict(self))


@dataclass
class TestResult:
    test: str
    status: str = NOT_RUN
    summary: str = ""
    checks: list = field(default_factory=list)
    details: dict = field(default_factory=dict)
    artifacts: dict = field(default_factory=dict)
    critical: bool = True

    def add(self, check: Check):
        self.checks.append(check)
        return check

    def finalize(self, summary: str | None = None):
        """Derive status from checks unless already set to NOT RUN explicitly with no checks."""
        if self.checks:
            st = [c.status for c in self.checks]
            crit_fail = any(c.status == FAIL and c.critical for c in self.checks)
            if crit_fail:
                self.status = FAIL
            elif FAIL in st or WARNING in st:
                self.status = WARNING
            elif all(s == NOT_RUN for s in st):
                self.status = NOT_RUN
            elif NOT_RUN in st:
                self.status = WARNING
            else:
                self.status = PASS
        if summary:
            self.summary = summary
        return self

    def to_dict(self):
        return {
            "test": self.test,
            "category": CATEGORY.get(self.test, "Other"),
            "status": self.status,
            "critical": self.critical,
            "summary": self.summary,
            "checks": [c.to_dict() for c in self.checks],
            "details": r(self.details),
            "artifacts": self.artifacts,
        }


def not_run(test: str, reason: str, critical=True) -> TestResult:
    t = TestResult(test=test, status=NOT_RUN, summary=reason, critical=critical)
    return t


def compare(name, requested, actual, tol_minus, tol_plus, critical=True, location=None, explanation=""):
    """Compare a measured value against nominal with an asymmetric tolerance band."""
    if actual is None:
        return Check(name, FAIL if critical else WARNING, requested, None,
                     f"-{tol_minus}/+{tol_plus}", None, location,
                     explanation or "Feature could not be located or measured in the model.", critical)
    dev = actual - requested
    ok = (-tol_minus - 1e-9) <= dev <= (tol_plus + 1e-9)
    st = PASS if ok else (FAIL if critical else WARNING)
    tol = f"±{tol_plus}" if abs(tol_plus - tol_minus) < 1e-12 else f"-{tol_minus}/+{tol_plus}"
    return Check(name, st, requested, actual, tol, dev, location, explanation, critical)


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def setup_logging(outdir):
    os.makedirs(outdir, exist_ok=True)
    log.setLevel(logging.DEBUG)
    for h in list(log.handlers):
        log.removeHandler(h)
    fh = logging.FileHandler(os.path.join(outdir, "errors.log"), encoding="utf-8")
    fh.setLevel(logging.WARNING)
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    sh = logging.StreamHandler()
    sh.setLevel(logging.INFO)
    sh.setFormatter(logging.Formatter("[cadqa] %(message)s"))
    log.addHandler(fh)
    log.addHandler(sh)
    return log
