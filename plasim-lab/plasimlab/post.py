"""Postprocess one finished model year: python -m plasimlab.post EXPDIR YEAR

Reads EXPDIR/plasim_output.done (daily raw output of the year just completed) and
writes EXPDIR/series/YYYY.json (monthly and annual global means) and
EXPDIR/series/YYYY.npz (annual-mean maps).
"""
import json
import os
import sys

import numpy as np

from .srv import Accumulator, gauss_grid


def main(expdir, year):
    year = int(year)
    acc = Accumulator().update(os.path.join(expdir, "plasim_output.done"))
    monthly, ndays = acc.monthly()
    out = {"year": year, "monthly": monthly, "ndays": ndays,
           "annual": acc.annual()}
    sdir = os.path.join(expdir, "series")
    os.makedirs(sdir, exist_ok=True)
    lat, _ = gauss_grid(acc.nlat)
    lon = np.arange(acc.nlon) * 360.0 / acc.nlon
    np.savez_compressed(os.path.join(sdir, f"{year:04d}.npz"),
                        lat=lat, lon=lon, **acc.maps())
    tmp = os.path.join(sdir, f"{year:04d}.json.tmp")
    with open(tmp, "w") as f:
        json.dump(out, f)
    os.replace(tmp, os.path.join(sdir, f"{year:04d}.json"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
