"""Studio core: paths, project state, caches, compact output, Blender runner.

Token-efficiency contract: every command prints a SHORT summary (<= ~20 lines).
Full logs go to <project>/logs/, full data to JSON files. Use --verbose to see more.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

STUDIO_HOME = Path(os.environ.get("STUDIO_HOME", Path(__file__).resolve().parent.parent))
PKG = STUDIO_HOME / "studio"
BL_SCRIPTS = PKG / "blender"
CACHE = Path(os.environ.get("STUDIO_CACHE", Path.home() / ".cache" / "3d_studio"))
PROJECTS = Path(os.environ.get("STUDIO_PROJECTS", STUDIO_HOME / "projects"))
VERBOSE = False


# ---------------------------------------------------------------- output
def say(*a):
    print(*a, flush=True)


def jdump(obj, path: Path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str))
    tmp.replace(path)


def jload(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    return json.loads(p.read_text())


def compact_error(text: str, max_lines: int = 12) -> str:
    """Reduce a long log to the lines that matter: traceback tail + error lines, deduplicated."""
    lines = text.splitlines()
    keep = []
    tb = [i for i, l in enumerate(lines) if l.startswith("Traceback")]
    if tb:
        keep = lines[tb[-1]:]
        # keep last 3 frames + the exception line
        frames = [i for i, l in enumerate(keep) if l.strip().startswith("File ")]
        if len(frames) > 3:
            keep = keep[:1] + keep[frames[-3]:]
    else:
        pat = re.compile(r"(error|fail|exception|cannot|not found|invalid)", re.I)
        seen = {}
        for l in lines:
            if pat.search(l):
                k = re.sub(r"\d+", "#", l.strip())[:160]
                seen[k] = seen.get(k, 0) + 1
        keep = [f"{k}  (x{n})" if n > 1 else k for k, n in seen.items()]
    if len(keep) > max_lines:
        keep = keep[:2] + ["..."] + keep[-(max_lines - 3):]
    return "\n".join(keep) or (lines[-1] if lines else "(empty log)")


def sha256_file(path, limit_mb: int = 2048) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:20]


def sha_obj(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


# ---------------------------------------------------------------- environment
def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def bpy_available() -> bool:
    try:
        import importlib.util
        return importlib.util.find_spec("bpy") is not None
    except Exception:
        return False


def blender_cmd(script: Path, args: list[str]) -> list[str]:
    """Prefer an explicit BLENDER binary, then the bpy module, then `blender` on PATH."""
    exe = os.environ.get("BLENDER")
    if exe:
        return [exe, "-b", "--factory-startup", "-noaudio", "-P", str(script), "--", *args]
    if bpy_available():
        return [sys.executable, str(script), "--", *args]
    if have("blender"):
        return ["blender", "-b", "--factory-startup", "-noaudio", "-P", str(script), "--", *args]
    raise SystemExit("Blender not found: pip install bpy==5.3.0 (Python 3.13) or set BLENDER=/path/to/blender")


def run_blender(script: str, args: list[str], log: Path, timeout: int = 7200, result: Path | None = None):
    """Run a studio Blender script headless. Output -> log file. Returns parsed result JSON or raises."""
    script_path = BL_SCRIPTS / script
    log = Path(log)
    log.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, STUDIO_HOME=str(STUDIO_HOME), PYTHONPATH=str(BL_SCRIPTS) + os.pathsep + os.environ.get("PYTHONPATH", ""))
    t0 = time.time()
    with open(log, "w") as lf:
        p = subprocess.run(blender_cmd(script_path, args), stdout=lf, stderr=subprocess.STDOUT, env=env, timeout=timeout)
    dt = time.time() - t0
    text = log.read_text(errors="replace")
    if p.returncode != 0 or "STUDIO_FAILED" in text:
        raise RuntimeError(f"{script} failed after {dt:.0f}s (log: {log})\n" + compact_error(text))
    if VERBOSE:
        say(text[-4000:])
    return jload(result) if result else {"seconds": round(dt, 1)}


def run(cmd: list[str], log: Path | None = None, check=True, timeout=7200) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if log:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text(" ".join(map(str, cmd)) + "\n" + p.stdout + "\n" + p.stderr)
    if check and p.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed: " + compact_error(p.stderr or p.stdout))
    return p


# ---------------------------------------------------------------- projects & state
class Project:
    def __init__(self, name_or_path: str):
        p = Path(name_or_path)
        self.root = p if (p.exists() and p.is_dir()) else PROJECTS / name_or_path
        self.name = self.root.name

    # standard layout
    @property
    def spec(self):
        return self.root / "sequence.json"

    @property
    def state_path(self):
        return self.root / "state.json"

    def d(self, sub: str) -> Path:
        q = self.root / sub
        q.mkdir(parents=True, exist_ok=True)
        return q

    @property
    def blend(self):
        return self.d("build") / "scene.blend"

    @property
    def events(self):
        return self.d("build") / "events.json"

    def exists(self):
        return self.root.exists()

    def state(self) -> dict:
        return jload(self.state_path, {"project": self.name, "stage": "new", "stages": {}, "decisions": [], "tasks": [], "notes": []})

    def save_state(self, st: dict):
        st["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
        jdump(st, self.state_path)

    def mark(self, stage: str, **info):
        st = self.state()
        st["stage"] = stage
        st.setdefault("stages", {})[stage] = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), **info}
        self.save_state(st)

    def load_spec(self) -> dict:
        if not self.spec.exists():
            raise SystemExit(f"no sequence.json in {self.root}; run `studio new` or write one (see templates/)")
        return json.loads(self.spec.read_text())


def asset_cache_path(asset: Path) -> Path:
    return CACHE / "inspect" / f"{sha256_file(asset)}.json"
