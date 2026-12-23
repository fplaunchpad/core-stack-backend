"""Scaffolding for the properties of the two satellite indicators: VCI (vegetation.py, primer 2.5) and MAI (moisture.py,
primer 2.6).

Layout, one test file per idea; every property has an id, used in its docstring, so they can be ticked off:

    strategies.py                   Hypothesis generators shared by the test files
    oracle.py                       restatements of the formulas (independent of vegetation.py and moisture.py)
    world.py                        MODIS-like composite files in a temporary folder, for the code that reads files
    test_scaffold.py                checks that the scaffolding itself works (these run)
    test_index_and_cloud_mask.py    ND1-ND6, CM1-CM5   NDVI/NDWI and the cloud mask (CM1 is written)
    test_window_max.py              WM1-WM8   the highest clear value of a window
    test_vci.py                     VC1-VC9, SV1-SV5   VCI of a value against its history, and the season's lower-of-two
    test_window_sums_and_mai.py     MS1-MS8, MI1-MI7   window ET and PET sums, and MAI
    test_block_files.py             BW1-BW5, BM1-BM5   the file-reading blocks (use world.py)
    test_stored_values.py           SR1-SR5   what changes because the layers are stored as whole numbers

Tests marked `to_write` are skipped: they hold the property in words and the generators to start from. Remove the marker
when the body is written.
"""
