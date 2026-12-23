"""One run at a time, and folders another user owns (primer 2.11; store.run_lock, run_in_progress, RunInProgress, not_writable, NotWritable).

store.run_lock(paths): a context manager that takes an exclusive lock on <drought>/.lock (creating the folder) or raises RunInProgress at once; the lock is
released when the block ends, with or without an error. store.run_in_progress(paths) tells whether a lock is held without taking it. store.not_writable(*roots)
returns a message naming the folders (and .lock files) this process cannot write, with the chown command that fixes it, or None; NotWritable (a
PermissionError) is what run_pipeline raises with it, before anything starts.
Use world.py (plumbing_world().paths); a read-only folder is made with os.chmod. Start from: nothing to generate; these are states.
"""
import os

import pytest

from computing.drought.local import pipeline
from computing.drought.local.properties.pipeline.world import plumbing_world
from computing.drought.local.properties.scaffold import to_write
from computing.drought.local.store import NotWritable, RunInProgress, not_writable, run_in_progress, run_lock


# A written example, to set the pattern: the lock is exclusive, and it is let go when the block ends, even through an error.
def test_RL1_a_second_run_is_refused_while_the_first_holds_the_lock_and_allowed_after_it_ends_even_through_an_error():
    """RL1. Inside `with run_lock(paths)`: run_in_progress is True and a second run_lock raises RunInProgress at once; after the block run_in_progress is
    False and the lock can be taken again; the same when the first block ends with an exception."""
    with plumbing_world() as w:
        assert run_in_progress(w.paths) is False                  # no lock file yet
        with run_lock(w.paths):
            assert run_in_progress(w.paths) is True
            with pytest.raises(RunInProgress):
                with run_lock(w.paths):
                    pass
        assert run_in_progress(w.paths) is False
        with pytest.raises(ZeroDivisionError):
            with run_lock(w.paths):
                1 / 0
        assert run_in_progress(w.paths) is False
        with run_lock(w.paths):                                    # and it can be taken again
            pass


@to_write
def test_RL2_taking_the_lock_creates_the_drought_folder_and_the_lock_file_where_paths_says():
    """RL2. After a run_lock on a data folder with no drought/ yet: paths.base exists and paths.lock_file (.lock in it) exists."""


@to_write
def test_RL3_asking_whether_a_run_is_in_progress_never_blocks_a_run():
    """RL3. run_in_progress(paths) while no lock is held leaves the lock free: a run_lock right after succeeds; it is False when the lock file does not exist."""


@to_write
def test_RL4_the_refusal_says_which_folder_is_in_use():
    """RL4. The RunInProgress message names paths.base ('Another run is using <folder>. Wait for it to finish.')."""


@to_write
def test_RL5_a_folder_this_process_cannot_write_is_named_with_the_fix():
    """RL5. not_writable(root) is None for a writable tree and for a root that does not exist; after os.chmod(folder, 0o500) it names that folder, the uid
    and gid, and 'chown -R <uid>:<gid> <root>'; restore the mode so the temporary folder can be deleted."""


@to_write
def test_RL6_the_message_lists_at_most_five_folders_and_counts_the_rest_and_includes_lock_files_that_cannot_be_written():
    """RL6. With 7 read-only subfolders: five are listed then 'and 2 more'; a .lock file with mode 0o400 in a writable folder is listed."""


@to_write
def test_RL7_run_pipeline_refuses_before_it_takes_the_lock_or_writes_anything_when_the_folder_is_not_writable():
    """RL7. With the drought folder read-only: run_pipeline raises NotWritable (a PermissionError) and creates no lock file, no status.json, and calls no
    stage (fake_stages records no call). Skip when running as root (root can write anywhere)."""


@to_write
def test_RL8_the_lock_is_held_across_processes_and_the_switch_to_the_checkout_owner_does_nothing_when_not_root():
    """RL8. A second PROCESS (subprocess running run_lock) is refused while this process holds the lock; run_as_checkout_owner(repo_dir) returns without
    changing uid when not root (it cannot be tested as root without side effects: leave to an observation)."""
