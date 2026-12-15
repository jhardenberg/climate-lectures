# PlaSim lab

A web interface to run short experiments with the
[PlaSim](https://github.com/jhardenberg/PLASIM-LSG) climate model live in a
lecture: choose a few parameters, press Run, and watch the results arrive
while the model computes.

![PlaSim lab with a spin-up, a control and a 4×CO2 experiment](docs/screenshot.png)

Model set-up: T21 (5.6°), 10 levels, 50 m mixed-layer ocean with thermodynamic
sea ice, single precision. Each experiment is one Slurm job on 8 cores; one
model year takes about 40 s, so a 10-year run takes about 7 minutes. Several
experiments can run side by side.

## Using it

The app runs on the compute server and listens on localhost only. From the
laptop:

```bash
ssh -N -L 8321:localhost:8321 felipe.polito.it            # tunnel, leave it open
ssh felipe.polito.it cat /work/users/jost/plasim-lab/url   # prints the address
```

Open the printed address (`http://localhost:8321/?token=...`) once; afterwards
a cookie keeps the browser logged in. If the app is not running, start it on
the server with `app/run.sh` (for example inside `tmux`, or with `nohup`).

### The page

- **New experiment.** Name, number of years, CO₂ (with 1×, 2×, 4× buttons),
  solar constant, obliquity and eccentricity. *Start from* is either the last
  restart of a finished experiment (normally `spinup`) or a cold start. A cold
  start can be given a uniform initial surface temperature and an ice-covered
  ocean, to try for a snowball state.
- **Experiments.** Tick an experiment to plot it (up to 8). *Stop* ends a
  running one, *+ years* continues a finished one, *Delete* removes it with
  all its output. `spinup` cannot be deleted from the page.
- **Reference experiment** (top right). Changes in the Gregory plot, the map
  and the zonal mean are taken against it: the mean of its last 10 years for
  the Gregory plot, of its last 5 years for maps.
- **Global mean time series.** Thick line: annual means. Thin line: monthly
  means, which grow during the run. Variables: 2 m temperature, net, solar and
  longwave radiation at the top of the atmosphere, sea-ice area,
  precipitation, cloud cover, precipitable water, surface temperature.
- **Gregory plot.** Annual change in net top-of-atmosphere radiation against
  change in 2 m temperature, with the fit ΔN = F + λ ΔT. The table gives the
  forcing F, the feedback λ, the equilibrium warming and the warming per CO₂
  doubling. A fit needs 4 years and a 1 K temperature range.
- **Map and zonal mean.** Mean of the last 5 finished years, as a change from
  the reference.

### A lecture session

1. Run `control` (10 years, default values) and `4xCO2` (10 years, CO₂ 4×),
   both from `spinup`. They finish together in about 7 minutes.
2. Follow the temperature and the top-of-atmosphere imbalance as they evolve,
   then read forcing, feedback and sensitivity off the Gregory plot and the
   polar amplification off the zonal mean.
3. Other experiments: a lower solar constant, zero obliquity, or a cold start
   at 250 K with an ice-covered ocean and a reduced solar constant. Starting a
   new run from the end of a snowball run with high CO₂ shows the hysteresis.

With the first experiments (December 2026): the spin-up settles at 14.1 °C
after about 5 years; 4×CO₂ gives F = 8.9 W/m², λ = −0.89 W/m²/K and 10 K at
equilibrium, 5.0 K per doubling. The model's net radiation at the top is about
−0.8 W/m² in equilibrium; this cancels in the differences from the control.

## Where things are

On the server, under `/work/users/jost/plasim-lab` (set `PLASIMLAB_ROOT` to
change it):

| Path | Content |
|---|---|
| `app/` | this directory, copied with `./deploy.sh` |
| `url`, `token` | the address with its access token, readable by the owner only |
| `build/prec0/` | run-directory template with the model executable |
| `exps/<id>/` | one experiment |
| `exps/<id>/output/PLA.YYYY.nc` | monthly-mean model output, NetCDF4 |
| `exps/<id>/series/` | global means (`.json`) and annual-mean maps (`.npz`) used by the page |
| `exps/<id>/restart/REST.YYYY` | restart file at the end of each year |

Daily model output is reduced to these files after each year and then deleted.

## Installing

Requirements: a Slurm machine with `gfortran`, Open MPI, CDO and X11 headers
(for the PlaSim configurator), and conda.

```bash
# 1. the model
git clone https://github.com/jhardenberg/PLASIM-LSG /work/users/jost/git/PLASIM
cd /work/users/jost/git/PLASIM
./configure.sh
sed -i 's/-march=native/-march=x86-64-v3/' most_compiler most_compiler_mpi
sed -e 's/^Cores = 1/Cores = 8/' -e 's/^Double Precision = 1/Double Precision = 0/' \
    docs/examples/most-earth.cfg > most_lab.cfg
rm -rf plasim/bld/*
./most.x -c most_lab.cfg
mkdir -p /work/users/jost/plasim-lab/build
cp -r plasim/run /work/users/jost/plasim-lab/build/prec0

# 2. the app
mamba create -n plasimlab python=3.12 numpy flask plotly waitress
./deploy.sh                       # from this directory, or copy it to .../app
/work/users/jost/plasim-lab/app/run.sh
```

Then create the common starting point from the page: a 30-year cold start
called `spinup` with default values. Add `"protected": true` to
`exps/spinup/exp.json` so that it cannot be deleted from the page.

Notes:

- `-march=native` must be replaced on AVX-512 machines, where the model
  otherwise stops at the first step with a floating-point exception
  ([PLASIM-LSG#88](https://github.com/jhardenberg/PLASIM-LSG/issues/88)).
- Empty `plasim/bld/` when changing precision
  ([PLASIM-LSG#89](https://github.com/jhardenberg/PLASIM-LSG/issues/89)).
- Paths, partition (`felipe`), core count and limits are constants at the top
  of `plasimlab/experiments.py`; `PLASIM_SRC` and `PLASIMLAB_PYTHON` can also
  be set in the environment.
- The token stops other users of the server from reaching the app on
  localhost. Delete the `token` file and restart the app for a new one.

## Code

| File | Purpose |
|---|---|
| `plasimlab/srv.py` | reader for PlaSim's raw service-format output; works on a file that is still being written |
| `plasimlab/post.py` | per-year postprocessing, called by the job |
| `plasimlab/experiments.py` | experiment directories, namelists, job script, Slurm |
| `plasimlab/app.py` | web server (Flask, served by waitress) |
| `plasimlab/static/index.html` | the page (Plotly) |
