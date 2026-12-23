"""run_pipeline with the stages replaced by recorders (primer 2.11; pipeline.run_pipeline, run_rain, run_cropland, run_region_stage, run_classify, run_mws).

world.fake_stages(world, runnable=None, summaries=None) replaces each stage module's run() (and status.stage_can_run) by a function that records
(stage, seasons), writes the files classify and mws are checked for, and returns what the real one does, so the whole runner can be exercised with a tiny mask
file and no data: put_mask(), then pipeline.run_pipeline(seasons=[...], data_dir=w.data_dir, lulc_dir=w.data_dir / 'lulc', tile=...).
Start from: S.SEASON_LISTS, S.stage_names(); oracle.STAGES.
"""
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from computing.drought.local import pipeline
from computing.drought.local.properties.pipeline import oracle, strategies as S
from computing.drought.local.properties.pipeline.world import fake_stages, plumbing_world
from computing.drought.local.properties.scaffold import to_write

SLOW = settings(max_examples=15, deadline=None, suppress_health_check=list(HealthCheck))


@to_write
@SLOW
@given(seasons=S.SEASON_LISTS)
def test_RP1_the_stages_run_in_order_each_called_once_with_the_runnable_seasons(seasons):
    """RP1. fake_stages calls == [('rain', S), ('cropland', S), ('vegetation', S), ('mai', S), ('classify', S), ('mws', S)] with S the sorted unique seasons."""


@to_write
@SLOW
@given(names=S.stage_names())
def test_RP2_only_the_stages_asked_for_run_and_in_run_order(names):
    """RP2. run_pipeline(stages=names): the recorded stages equal oracle.stage_list(names) (all stages if the list is empty); stages not asked for are not called."""


@to_write
def test_RP3_a_season_a_stage_cannot_run_is_left_out_of_that_stage_only_and_a_stage_with_none_is_not_called():
    """RP3. fake_stages(runnable={'rain': {2022}, 'cropland': {2022, 2023}, ...}): rain is called with [2022] only, cropland with both; a stage whose runnable set
    is empty has no call; the other stages are unaffected."""


@to_write
def test_RP4_every_stage_that_ran_records_its_seasons_in_status_json_and_the_summary_states_follow():
    """RP4. After a run: status.json has shared.rain.seasons and regions.india.{cropland, vegetation, mai, mws}.seasons and regions.india.seasons (classify, state 'done')
    for each season run; summary['states'] has one entry per season (see ST9, SF4-SF8)."""


@to_write
def test_RP5_rerun_deletes_the_chosen_stages_files_first_then_the_run_makes_them_again():
    """RP5. Put classify and mws files for 2023; run_pipeline(stages='classify,mws', rerun_stages='classify'): summary['removed'] lists the 3 classify files; the
    fake classify recreates them; the mws file is not removed (not in rerun) but mws runs again."""


@to_write
def test_RP6_a_tile_run_works_on_the_tiles_window_and_records_under_the_tiles_key():
    """RP6. run_pipeline(tile='h25v07'): summary['region'] == 'h25v07'; the stages get the window (10, 10, 30, 30) of the world's grid (fake records its region
    argument), the all-India run gets the whole grid; the status record is under regions['h25v07']."""


@to_write
def test_RP7_a_run_is_refused_while_another_holds_the_lock_and_before_the_status_file_is_touched():
    """RP7. With run_lock held: run_pipeline raises RunInProgress, no stage is called, and status.json is not created or changed."""


@to_write
def test_RP8_a_missing_mask_stops_the_run_before_anything_else_with_a_message_naming_the_download_script():
    """RP8. No modis_india_mask.tif: FileNotFoundError from load_grid (before the lock); no stage called; no files created in drought/ except what not_writable
    needs (nothing)."""


@to_write
def test_RP9_a_stage_that_fails_leaves_the_lock_released_and_the_earlier_stages_recorded():
    """RP9. The classify fake raises: the exception propagates, the lock is free afterwards (run_in_progress False), rain/cropland/vegetation/mai are recorded in
    status.json, classify and mws are not."""


@to_write
def test_RP10_running_again_with_nothing_new_calls_the_stages_but_writes_nothing_and_keeps_the_finished_times():
    """RP10. A second run with the fakes returning [] (nothing written because everything is current): finished_at values in status.json are unchanged for seasons
    already recorded; the summary is the same. (The real stages skip current files themselves: mws.is_current, share_current, season_is_current.)"""
