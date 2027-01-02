# nash clean-up of 2 January 2027 (#605 rows, after uhf-d)

Gijs said yes on 2027-01-02 07:23Z to deleting, under `~/rang-data/outputs` on nash:
`20270101-uhfd-smoke90`, `20270101-uhfd-smoke90-failed-1`, `20270101-uhfd-smoke070` (the untimed
dev-smoke checks of the memory-limit-90 config), `20261229-night`, `20261226-fsd674`, and, after the
third uhf-d attempt's timing.json and results are saved, run/image and run/selfcal of pairs 2 and 3 of
`20270102-0653-release-timing-0.8.0-uhfd` (pair 1 kept).

`small-files.tgz`: every file under 2 MB (no FITS, MS, venvs, sources, wheels) of the first five, packed
before deletion, 1,801 files. `20261226-fsd674/K` (20.9 GiB) is kept: #596's and #534's scripts take it
as their first input (`ms596.py`, `sd534.py`). Only its run outputs go.
`20270102-uhfd-part2-delete.sh` does the pairs 2 and 3 step; it deletes only after every check passes.
