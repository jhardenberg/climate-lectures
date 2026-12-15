# Climate lectures: interactive models

Four small interactive models that accompany the lectures on energy balance
models and tipping points of the course *The Climate System*
(Jost von Hardenberg). Each one is a single self-contained HTML page: change a
control parameter and watch the plots from the slides respond.

A live copy is at <https://climate-web.polito.it/climate-lectures/>.

## The models

| Page | What it shows |
|---|---|
| [`budyko-sellers-ebm.html`](budyko-sellers-ebm.html) | **Budyko–Sellers bistability.** The 0-dimensional energy balance model `C dT/dt = (S/4)(1 − α(T)) − εσT⁴` with a temperature-dependent albedo. Three linked plots: absorbed against emitted energy, the potential `V(T)` with a rolling ball, and the bifurcation diagram of equilibrium temperature against solar constant. Move the solar constant, or slide along the equilibrium curve (including the unstable branch), and run a sweep to trace the hysteresis loop between the present climate and Snowball Earth. |
| [`daisyworld.html`](daisyworld.html) | **Daisyworld homeostasis.** The Watson and Lovelock model: black and white daisies whose growth depends on local temperature and whose albedo feeds back on the planetary temperature. Shows the planet, the growth-rate parabola with each species' local temperature, and the steady states of daisy area and planetary temperature against solar luminosity, for increasing and decreasing luminosity. |
| [`bifurcation_tipping.html`](bifurcation_tipping.html) | **Bifurcation and noise tipping.** The energy balance model with white-noise forcing. Either ramp the solar constant slowly past the fold (bifurcation tipping) or hold it fixed just above the fold with strong noise (noise-induced tipping). Shows the potential, the bifurcation diagram, the temperature record, and two early warning signals (lag-1 autocorrelation and standard deviation over a sliding window), with a Kramers estimate of the expected waiting time. |
| [`rate_tipping.html`](rate_tipping.html) | **Rate-induced tipping.** A conceptual bistable system whose stability landscape shifts with an external forcing. A slow ramp is tracked; the same ramp done faster than a critical rate tips the system although no fold is crossed and there is no noise. Shows the moving landscape, the state against forcing with the basin-instability band, and the state and forcing records. The forcing can be ramped automatically or moved by hand. |

[`index.html`](index.html) is a landing page that links to the four models.

## Using them

Open any of the `.html` files in a web browser. Nothing needs to be installed
or built: each page contains its own markup, styles and script. The only
external resource is the typeface (IBM Plex, loaded from Google Fonts); without
a network connection the pages fall back to a system font and otherwise work
the same.

To publish them, copy the files to any web server, or enable GitHub Pages for
this repository (Settings → Pages → deploy from the main branch).

Each page has a "Light background" switch and otherwise follows the light or
dark setting of the browser.

## About the models and their parameters

These pages are teaching illustrations. Parameter values were chosen to show
the behaviour clearly and are listed at the bottom of each page; they are not
calibrated to the real climate system.

- **Budyko–Sellers bistability** uses S₀ = 1361 W/m², ε = 0.61 and a
  piecewise-linear albedo: 0.65 below 263.15 K, 0.30 above 283.15 K, linear in
  between. It is the globally averaged textbook reduction of the 1969 models
  of Budyko and Sellers, which were one-dimensional in latitude.
- **Daisyworld** uses the standard Watson and Lovelock values (albedos 0.25,
  0.75 and 0.5, death rate 0.3, optimum growth at 295.5 K), a linear rule for
  the local temperatures with q = 20, an absorbed flux of 917 W/m² at unit
  luminosity, and a 1% seed of each species that never dies.
- **Bifurcation and noise tipping** uses the same energy balance model with a
  smooth albedo, α(T) = 0.475 − 0.175 tanh((T − 273.15)/6), so that the fold is
  a regular saddle-node and the well flattens gradually. Noise amplitudes and
  time are in accelerated screen units.
- **Rate-induced tipping** uses
  `dx/dt = −0.4 (x − c)[(x − m(λ))² − w(λ)²]` with m = 1 + 2λ,
  w² = 0.81 (1 − λ) and c = −1. It is a conceptual model in arbitrary units,
  built to match the usual sketch of a shifting stability landscape.

## References

- M. I. Budyko (1969), The effect of solar radiation variations on the climate
  of the Earth, *Tellus* 21, 611–619.
- W. D. Sellers (1969), A global climatic model based on the energy balance of
  the Earth–atmosphere system, *Journal of Applied Meteorology* 8, 392–400.
- A. J. Watson and J. E. Lovelock (1983), Biological homeostasis of the global
  environment: the parable of Daisyworld, *Tellus B* 35, 284–289.
- P. Ashwin, S. Wieczorek, R. Vitolo and P. Cox (2012), Tipping points in open
  systems: bifurcation, noise-induced and rate-dependent examples in the
  climate system, *Philosophical Transactions of the Royal Society A* 370,
  1166–1184.

## Credits and license

The pages were written with the assistance of Claude (Anthropic), from the
lecture slides of the course.

Released under the [MIT License](LICENSE).
