# Typing the local drought pipeline: what it cost and what it showed

Question: does adding type annotations to `computing/drought/local` change how many properties are worth testing, or of what kind?
This file records the typing side (numbers and what the tools found). The property comparison is a separate step (see the end).

## The three states, each tagged in git

| State | Tag / commit | Coverage (typed / typable) | Pyrefly `default` errors | Pyrefly `strict` errors | Typeguard on the suite |
|---|---|---|---|---|---|
| Untyped | `drought-props-untyped` | 1.3 % (11 / 819) | 25 | 645 (580 are unannotated parameters) | not applicable |
| `pyrefly infer`, as generated | `drought-types-inferred` | 32 % (258 / 819) | 40 | not counted | 13 tests fail (four wrong annotations) |
| Completed and corrected | this branch | 97.7 % (788 / 820) | 66 | 72 | 1 test fails (a maintainers' test, see below) |
| Refined (closed name sets, NumPy scalars, overloads) | this branch | 100 % (810 / 823; 13 are `NDArray[Any]`) | 62 | 68 | the same 1 test |

Numbers are for the 15 modules of `computing/drought/local` (config, weeks, rules, grid, store, status, onset, rainfall, vegetation, moisture,
cropland, classify, mws, pipeline, download), Pyrefly 1.5.3, `--python-version 3.10` (production is Python 3.10), no `pyrefly.toml`
(the hydrology branch's `pyrefly.toml` sets `preset = "default"`; pass `--preset` on the command line here).

Executable code is unchanged: with annotations, imports and new type names stripped, and tuple assignments split, the syntax tree of every
module equals the one in `drought-props-untyped`. Suite without typeguard: 701 passed, 549 skipped, 4 xfailed before and after.

## What `pyrefly infer` did

Run to a fixed point (four passes). It adds only what it can prove from the code: return types, parameters with defaults or one typed call site.
It left two thirds of the items untyped and got some wrong: `causality_columns -> list[...list[None]]`, `latitude_limit(kerala: int)` (the code and tests use floats),
`to_sinusoidal(coords: int)`, `layer_path(short_name: dict | int | str)`, `chirps_days_on_server(http: Session)`, bare `ndarray` everywhere (Pyrefly's `default` count went from 25 to 40, mostly `bad-return`), `Module[...]` (invalid, a NameError at import) and `typing.Self` (Python 3.11 and up; production is 3.10).

## What typeguard found

Typeguard checks every annotation against the real values during the tests. On the inferred state it found four wrong annotations (13 failing tests).
During completion, the first typeguard run over the low-level modules had 40 failures, all over-narrow annotations, mostly in `rules.py`: the functions take lists, `np.bool_`
and plain ints, so their inputs had to be `ArrayLike`, not `float | NDArray`. A second pass found `_uint16` (called with a list) and `_ints`.

Remaining failure: `test_download.py::ChirpsListingTests::test_refused_listing_leaves_the_rest_for_the_next_run` passes `http=None` to `run_chirps`, annotated `Session`.
The listing function is mocked there, so the value is never used. The annotation was kept (the code needs a real session in production).

The functions of `download.py` that the maintainers' tests never reach were exercised separately under typeguard with realistic inputs (layer paths, composites,
CRS comparison, env file, manifests, granule parsing, GeoTIFF writing, the India mask and MODIS grid): no type errors.

## What Pyrefly still reports (66 at `default`)

About 40 are limits of the tools, not of the code: Pyrefly's bundled rasterio/shapely stubs use numpy 2's `ndarray` while this project has numpy 1.26 (two unrelated
`ndarray` classes), rasterio's `Window` offsets are typed `float`, scipy has no stubs, and the rasterio stub for `update_tags` is wrong.

The rest are places where the types show a real inconsistency, not bugs that fail today:
- scalar-or-array unions: `grid.lonlat_at` can return scalars but `grid.lookup_index` takes only arrays (`classify.py`, `mws.py`); `rules.dry_weeks`, `dry_spell_in_window`
  and `dry_spell_weeks` return `NDArray | np.bool_` while `rainfall.season_dry_spells` takes arrays (about six errors); overloads would remove them;
- Optional values that are never `None` when used but are not narrowed (`vegetation.py`, `cropland.py`, seven errors that predate the annotations);
- `download.download_granule` declared `Path` but Pyrefly cannot prove its retry loop always returns or raises; `pipeline.stage_list` has a redundant `str()`.

Counts by kind can be regenerated with `pyrefly check --preset default --python-version 3.10 --output-format json <modules>`.

## Refinements after the completed state

- `arrays.py`: `Scalar` and `ScalarOrArray` replace `float | NDArray[Any]` in onset, rainfall and cropland, so NumPy scalars (`np.float32`, `np.int64`) are accepted;
  checked under typeguard. This closes the gap described below.
- `config.py`: `Stage`, `Product` and `InputName` are `Literal` types, used by `pipeline` (`STAGES`, `stage_list`, `season_outputs`, `clear_outputs`),
  `status` (`STAGE_INPUTS`, `stage_can_run`, `stages_done`, the gap lists) and `Paths.modis`/`modis_layer`; `status.SeasonState` types the four states.
  Under typeguard an unknown stage or product is now a `TypeCheckError` where the code raises `KeyError` (or, for `stage_list`, a `ValueError` for strings, which stays).
- `grid.lonlat_at` and `sinusoidal_xy` have overloads: array in, arrays out. This removed the four Pyrefly errors where their result met `lookup_index`.
- The 19 module constants assigned as tuples got their types from declarations on the lines above (`NONE: int` ...), with no change to the assignments.

## What could not be added, and why

- Overloads for the `rules` functions (`dry_weeks`, `dry_spell_in_window`, `dry_spell_weeks`): whether an array comes back depends on the input's number of dimensions
  (a 1-D input gives a NumPy scalar), and NumPy's types cannot say that. A wrong overload would make typeguard fail on the tests' 1-D inputs. The shape contract stays in the tests.
- Dtypes on the 80 or so `NDArray[Any]`: typeguard checks that a value is an `ndarray` but not its dtype, so a dtype claim could not be verified at run time, and Pyrefly's
  rasterio stubs are mismatched (above). Where the code fixes a dtype it is already stated (`np.uint8` class codes, `np.float32` bands).
- Units (percent, percent x 100, millimetres) and the shape of `status.json` (a nested `TypedDict`): both would need casts or changes to the code that builds them.

## Annotations that are less accurate than they look

- Numpy scalars: `float | NDArray[Any]` rejected `np.float32` and `np.int64`, which the code accepts (only `np.float64` is a `float` subclass).
  Nothing in the tests passed them, so typeguard was silent; the refinement above fixed the annotations, but no test covers it.
- `rainfall.spi` fails with a `TypeError` when every argument is a scalar (it assigns into a 0-d result); the type cannot say "at least one array".
- `Granule` and `ModisGrid` are `Protocol`s describing `SimpleNamespace` values; typeguard checks them only loosely.

## Reproduce

    python -m pytest computing/drought/local/properties                      # typeguard is on in this folder's pytest.ini
    python -m pytest computing/drought/local --typeguard-packages=computing.drought.local
    pyrefly coverage report computing/drought/local/*.py                     # summary: n_typed, n_typable, n_any
    git diff drought-props-untyped -- computing/drought/local/*.py

## Still to do: the property comparison

Compare the property list written before typing (the nine scaffold folders at `drought-props-untyped`, about 620 test functions, ids in each folder's `__init__.py`)
with one derived afresh from the typed code and the primer, without looking at the first list. Per property record: unchanged, now enforced by the types (redundant), or new
because of what the types showed. Also record the kind of each (oracle, metamorphic, invariant, example, error case, stateful).
