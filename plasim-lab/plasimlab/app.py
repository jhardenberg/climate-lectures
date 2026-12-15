"""PlaSim lab web app: python -m plasimlab.app [port]

Listens on localhost only. Every request needs the access token (stored in
ROOT/token); open the address printed at start, also kept in ROOT/url, once
and a cookie keeps the browser logged in.
"""
import hmac
import os
import secrets
import sys
import threading

import plotly
from flask import (Flask, abort, jsonify, make_response, redirect, request,
                   send_file, send_from_directory)

from . import experiments as E

app = Flask(__name__, static_folder=None)
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
PLOTLY_JS = os.path.join(os.path.dirname(plotly.__file__), "package_data",
                         "plotly.min.js")


def _token():
    path = os.path.join(E.ROOT, "token")
    if not os.path.exists(path):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(24))
    with open(path) as f:
        return f.read().strip()


TOKEN = _token()
LOCK = threading.Lock()   # the live-output readers are not thread-safe


@app.before_request
def check_token():
    given = request.args.get("token")
    if given and hmac.compare_digest(given, TOKEN):
        resp = make_response(redirect(request.path))
        resp.set_cookie("plasimlab", TOKEN, httponly=True, samesite="Strict",
                        max_age=180 * 86400)
        return resp
    if not hmac.compare_digest(request.cookies.get("plasimlab", ""), TOKEN):
        abort(403)
    if request.method != "GET" and request.headers.get("X-Plasimlab") != "1":
        abort(403)      # blocks cross-site form posts


@app.errorhandler(ValueError)
def bad_request(e):
    return jsonify(error=str(e)), 400


@app.errorhandler(RuntimeError)
def server_error(e):
    return jsonify(error=str(e)), 500


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.get("/static/<path:name>")
def static_file(name):
    return send_from_directory(STATIC, name)


@app.get("/plotly.min.js")
def plotly_js():
    return send_file(PLOTLY_JS, mimetype="application/javascript", max_age=86400)


@app.get("/api/experiments")
def api_list():
    states = E.slurm_states()
    with LOCK:
        out = [d for d in (E.data(eid, states) for eid in E.list_ids()) if d]
    out.sort(key=lambda d: d["exp"].get("created", 0))
    return jsonify(experiments=out, defaults=E.DEFAULTS, limits=E.LIMITS,
                   max_years=E.MAX_YEARS, ncores=E.NCORES)


@app.post("/api/experiments")
def api_create():
    return jsonify(E.create(request.get_json(force=True)))


@app.post("/api/experiments/<eid>/extend")
def api_extend(eid):
    return jsonify(E.extend(eid, request.get_json(force=True).get("years", 0)))


@app.post("/api/experiments/<eid>/cancel")
def api_cancel(eid):
    E.cancel(eid)
    return jsonify(ok=True)


@app.delete("/api/experiments/<eid>")
def api_delete(eid):
    return jsonify(ok=True, children=E.delete(eid))


@app.get("/api/map")
def api_map():
    """Mean map of `var` for experiment `exp`, minus `ref` when given."""
    var = request.args.get("var", "tas")
    if var not in ("tas", "ts", "sic", "pr", "toa", "olr", "clt", "snd", "rst"):
        raise ValueError("unknown variable")
    nlast = max(1, min(30, int(request.args.get("n", 5))))
    m = E.mean_map(request.args["exp"], var, nlast)
    if m is None:
        return jsonify(error="no finished years yet"), 404
    field = m["field"]
    ref = request.args.get("ref")
    if ref:
        r = E.mean_map(ref, var, nlast)
        if r is None:
            return jsonify(error="reference has no finished years"), 404
        field = field - r["field"]
    return jsonify(lat=m["lat"].round(3).tolist(), lon=m["lon"].tolist(),
                   lsm=m["lsm"].round(2).tolist(),
                   field=field.round(4).tolist(), nyears=m["nyears"],
                   last=m["last"])


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8321
    url = f"http://localhost:{port}/?token={TOKEN}"
    print(f"PlaSim lab: {url}", flush=True)
    # keep the address where only the owner can read it back
    path = os.path.join(E.ROOT, "url")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(url + "\n")
    os.chmod(path, 0o600)
    from waitress import serve
    serve(app, host="127.0.0.1", port=port, threads=4)


if __name__ == "__main__":
    main()
