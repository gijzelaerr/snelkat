# SPDX-License-Identifier: MIT
# O12 kernel search, M4 round 2

29 December 2026, glacier, Windows. **Choose β/W = 2.30** for widths
10 and 16. This changes the standalone scalar coefficients to 23 and 36.8.
The round 1 sweep did **not** search β. It supplied 2.35 at every width.
I do not know the origin of that initial value. The experiment here is new.

## Inputs and decision

The only mathematical inputs are P06–P07 and O02, O06–O12 in the frozen
M4 spec, including its paper B (Barnett, Magland and af Klinteberg, eqs.
1.8 and 3.3–3.4, §3.1.1). No implementation, table, plan or wheel output
enters the calculation. [sweep.py](search/sweep.py) imports only the
standard library and NumPy. [raw.txt](search/raw.txt) records every reading
to 13 significant figures. From this directory with the README environment,
run the following command. No random draws are used.

```powershell
& $py -I -B -W ignore .\safe.py search\sweep.py | Set-Content -Encoding utf8 .\search\raw.txt
```

Test the round 1 supports W = 6, 10, 16, with one shared coefficient on
the grid 1.80 to 2.60 inclusive by 0.05. The lower and upper ends test
slower and faster decay of the window inside the same support. For each
candidate use the left-closed, right-open support of width W around
fractional centre c. Write s = j − c for each included integer j. Measure

```text
K(s) = exp(β (sqrt(1 − (2s/W)²) − 1))
R(x) = integral over [−W/2,W/2] of K(s) cos(2πsx) ds
F(c,x) = sum over j of K(s) exp(2πi sx) / R(x)
residual = |F(c,x) − 1|
```

The exact phasor is removed in F. The common phase origin cancels too.
Use s = W sin(θ)/2 and Gauss–Legendre quadrature over θ in [−π/2,π/2],
combining the symmetric nodes. Order 96 supplies R. Check orders 48, 64,
96 and 192 by max |R(previous)/R(next) − 1|. The 513 frequencies i/1024,
−256 ≤ i ≤ 256, include both endpoints of the largest automatic field
at padding 2. Calibration uses c = 2j/128 and validation (2j+1)/128 for
j = 0…63. Each entry below is the largest calibration / validation error.

Give a single axis one tenth of the nominal row target, 1e−7 for width
10 and 1e−13 for width 16. Width 6 misses even the looser budget in every
trial. Among the two remaining widths minimise the larger of the two
**calibration** errors divided by their respective row targets 1e−6 and
1e−12, breaking ties towards smaller β/W. The winning score is 0.0301992.
Reject a row pair at score ≥ 0.1. Other feasible pairs lose on score.
Require both held-out maxima within the same budgets and 96 to 192 change
≤ 1e−11. This search ranks a finite set in binary64. Roundoff is material
at width 16 and small score differences need not reproduce on other hosts.

| β/W | W = 6 | W = 10 | W = 16 | Pair decision |
|---:|---:|---:|---:|---|
| 1.80 | 1.6671e-4 / 1.6660e-4 | 2.5203e-7 / 2.5177e-7 | 1.8463e-11 / 1.7630e-11 | over budget |
| 1.85 | 1.4370e-4 / 1.4362e-4 | 1.6308e-7 / 1.6299e-7 | 6.1313e-12 / 5.9333e-12 | over budget |
| 1.90 | 1.1132e-4 / 1.1127e-4 | 9.2795e-8 / 9.2755e-8 | 1.7713e-12 / 1.7705e-12 | over budget |
| 1.95 | 7.4794e-5 / 7.4768e-5 | 4.9829e-8 / 4.9802e-8 | 1.4036e-12 / 1.4051e-12 | over budget |
| 2.00 | 5.1880e-5 / 4.8686e-5 | 4.0215e-8 / 4.0256e-8 | 5.6982e-13 / 5.6878e-13 | over budget |
| 2.05 | 3.5998e-5 / 3.5399e-5 | 3.2050e-8 / 3.2033e-8 | 3.1757e-13 / 3.1780e-13 | over budget |
| 2.10 | 3.0465e-5 / 3.0447e-5 | 1.5866e-8 / 1.5880e-8 | 1.5308e-13 / 1.5120e-13 | over budget |
| 2.15 | 3.9822e-5 / 3.9813e-5 | 8.4847e-9 / 8.3684e-9 | 1.0048e-13 / 9.4617e-14 | over budget |
| 2.20 | 3.5910e-5 / 3.5909e-5 | 1.0083e-8 / 1.0081e-8 | 4.8602e-14 / 4.4698e-14 | higher score |
| 2.25 | 2.5878e-5 / 2.5886e-5 | 5.1287e-9 / 5.1286e-9 | 3.3336e-14 / 3.5229e-14 | higher score |
| 2.30 | 3.1080e-5 / 3.1093e-5 | 7.2897e-9 / 7.2884e-9 | 3.0199e-14 / 2.8128e-14 | selected |
| 2.35 | 9.4727e-5 / 9.4719e-5 | 2.1859e-8 / 2.1859e-8 | 4.7525e-14 / 4.4821e-14 | higher score |
| 2.40 | 1.8374e-4 / 1.8375e-4 | 1.3954e-7 / 1.3954e-7 | 2.7537e-12 / 2.7517e-12 | over budget |
| 2.45 | 3.0028e-4 / 3.0028e-4 | 4.2292e-7 / 4.2292e-7 | 2.1703e-11 / 2.1700e-11 | over budget |
| 2.50 | 4.4618e-4 / 4.4618e-4 | 9.7247e-7 / 9.7247e-7 | 9.6903e-11 / 9.6901e-11 | over budget |
| 2.55 | 6.2310e-4 / 6.2310e-4 | 1.9130e-6 / 1.9130e-6 | 3.2004e-10 / 3.2003e-10 | over budget |
| 2.60 | 8.3245e-4 / 8.3245e-4 | 3.3934e-6 / 3.3934e-6 | 8.7095e-10 / 8.7095e-10 | over budget |

## Validation on whole fields

For each shape take every pixel and all four corners. Cell sizes are
0.008 and 0.005 rad. Form X and Y using the requested padding σ rounded
up to even grid lengths. For a curved field set q = −r²/(1 + sqrt(1−r²)),
Z = dw (q − q0), dw = 0.2 / max |q − q0|. The default padding 2.5 gives
the same maximum coordinate 0.2 on the image axes before even rounding.
The floor 2 and wider 3.5 test both sides. These are coverage checks,
with no timing or planner choice.

| Shape | Centre in radians | Signs u,v,w | q0 |
|---|---|---|---|
| 24×24 | (0, 0) | + + + | 0 |
| 18×32 | (0.026, −0.011) | − + − | midpoint of q extrema |
| 34×14 | (−0.017, 0.039) | + − + | 0 |
| 26×22 | (0.013, 0.021) | − − − | midpoint of q extrema |

For sample j = 0…63, the three signed offsets have magnitudes
`(4 ((a j + a) mod 64) + 1) / 256`, with a = 1, 7, 19 respectively.
They are disjoint modulo one from both scan sets. Take the maximum
modulus of the product of the three F values minus one. Require less
than three times the single-axis budget. Check the minimum absolute
product of the three responses (≥ 1e−10) separately. The last three
columns use the order comparison above on this product. All 24 settings
pass the residual, magnitude and final convergence checks.

| W | σ | Shape | dw | Field | Corners | Min product | 48→64 | 64→96 | 96→192 |
|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 10 | 2 | 24×24 | 31.11066 | 1.4783e-8 | 1.4783e-8 | 5.6735e-1 | 1.8763e-14 | 4.3299e-15 | 4.4853e-14 |
| 10 | 2 | 18×32 | 44.54171 | 1.4772e-8 | 1.4772e-8 | 5.6735e-1 | 1.8874e-14 | 4.3299e-15 | 4.4631e-14 |
| 10 | 2 | 34×14 | 13.74729 | 1.4772e-8 | 1.4772e-8 | 5.6735e-1 | 1.9096e-14 | 4.2188e-15 | 4.4409e-14 |
| 10 | 2 | 26×22 | 40.91935 | 1.4783e-8 | 1.4783e-8 | 5.6735e-1 | 1.8763e-14 | 4.3299e-15 | 4.4409e-14 |
| 10 | 2.5 | 24×24 | 31.11066 | 3.3139e-9 | 3.3130e-9 | 1.4619e+0 | 1.8874e-14 | 4.5519e-15 | 4.5075e-14 |
| 10 | 2.5 | 18×32 | 44.54171 | 3.2371e-9 | 2.7298e-9 | 1.5152e+0 | 1.8763e-14 | 4.1078e-15 | 4.4409e-14 |
| 10 | 2.5 | 34×14 | 13.74729 | 3.4061e-9 | 2.2783e-9 | 1.5598e+0 | 1.8763e-14 | 4.5519e-15 | 4.5075e-14 |
| 10 | 2.5 | 26×22 | 40.91935 | 3.1293e-9 | 2.6782e-9 | 1.5438e+0 | 1.8985e-14 | 4.4409e-15 | 4.4631e-14 |
| 10 | 3.5 | 24×24 | 31.11066 | 2.2584e-9 | 2.2584e-9 | 3.2799e+0 | 1.8763e-14 | 4.4409e-15 | 4.4853e-14 |
| 10 | 3.5 | 18×32 | 44.54171 | 2.2888e-9 | 1.7828e-9 | 3.3226e+0 | 1.8763e-14 | 4.4409e-15 | 4.4853e-14 |
| 10 | 3.5 | 34×14 | 13.74729 | 2.3196e-9 | 2.3012e-9 | 3.3577e+0 | 1.8763e-14 | 4.6629e-15 | 4.5075e-14 |
| 10 | 3.5 | 26×22 | 40.91935 | 2.1816e-9 | 1.5176e-9 | 3.3450e+0 | 1.8763e-14 | 4.3299e-15 | 4.4631e-14 |
| 16 | 2 | 24×24 | 31.11066 | 4.3657e-14 | 4.3657e-14 | 1.3192e-1 | 5.5538e-10 | 1.4322e-14 | 4.9516e-14 |
| 16 | 2 | 18×32 | 44.54171 | 5.0131e-14 | 5.0131e-14 | 1.3192e-1 | 5.5538e-10 | 1.4322e-14 | 4.9516e-14 |
| 16 | 2 | 34×14 | 13.74729 | 4.9729e-14 | 4.9729e-14 | 1.3192e-1 | 5.5538e-10 | 1.4322e-14 | 4.9516e-14 |
| 16 | 2 | 26×22 | 40.91935 | 4.4632e-14 | 4.4632e-14 | 1.3192e-1 | 5.5538e-10 | 1.4322e-14 | 4.9738e-14 |
| 16 | 2.5 | 24×24 | 31.11066 | 1.7590e-14 | 1.7410e-14 | 6.2488e-1 | 2.9959e-11 | 5.5511e-15 | 4.5075e-14 |
| 16 | 2.5 | 18×32 | 44.54171 | 1.6795e-14 | 1.5592e-14 | 6.6270e-1 | 2.7474e-11 | 5.5511e-15 | 4.4853e-14 |
| 16 | 2.5 | 34×14 | 13.74729 | 1.5834e-14 | 1.5222e-14 | 6.9506e-1 | 2.5483e-11 | 6.2172e-15 | 4.4853e-14 |
| 16 | 2.5 | 26×22 | 40.91935 | 1.7888e-14 | 1.6179e-14 | 6.8337e-1 | 2.6060e-11 | 5.6621e-15 | 4.4631e-14 |
| 16 | 3.5 | 24×24 | 31.11066 | 1.4610e-14 | 1.4113e-14 | 2.3559e+0 | 1.0463e-11 | 3.8858e-15 | 4.4187e-14 |
| 16 | 3.5 | 18×32 | 44.54171 | 1.4994e-14 | 1.3582e-14 | 2.4064e+0 | 1.0431e-11 | 4.5519e-15 | 4.4409e-14 |
| 16 | 3.5 | 34×14 | 13.74729 | 1.4988e-14 | 1.3556e-14 | 2.4483e+0 | 1.0406e-11 | 4.4409e-15 | 4.4409e-14 |
| 16 | 3.5 | 26×22 | 40.91935 | 1.5453e-14 | 1.3948e-14 | 2.4331e+0 | 1.0414e-11 | 4.4409e-15 | 4.4409e-14 |

## Forced edge and quadrature

At β/W = 2.30 the first Rust boundary test rejected the forced 32×24
unpadded grid. At its corner the response product is just 5.65e−8.
The oscillatory sum amplifies errors in the quadrature weights, including
subtraction of nearly equal numbers in cos(θ) − 1 near θ = 0. Repeating the
Rust response calculation for R(0.5)² R(0.2) with only the exponent changed
gave the following results.

| Exponent | Order 96 | Order 192 | Relative change to 96 |
|---|---:|---:|---:|
| β (cos θ − 1) | 5.6457887116923e−8 | 5.6457887116264e−8 | 1.16594e−11 |
| −2 β sin²(θ/2) | 5.6457887116834e−8 | 5.6457887116558e−8 | 4.89154e−12 |

The control now uses the half-angle identity. The independent scan uses the
literal cosine form on the automatic domain. The stability gates stay at
1e−10 for magnitude and 1e−11 for relative disagreement. The forced-grid
check covers acceptance only. Its large reciprocal and aliases preclude
using it to infer accuracy. Run `cargo test --offline --lib boundary_diagnostic
-- --nocapture` to see the order sweep in the control.
