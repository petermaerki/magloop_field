"""Like run_build_all.sh, but the slow s1p fits run for one antenna only.

Started by run_build_this.py in each antenna folder.
"""

from __future__ import annotations

import time
from pathlib import Path

from antennenvergleich import constants, run_0_s1p, run_1_h_field, run_2_html


def build_one(antenna_dir: Path) -> None:
    antenna_dir = antenna_dir.resolve()
    assert (antenna_dir / constants.ANTENNENDATEN_FILENAME).is_file(), antenna_dir

    start_s = time.monotonic()
    print(f"=== {antenna_dir.name} ===", flush=True)
    run_0_s1p.process_directories([antenna_dir])
    run_1_h_field.process_antenna(antenna_dir)
    # All antenna pages and the comparison page. Uses the existing
    # s1p_results of the other antennas.
    run_2_html.main()
    print(f"Fertig: {antenna_dir.name} in {time.monotonic() - start_s:.0f} s")
    print(f"  {antenna_dir / 'generated_antenna.html'}")
