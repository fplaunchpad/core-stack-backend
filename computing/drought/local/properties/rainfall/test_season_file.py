"""The season file the stage writes (primer 2.4, 2.11; rainfall.season_rain, season_dry_spells).

seasons/<year>.tif has 7 onset/dry-spell bands then, for each of the 22 window starts (weeks 19..40) four bands, int16 with -32768 missing:
    onset_week, onset_day_of_year, onset_source, onset_earliest_day, onset_region, dry_spell_weeks, longest_dry_spell_weeks,
    trigger_w19, deviation_pct_w19, spi_x100_w19, dry_spell_w19, trigger_w20, ...
Cells that are not land (normals all missing, or onset region 0) are -32768 in every band, onset_week 0 is written before that. The trigger comes from the UNROUNDED dry spell,
deviation and SPI (rules.rain_trigger); the stored deviation is whole percent and the SPI is x100. Tags: season, rain_normal_years, onset_rule, onset_settings, kerala_onset, onset_source,
onset_region, deviation, spi. Returns the summary (normal_years, kerala_onset, onset_rain_share, onset_fallback_cells).
Use world.py: rain_world, put_past_years, put_weekly, put_regions, fake_onset; call rf.season_rain(paths, year, normals, history) directly. Start from: oracle.stored_percent, oracle.stored_spi.
"""
import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from computing.drought.local import onset, rainfall as rf, rules
from computing.drought.local.properties.rainfall import oracle, strategies as S
from computing.drought.local.properties.rainfall.world import COLS, ROWS, fake_onset, rain_world
from computing.drought.local.properties.scaffold import to_write
from computing.drought.local.store import band_names, read_bands, read_tags

SEASON = 1985
SEVEN = ["onset_week", "onset_day_of_year", "onset_source", "onset_earliest_day", "onset_region", "dry_spell_weeks", "longest_dry_spell_weeks"]


def make_season_file(world, weekly=5.0, normal=5.0, history_rain=5.0, week=22, **onset_args):
    world.put_marker()
    world.put_regions()
    world.put_weekly(SEASON, weekly)
    normals = np.full((52, ROWS, COLS), normal, np.float32)
    history = np.full((4, 25, ROWS, COLS), history_rain, np.float32)
    with fake_onset(world, week=week, **onset_args):
        return rf.season_rain(world.paths, SEASON, normals, history)


# A written example, to set the pattern: the file's bands are the seven onset/dry-spell ones, then four per window, in the order the later stages read them.
def test_SN1_the_bands_are_the_seven_onset_ones_then_four_for_each_window_from_week_19_to_week_40_in_order():
    """SN1. band_names(season_file) == the 7 names, then for w in 19..40: trigger_wWW, deviation_pct_wWW, spi_x100_wWW, dry_spell_wWW; 7 + 4 x 22 = 95 bands; the tags hold season, the
    normal years '1981-<season - 1>', the onset rule and the Kerala date."""
    with rain_world() as w:
        make_season_file(w)
        path = rf.season_file(w.paths, SEASON)
        names = SEVEN + [f"{kind}_w{start:02d}" for start in range(19, 41) for kind in ("trigger", "deviation_pct", "spi_x100", "dry_spell")]
        assert band_names(path) == names and len(names) == 95
        tags = read_tags(path)
        assert tags["season"] == str(SEASON) and tags["rain_normal_years"] == f"1981-{SEASON - 1}"
        assert tags["onset_rule"] == onset.RULE and tags["kerala_onset"] == "1985-05-25"


@to_write
@given(week=st.integers(19, 43), rain=st.integers(0, 60), normal=st.integers(1, 60))
def test_SN2_the_stored_deviation_is_the_percent_gap_to_the_normal_rounded_and_the_stored_spi_is_x100_rounded(week, rain, normal):
    """SN2. deviation_pct_wWW == oracle.stored_percent((4 rain - 4 normal) / (4 normal) x 100) within one whole number; spi_x100_wWW == oracle.stored_spi(...) for the fit of the history."""


@to_write
def test_SN3_the_trigger_is_one_when_any_of_the_three_evidences_fires_and_zero_otherwise_for_every_window():
    """SN3. Build cells with: a dry spell only, deviation <= -60 only, SPI < -1.5 only, none: trigger_wWW is 1, 1, 1, 0 (rules.rain_trigger; see dryness SC and rules RT)."""


@to_write
def test_SN4_the_trigger_is_decided_on_the_unrounded_numbers_while_the_file_keeps_the_rounded_ones():
    """SN4. [finding, primer 2.8] a deviation of -60.4 % fires the trigger and is stored as -60 (a stored -60 does not tell it from -59.6, which does not fire): the stored deviation cannot be used to rebuild the trigger at the limit. Pin both."""


@to_write
def test_SN5_dry_spell_weeks_and_longest_dry_spell_count_only_weeks_19_to_43_from_the_onset_week_on():
    """SN5. (the formula is dryness DS; here its storage) dry_spell_weeks and longest_dry_spell_weeks bands equal rainfall.season_dry_spells(dry, onset_week) per cell; a cell with onset week 30 and
    dry weeks 19-29 has dry_spell_weeks 0 (dry weeks before onset ignored)."""


@to_write
def test_SN6_the_dry_spell_flag_of_a_window_is_one_only_when_all_four_weeks_are_dry():
    """SN6. dry_spell_wWW == 1 iff weeks WW..WW+3 are all dry in that cell (rules.dry_spell_in_window); week 43's window (start 40) uses weeks 40-43."""


@to_write
def test_SN7_the_onset_bands_are_the_onsets_as_whole_numbers_with_the_week_zero_outside_land():
    """SN7. onset_week = the onset's week (int16) on land and 0 off land; onset_day_of_year and onset_earliest_day are to_int16 of the onset's day/earliest; onset_source, onset_region as in the onset;
    (fake_onset week=22, day=141: stored 22, 141)."""


@to_write
def test_SN8_a_cell_off_land_is_minus_32768_in_every_band_and_a_cell_on_land_never_is_for_the_onset_bands():
    """SN8. Region 0 on one cell and all-NaN normals on another: every band at those cells is -32768 except onset_week (0); the other cells have no -32768 in onset_week/region."""


@to_write
def test_SN9_the_summary_gives_the_share_of_india_cells_with_a_rain_onset_and_the_count_of_fallback_cells():
    """SN9. fake_onset(source=...) varied per cell: onset_rain_share == (cells with source 1 among land cells inside India) / (those cells), 4 decimals; onset_fallback_cells counts source 3 there; cells outside India do not count."""


@to_write
def test_SN10_the_file_is_on_the_chirps_grid_as_int16_with_minus_32768_as_nodata():
    """SN10. Same transform and shape as chirps_grid; dtype int16; nodata -32768; reading with read_bands gives NaN at the missing values."""


@to_write
def test_SN11_the_season_file_is_what_the_later_stages_read_by_band_name_for_the_twenty_windows_from_week_21():
    """SN11. classify and mws read trigger_wWW, deviation_pct_wWW, spi_x100_wWW for the windows they use (classify.read_rain/mws.LAYER_WINDOWS: weeks 21-40); the names exist for them and nothing is read by position."""


@to_write
def test_SN12_making_the_file_twice_from_the_same_inputs_gives_the_same_bands():
    """SN12. season_rain twice (file removed between): equal bands (the tag written_at may differ); no dependence on the order cells are processed."""
