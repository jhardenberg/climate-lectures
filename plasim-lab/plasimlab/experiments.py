"""Create, submit and read PlaSim experiments (one directory and one Slurm job each)."""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

import numpy as np

from .srv import Accumulator

ROOT = os.environ.get("PLASIMLAB_ROOT", "/work/users/jost/plasim-lab")
TEMPLATE = os.path.join(ROOT, "build", "prec0")
EXPS = os.path.join(ROOT, "exps")
PLASIM = os.environ.get("PLASIM_SRC", "/work/users/jost/git/PLASIM")
APPDIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NCORES = 8
PARTITION = "felipe"
MAX_ACTIVE = 6          # experiments queued or running at the same time
MAX_YEARS = 100

DEFAULTS = {"co2": 360.0, "gsol0": 1367.0, "obliq": 23.44, "eccen": 0.0167}
LIMITS = {"co2": (1.0, 100000.0), "gsol0": (500.0, 3000.0),
          "obliq": (0.0, 90.0), "eccen": (0.0, 0.5),
          "tinit": (150.0, 350.0)}

JOB = """#!/bin/bash
#SBATCH -J plab-{id}
#SBATCH -p {partition}
#SBATCH -n {ncores}
#SBATCH --mem=4G
#SBATCH --time={minutes}
#SBATCH -o slurm.out
#SBATCH --open-mode=append
# PlaSim lab experiment {id}: years {y1} to {y2}
cd {expdir} || exit 1
export PYTHONPATH={appdir}
Y={y1}
status() {{ echo "{{\\"state\\": \\"$1\\", \\"year\\": $2, \\"time\\": $(date +%s)}}" > status.tmp && mv status.tmp status.json; }}
fail() {{ status "$1" $((Y-1)); exit 1; }}
trap 'fail cancelled' TERM INT
mkdir -p output restart series
for ((Y={y1}; Y<={y2}; Y++)); do
    status running $((Y-1))
    rm -f Abort_Message plasim_output ocean_output ice_output plasim_output.done
    {mpiexec} -np {ncores} ./{exe} > model.log 2>&1 &
    wait $! || fail failed
    [ -e Abort_Message ] && fail failed
    [ -s plasim_status ] || fail failed
    mv plasim_output plasim_output.done
    {python} -m plasimlab.post . $Y || fail failed
    {srv2nc} -m plasim_output.done output/PLA.$(printf %04d $Y).nc > /dev/null 2>&1
    rm -f plasim_output.done ocean_output ice_output
    cp plasim_status plasim_restart
    mv plasim_status restart/REST.$(printf %04d $Y)
    [ -e plasim_diag ] && mv plasim_diag output/DIAG.$(printf %04d $Y).txt
done
status done {y2}
"""


def _expdir(eid):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", eid):
        raise ValueError("bad experiment id")
    return os.path.join(EXPS, eid)


def _read_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json(path, obj):
    with open(path + ".tmp", "w") as f:
        json.dump(obj, f, indent=1)
    os.replace(path + ".tmp", path)


def _num(cfg, key, default):
    v = float(cfg.get(key, default))
    lo, hi = LIMITS[key]
    if not (lo <= v <= hi):
        raise ValueError(f"{key} must be between {lo:g} and {hi:g}")
    return v


def slurm_states():
    """{jobid: state} for my queued or running jobs."""
    try:
        out = subprocess.run(["squeue", "-h", "--me", "-o", "%i %T"],
                             capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return dict(line.split()[:2] for line in out.splitlines() if line.strip())


def list_ids():
    return sorted(os.path.basename(os.path.dirname(p))
                  for p in glob.glob(os.path.join(EXPS, "*", "exp.json")))


def last_restart(eid):
    files = sorted(glob.glob(os.path.join(_expdir(eid), "restart", "REST.*")))
    return files[-1] if files else None


def create(cfg):
    """Validate cfg, build the experiment directory and submit it."""
    name = str(cfg.get("name", "")).strip()
    eid = re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-")[:40]
    if not eid:
        raise ValueError("give the experiment a name")
    expdir = _expdir(eid)
    if os.path.exists(expdir):
        raise ValueError(f"an experiment called '{eid}' already exists")
    years = int(cfg.get("years", 10))
    if not 1 <= years <= MAX_YEARS:
        raise ValueError(f"years must be between 1 and {MAX_YEARS}")
    exp = {"id": eid, "name": name, "years": years, "created": time.time()}
    for k, d in DEFAULTS.items():
        exp[k] = _num(cfg, k, d)
    parent = str(cfg.get("parent") or "")
    exp["parent"] = parent
    if parent:
        restart = last_restart(parent)
        if not restart:
            raise ValueError(f"'{parent}' has no restart file to start from")
        exp["parent_year"] = int(restart.rsplit(".", 1)[1])
    else:
        exp["tinit"] = (_num(cfg, "tinit", 288.0)
                        if cfg.get("tinit") not in (None, "") else None)
        exp["ice"] = bool(cfg.get("ice"))
    if n_active() >= MAX_ACTIVE:
        raise ValueError(f"already {MAX_ACTIVE} experiments queued or running")

    os.makedirs(EXPS, exist_ok=True)
    shutil.copytree(TEMPLATE, expdir, symlinks=True,
                    ignore=shutil.ignore_patterns("most_plasim_run", "GUI.cfg",
                                                  "*.bmp", "output", "restart"))
    try:
        _namelists(expdir, exp)
        if parent:
            shutil.copy(restart, os.path.join(expdir, "plasim_restart"))
        elif exp["tinit"] is not None or exp["ice"]:
            tinit = exp["tinit"] if exp["tinit"] is not None else 288.0
            subprocess.run([os.path.join(PLASIM, "scripts", "earth.sh"),
                            f"{tinit:g}", "1" if exp["ice"] else "0"],
                           cwd=expdir, check=True, capture_output=True,
                           timeout=120)
        _write_json(os.path.join(expdir, "exp.json"), exp)
        _submit(exp, 1, years)
    except Exception:
        shutil.rmtree(expdir, ignore_errors=True)
        raise
    return exp


def _namelists(expdir, exp):
    def write(name, group, lines):
        with open(os.path.join(expdir, name), "w") as f:
            f.write(f" &{group}\n" + "".join(f" {l}\n" for l in lines) + " /END\n")

    pl = ["NOUTPUT     = 1", "NGUI        = 0", "N_START_YEAR= 1",
          "N_DAYS_PER_YEAR= 365", "N_RUN_YEARS = 1", "N_RUN_MONTHS= 0",
          "N_RUN_DAYS  = 0", "KICK        = 1", "MPSTEP      = 0",
          "NQSPEC      = 1", "NWPD        = 1", "NSYNC       = 1"]
    if not exp["parent"] and exp.get("tinit") is not None:
        pl.append(f"TGR         = {exp['tinit']:g}")
    write("plasim_namelist", "plasim_nl", pl)
    write("radmod_namelist", "radmod_nl", [f"CO2         = {exp['co2']:g}"])
    write("planet_namelist", "planet_nl",
          [f"ECCEN       = {exp['eccen']:g}", "MVELP       = 102.7",
           f"OBLIQ       = {exp['obliq']:g}", f"GSOL0       = {exp['gsol0']:g}",
           "NFIXORB     = 1"])


def _submit(exp, y1, y2):
    expdir = _expdir(exp["id"])
    exe = os.path.basename(glob.glob(os.path.join(expdir, "most_plasim_*.x"))[0])
    job = JOB.format(id=exp["id"], partition=PARTITION, ncores=NCORES,
                     minutes=10 + 2 * (y2 - y1 + 1), y1=y1, y2=y2,
                     expdir=expdir, appdir=APPDIR, exe=exe,
                     mpiexec="/usr/bin/mpiexec", python=sys.executable,
                     srv2nc=os.path.join(PLASIM, "scripts", "srv2nc"))
    with open(os.path.join(expdir, "job.sh"), "w") as f:
        f.write(job)
    _write_json(os.path.join(expdir, "status.json"),
                {"state": "queued", "year": y1 - 1, "time": time.time()})
    out = subprocess.run(["sbatch", "--parsable", "job.sh"], cwd=expdir,
                         capture_output=True, text=True, timeout=30)
    if out.returncode:
        raise RuntimeError("sbatch failed: " + out.stderr.strip())
    exp["jobid"] = out.stdout.strip().split(";")[0]
    _write_json(os.path.join(expdir, "exp.json"), exp)


def extend(eid, years):
    """Run more years of a finished or stopped experiment."""
    exp = _read_json(os.path.join(_expdir(eid), "exp.json"))
    if exp is None:
        raise ValueError("no such experiment")
    if status(exp)["state"] in ("queued", "running"):
        raise ValueError("experiment is still running")
    years = int(years)
    restart = last_restart(eid)
    if not restart:
        raise ValueError("no restart file to continue from")
    done = int(restart.rsplit(".", 1)[1])
    if years < 1 or done + years > MAX_YEARS:
        raise ValueError(f"total length must stay within {MAX_YEARS} years")
    if n_active() >= MAX_ACTIVE:
        raise ValueError(f"already {MAX_ACTIVE} experiments queued or running")
    shutil.copy(restart, os.path.join(_expdir(eid), "plasim_restart"))
    exp["years"] = done + years
    _submit(exp, done + 1, done + years)
    return exp


def cancel(eid):
    exp = _read_json(os.path.join(_expdir(eid), "exp.json"))
    if exp and exp.get("jobid"):
        subprocess.run(["scancel", exp["jobid"]], capture_output=True, timeout=30)


def delete(eid):
    expdir = _expdir(eid)
    exp = _read_json(os.path.join(expdir, "exp.json"))
    if exp is None:
        raise ValueError("no such experiment")
    if exp.get("protected"):
        raise ValueError("this experiment is protected")
    children = [e for e in list_ids()
                if (_read_json(os.path.join(EXPS, e, "exp.json")) or {}).get("parent") == eid]
    cancel(eid)
    shutil.rmtree(expdir)
    _live.pop(eid, None)
    return children


def status(exp, states=None):
    """State of an experiment, reconciling the job's own file with Slurm."""
    st = _read_json(os.path.join(_expdir(exp["id"]), "status.json"),
                    {"state": "queued", "year": 0})
    if st["state"] in ("queued", "running"):
        if states is None:
            states = slurm_states()
        if states is not None:
            s = states.get(str(exp.get("jobid")))
            if s is None:
                # job left the queue without writing a final state
                if time.time() - st.get("time", 0) > 30:
                    st["state"] = "failed"
            elif s == "PENDING":
                st["state"] = "queued"
    return st


def n_active():
    states = slurm_states() or {}
    n = 0
    for eid in list_ids():
        exp = _read_json(os.path.join(EXPS, eid, "exp.json"))
        if exp and str(exp.get("jobid")) in states:
            n += 1
    return n


_live = {}      # eid -> (year, Accumulator) for the year being computed
_cache = {}     # path -> parsed yearly json


def _year_json(path):
    if path not in _cache:
        d = _read_json(path)
        if d is None:
            return None
        _cache[path] = d
    return _cache[path]


def data(eid, states=None):
    """Config, status and global-mean series of one experiment."""
    expdir = _expdir(eid)
    exp = _read_json(os.path.join(expdir, "exp.json"))
    if exp is None:
        return None
    st = status(exp, states)
    years = []
    for path in sorted(glob.glob(os.path.join(expdir, "series", "*.json"))):
        d = _year_json(path)
        if d:
            years.append(d)
    live = None
    if st["state"] == "running":
        ynow = (years[-1]["year"] if years else 0) + 1
        if eid not in _live or _live[eid][0] != ynow:
            _live[eid] = (ynow, Accumulator())
        acc = _live[eid][1]
        try:
            acc.update(os.path.join(expdir, "plasim_output"), maps=False)
            monthly, ndays = acc.monthly()
            live = {"year": ynow, "monthly": monthly, "ndays": ndays}
        except (OSError, ValueError):
            _live.pop(eid, None)
    else:
        _live.pop(eid, None)
    return {"exp": exp, "status": st, "years": years, "live": live}


def mean_map(eid, var, nlast=5):
    """Mean of the annual-mean maps of the last nlast finished years."""
    files = sorted(glob.glob(os.path.join(_expdir(eid), "series", "*.npz")))[-nlast:]
    if not files:
        return None
    acc, lat, lon, lsm = None, None, None, None
    for path in files:
        with np.load(path) as z:
            f = _derived(z, var)
            acc = f if acc is None else acc + f
            lat, lon, lsm = z["lat"], z["lon"], z["lsm"]
    return {"lat": lat, "lon": lon, "lsm": lsm, "field": acc / len(files),
            "nyears": len(files),
            "last": int(os.path.basename(files[-1])[:4])}


def _derived(z, var):
    if var == "toa":
        return z["rst"] + z["rlut"]
    if var == "pr":
        return (z["prl"] + z["prc"]) * 86400e3
    if var == "olr":
        return -z["rlut"]
    return z[var].astype("f8")
