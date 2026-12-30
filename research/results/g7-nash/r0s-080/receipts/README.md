# G7 §11 receipts (nash, 2026-12-30, measured)

Run root `nash:~/rang-data/outputs/20261230-r0s-080/`, runner `../` at b89daa279, A = main 5bd1022bd (declares 0.7.0),
B = PyPI 0.7.0. Exclusive hold 09:36-11:49 SAST; scoring shared, CHAIN-END 13:32 (`chain.log`, `DONE`).

- `tab.md`, `summary.json`: A/B wall 0.5935 [0.5914-0.5943] (median of triples), CPU 0.5778, peak RSS 0.826
  (GB = 10^9 bytes); all nine A/B image pairs pass the frozen bounds.
- `failed.txt`, `q38-*.json`: the three Q-conv runs failed before starting (`cannot sample T4 directory`: the T4 check
  in `../r0s.py` refused an empty tmpfs directory because `du -sb` reports 0 bytes). QuartiCal and WSClean never ran;
  per the plan nothing was repeated. Q moves to the tuned-CARACal paper hold (`research/caracal-rows-605.md`,
  amendment of 2026-12-30), so A/Q and B/Q here are "no claim".
- `rW*.json`, `rounds.json`, `pairs.json`, `check.json`, `build.json`, `input-check.json`: per-run records and checks.
