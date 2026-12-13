# src/setiastro/saspro/test_mode.py
"""
SASPRO_TEST_MODE=1: start SASpro for an automated test run.

A test launches the real app offscreen, opens images, runs tools and quits.
Nothing in it can answer a dialog, and it should not reach the network or
another SASpro that is open on the same machine. With the variable set:
  * the welcome window, first-run dialog and tip of the day are not shown,
    and the startup update check does not run;
  * quitting does not ask "Exit SASpro?";
  * the single-instance socket is private to this process, so the test
    neither hands its files to a running SASpro nor receives any.
Everything else runs as usual. Users never set this.
"""
import os


def enabled() -> bool:
    return os.environ.get("SASPRO_TEST_MODE", "").strip().lower() in ("1", "true", "yes", "on")
