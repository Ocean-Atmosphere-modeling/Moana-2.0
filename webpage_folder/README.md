# webpage_folder

Webpages of the project, and the scripts that make their figures.

- `tide_page.html`: how `scripts/make_tides.py` works. Figures: `fig_*.py` (tide file, TPXO).
- `data_briefing.html`: are the input files ready for a one-month run from 2026-01-01? Figures: `fig_data_*.py`.
- `cpp_header_page.html`: is `Apps/moana/Include/moana.h` still valid for the pinned ROMS (roms-4.2-39)? What RI_SPLINES and ANA_DQDSST do. No figures.
- `common.py`: paths, colours and small helpers for all figure scripts.
- Each `fig_*.py` writes one PNG to `figures/`, which the pages load.

Make all figures (in the `moana_python` environment):

    cd webpage_folder
    for s in fig_*.py; do python $s; done
