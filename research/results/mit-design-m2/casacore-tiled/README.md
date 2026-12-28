# Tables with known content: tiled storage managers (for the M2 spec)

Written on glacier on 2026-12-28 by python-casacore (version in manifest.json) inside the docker image
rang-ms-reader:local (python-casacore 3.8.1) under WSL, through its public Python API only. Each table has one
array column DATA and the keyword NOTE.

Cell values, for row r and array index (i, j) of a 2-D cell (Fortran-order axes as casacore shows them to Python):
- float and double: r*1000 + i*10 + j
- complex and dcomplex: (r*1000 + i*10 + j) - 1j*(r*1000 + i*10 + j)
- boolean: (i + j + r) % 3 == 0

manifest.json lists per table the storage manager, value type, rows, each row's cell shape (the variable-shape
table uses (4, 8), (4, 12), (4, 16) in turn), the default tile shape asked for, the files written, and whether
python-casacore read every cell back equal.
