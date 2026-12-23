"""status.json and what each stage records in it (primer 2.11; store.read_status, update_status; pipeline.run_rain, run_cropland, run_region_stage,
run_classify, run_mws).

status.json (drought/status.json) is {"method_version", "updated_at", "shared": {"rain": {"seasons": {...}}}, "regions": {"india" | tile:
{"seasons": {...done...}, "cropland": {"normal": ..., "seasons": ...}, "vegetation": {...}, "mai": {...}, "mws": {...}}}}. read_status gives {} for a
missing or unreadable file; update_status(paths, change) applies change(status) and writes the file through a temporary file and a rename.
Each run_* records the seasons it finished (keys are the season as a string) and, for new rain, drops the regions' classify and mws records for
those seasons so they are made again. Use world.py (put_status, fake_stages); run the run_* functions with fake_stages or call update_status directly.
Start from: S.status_dicts(), S.SEASONS.
"""
import json

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from computing.drought.local import pipeline
from computing.drought.local.properties.pipeline import oracle, strategies as S
from computing.drought.local.properties.pipeline.world import fake_stages, plumbing_world
from computing.drought.local.properties.scaffold import to_write
from computing.drought.local.store import read_status, update_status

SLOW = settings(max_examples=20, deadline=None, suppress_health_check=list(HealthCheck))


@to_write
@pytest.mark.parametrize("content", [None, "", "not json", "[1, 2", "{"])
def test_SF1_a_missing_or_unreadable_status_file_reads_as_empty_and_never_raises(content):
    """SF1. read_status(paths) == {} when the file is absent, empty, or not valid JSON. (A JSON value that is not an object, such as [1], is returned as
    it is: pin or ask.)"""


@to_write
@SLOW
@given(content=S.status_dicts())
def test_SF2_an_update_keeps_what_was_there_adds_the_method_version_and_the_time_and_leaves_no_temporary_file(content):
    """SF2. put_status(content); update_status(paths, lambda s: s.setdefault('x', 1)): the file holds the old content plus x, 'method_version' (kept if
    present, 'v1' otherwise) and a new 'updated_at'; no <name>.<pid>.tmp is left in the folder."""


@to_write
@SLOW
@given(content=S.status_dicts())
def test_SF3_what_is_written_reads_back_the_same(content):
    """SF3. update_status with a change that sets the whole content, then read_status: equal (apart from updated_at); the file is sorted-key JSON."""


@to_write
@SLOW
@given(seasons=st.lists(S.SEASONS, min_size=1, max_size=3, unique=True))
def test_SF4_new_rain_results_make_every_region_classify_those_seasons_again(seasons):
    """SF4. run_rain with a status where regions 'india' and 'h25v07' have the season in 'seasons' and in 'mws': after the run those seasons are gone from
    both regions' 'seasons' and 'mws.seasons'; other seasons stay; the rain stage records each season as a string key with finished_at."""


@to_write
def test_SF5_a_season_the_stage_skipped_keeps_its_first_finished_at_and_one_it_wrote_gets_a_new_one():
    """SF5. For cropland, vegetation, mai: `if season in written or str(season) not in done`: a runnable season not written this run keeps the finished_at
    it had; one written is stamped again; one never recorded is stamped. The cropland normal is recorded once (setdefault) with years 2017-2024."""


@to_write
def test_SF6_classify_and_mws_record_a_season_only_when_their_file_exists():
    """SF6. With fake_stages that do not write the summary file (classify) or layer file (mws): the season is not recorded; with them: classify records
    state 'done', method_version, finished_at and the published path; mws records finished_at and the layer path."""


@to_write
def test_SF7_a_stage_that_cannot_run_for_a_season_records_nothing_for_it_and_logs_why():
    """SF7. fake_stages(runnable={'rain': {2023}}): seasons not runnable are skipped with an info message ('inputs incomplete for ...') and not recorded; with
    none runnable the stage module is not called at all."""


@to_write
def test_SF8_regions_do_not_mix_their_records():
    """SF8. A tile run records under regions['h25v07'] and the all-India run under regions['india']; shared rain under 'shared' whichever region runs it."""


@to_write
def test_SF9_the_old_baselines_entry_of_the_rain_record_is_dropped():
    """SF9. run_rain removes shared.rain.baselines (from the earlier fixed 1991-2020 normals) and keeps the other keys."""


@to_write
def test_SF10_successive_updates_inside_the_lock_do_not_lose_each_other():
    """SF10. Two update_status calls one after the other, each adding a key: both keys are in the file."""


@to_write
@SLOW
@given(content=S.status_dicts())
def test_SF11_a_status_made_by_another_method_version_counts_for_nothing_when_seasons_are_listed(content):
    """SF11. status.season_states with method_version 'v0' in the file and a season 'done' in it: the season is not done (the status is read as empty)."""


@to_write
def test_SF12_the_updated_at_time_is_an_iso_time_to_the_second_and_moves_forward():
    """SF12. updated_at parses as an ISO datetime without fractions; a later update gives a value >= the earlier one."""
