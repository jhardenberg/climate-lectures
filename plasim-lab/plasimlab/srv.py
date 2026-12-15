"""Reader for PlaSim raw "service" output and global-mean diagnostics.

A service file is a sequence of Fortran unformatted records in pairs: an
8-integer header (code, level, date, time, nlon, nlat, ...) followed by the
field. The reader only returns complete records, so it can be used on a file
that the model is still writing.
"""
import struct

import numpy as np

# code -> short name of the surface fields we keep
CODES = {
    167: "tas",    # 2 m temperature [K]
    139: "ts",     # surface temperature [K]
    178: "rst",    # net solar radiation at top [W/m2]
    179: "rlut",   # net thermal radiation at top [W/m2], negative = upward
    176: "rss",    # net surface solar radiation [W/m2]
    177: "rls",    # net surface thermal radiation [W/m2]
    146: "hfss",   # surface sensible heat flux [W/m2]
    147: "hfls",   # surface latent heat flux [W/m2]
    142: "prl",    # large-scale precipitation [m/s]
    143: "prc",    # convective precipitation [m/s]
    164: "clt",    # total cloud cover [0-1]
    210: "sic",    # sea-ice cover [0-1]
    141: "snd",    # snow depth [m]
    230: "prw",    # precipitable water [kg/m2]
    172: "lsm",    # land-sea mask [0-1]
}
NAMES = [CODES[c] for c in sorted(CODES)]


def gauss_grid(nlat):
    """Gaussian latitudes (north to south) and normalised area weights."""
    x, w = np.polynomial.legendre.leggauss(nlat)
    lat = np.degrees(np.arcsin(x))[::-1]
    return lat, (w / w.sum())[::-1]


def _scan(path, offset, codes):
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        pos = offset
        while pos + 4 + 32 + 4 + 4 <= size:
            f.seek(pos)
            buf = f.read(44)
            (l1,) = struct.unpack("<i", buf[:4])
            if l1 not in (32, 64):
                raise ValueError(f"{path}: bad header length {l1} at {pos}")
            if l1 == 64:
                f.seek(pos)
                buf = f.read(76)
                head = struct.unpack("<8q", buf[4:68])
                (l2,) = struct.unpack("<i", buf[72:76])
            else:
                head = struct.unpack("<8i", buf[4:36])
                (l2,) = struct.unpack("<i", buf[40:44])
            dstart = pos + 4 + l1 + 4 + 4
            nxt = dstart + l2 + 4
            if nxt > size:
                break
            code, level, date, _, nlon, nlat = head[:6]
            npts = nlon * nlat
            if code in codes and level == 0 and npts > 0 and l2 % npts == 0:
                f.seek(dstart)
                dt = "<f4" if l2 // npts == 4 else "<f8"
                field = np.frombuffer(f.read(l2), dt).reshape(nlat, nlon)
                yield ("rec", int(date), int(code), field)
            pos = nxt
        yield ("end", pos)


class Accumulator:
    """Accumulates daily fields of one model year into monthly/annual means."""

    def __init__(self):
        self.offset = 0
        self.days = {}      # month -> set of dates seen
        self.gsum = {}      # (month, name) -> sum of global means
        self.gcnt = {}      # (month, name) -> number of records
        self.msum = {}      # name -> sum of 2-d fields
        self.mcnt = {}
        self.weights = None
        self.nlat = self.nlon = 0

    def update(self, path, maps=True):
        for rec in _scan(path, self.offset, CODES):
            if rec[0] == "end":
                self.offset = rec[1]
                break
            _, date, code, field = rec
            if self.weights is None:
                self.nlat, self.nlon = field.shape
                _, self.weights = gauss_grid(self.nlat)
            name = CODES[code]
            month = (date // 100) % 100
            gm = float((field.mean(axis=1) * self.weights).sum())
            self.days.setdefault(month, set()).add(date)
            k = (month, name)
            self.gsum[k] = self.gsum.get(k, 0.0) + gm
            self.gcnt[k] = self.gcnt.get(k, 0) + 1
            if maps:
                if name not in self.msum:
                    self.msum[name] = np.zeros(field.shape, "f8")
                    self.mcnt[name] = 0
                self.msum[name] += field
                self.mcnt[name] += 1
        return self

    def monthly(self):
        """{name: [12 values or None]} of global means, plus days per month."""
        out = {}
        for name in NAMES:
            if name == "lsm":
                continue
            out[name] = [
                (self.gsum[(m, name)] / self.gcnt[(m, name)]
                 if (m, name) in self.gcnt else None)
                for m in range(1, 13)
            ]
        ndays = [len(self.days.get(m, ())) for m in range(1, 13)]
        return out, ndays

    def annual(self):
        """{name: global annual mean}, weighted by the number of records."""
        out = {}
        for name in NAMES:
            if name == "lsm":
                continue
            s = sum(v for (m, n), v in self.gsum.items() if n == name)
            c = sum(v for (m, n), v in self.gcnt.items() if n == name)
            out[name] = s / c if c else None
        return out

    def maps(self):
        return {n: (self.msum[n] / self.mcnt[n]).astype("f4") for n in self.msum}
