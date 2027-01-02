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

## Round 3, O12–16, 2027-01-02

The previous common beta experiment did not measure a width and padding
tradeoff. This separate experiment used only P06–07, O06–12 and the
round 2 quadrature and fractional-offset probe. It uses no binary plan
observations. From mit/m4 run the isolated Python with
`-I -B -W ignore safe.py search/planner.py` and one BLAS thread.
[Complete search](search/round3.txt) records 408 trials and 96 field
checks. The earlier raw readings still describe the default scalar.

* Cross W in 6, 8, 10, 12, 14, 16 with padding s in 1.5, 1.75, 2, 2.5.
  For each pair test beta/W from 1.80 through 2.60 in 0.05 steps.
  Use W taps on the half-open interval of the control. Divide the
  discrete Fourier response by the order-96 integral and the exact
  fractional phasor. Measure maximum distance to complex unity at
  i/(512 s), i = −256 through 256 inclusive, across 64 training offsets
  j/64. Select minimum training maximum, smaller beta on ties. Record
  the disjoint (2j+1)/128 holdout without using it to choose beta.
* Validate each winner with all retained pixels, including every
  corner, on 24×24, 18×32, 34×14 and 26×22. Pixel sizes are 0.008 and
  0.005 radians. Each field row gives W, s, beta/W, shape, centre,
  three signs, shift flag, dw, maximum product residual, corner maximum,
  minimum absolute response product and three quadrature changes.
  The 64 validation triples have fractions (4 ((a j+a) mod 64)+1)/256
  for a = 1, 7, 19, multiplied by the corresponding axis signs. Neither
  sign overlaps the training or holdout offsets. Both permitted and
  forbidden shifts occur. The field residual uses the product of the
  three complex responses before taking its absolute error.
* For curved gridding set q0 to the midpoint of actual extrema when
  permitted, zero otherwise. With r = max |q−q0| choose dw = 1/(2 s r),
  or 1 at r = 0. This puts the w response in the same measured interval
  as u and v. Flat calls omit w entirely. Tested quadrature orders are
  48, 64, 96, 192. Changes are maximum absolute relative differences
  between successive estimates using the higher order as denominator.
  All 96 field checks converge at 96→192 within 1.91e−13.
* For automatic use require minimum measured product at least 0.01
  (reciprocal at most 100), worst measured residual at most one quarter
  of the design request and 96→192 change below 1e−11. Round request
  floors up conservatively as listed below. Reject W6 at s = 1.5, 1.75
  and 2 for insufficient accuracy at 1e−4. Reject W10 through W16 at
  1.5 and W16 at 1.75 for inadequate response. All failed settings are
  retained. O13 still tests each actual field at 96 and 192 nodes,
  including overrides, with its existing independent resolution checks.
  This empirical screen on finite offsets is not a guarantee for arbitrary
  phase magnitudes or cancellation.

| Row | W | s | beta/W | Maximum field error | Request floor |
|---:|---:|---:|---:|---:|---:|
|2|6|2.5|2.45|1.829e-5|8e-5|
|3|8|1.5|2.05|1.577e-5|7e-5|
|4|8|1.75|2.20|2.587e-6|2e-5|
|5|8|2|2.20|1.003e-6|5e-6|
|6|8|2.5|2.45|2.317e-7|1e-6|
|7|10|1.75|2.15|6.483e-8|3e-7|
|8|10|2|2.25|9.708e-9|5e-8|
|9|10|2.5|2.40|2.080e-9|1e-8|
|10|12|1.75|2.15|1.667e-9|7e-9|
|11|12|2|2.30|2.309e-10|1e-9|
|12|12|2.5|2.45|1.430e-11|6e-11|
|13|14|1.75|2.20|2.701e-11|2e-10|
|14|14|2|2.30|1.283e-12|6e-12|
|15|14|2.5|2.45|1.890e-13|1e-12|
|16|16|2|2.30|5.849e-14|3e-13|
|17|16|2.5|2.50|1.696e-14|7e-14|

### Frozen analytic cost model

Round each padded length up to even. Require nominal and realised
oversampling within caller bounds. Screen epsilon by the row above,
and apply the f32 boundary separately. For live automatic requests
outside this finite design set, fail explicitly. Overrides choose the
named row and even lengths, without an accuracy guarantee. Indices 0
and 1 retain the original scalar settings and dw rule.

Let N count selected samples after input conversion and the standalone
zero-data test, J count image pixels and G = nu nv. Set L = W for curved
requests and 1 for flat. Let U = N L W². Sort signed integer start layers
and count the union of the N intervals of length L to obtain M occupied
transforms. The info buffer retains the inclusive span, gaps included.
With Gt = 1024 ceil(nu/32) ceil(nv/32) the pass estimate in bytes is

    B = 64 G + 17 Gt + 128 J + 2048 N + 32 N L + 1024 (nu + nv)

The terms cover dense plane storage and scratch, tile cells and bin
headers, field and accumulators, samples with windows and split records,
plane memberships, then axis workspace. One plane is resident regardless
of held count. This is a planning estimate for working arrays, excluding
caller data, thread stacks, allocator overhead and code. The ordinary
budget is 8 GiB, limited to addressable size. Reject over-budget rows.
Use the fixed score

    8 U + M [G (ceil(log2 nu) + ceil(log2 nv)) + 4 J] + ceil(B / 64)

One tap update is charged eight units for arithmetic and memory traffic,
a transform one per padded cell per binary stage, a screen four per
retained pixel and a pass one per 64 bytes. These are engineering weights
fixed before the benchmark, without fitting times. Lowest score wins,
then smallest row index. Worker count and wall time never enter. The
separate experiment diagnostics return M, U, B, cost, O13 values and
AVX2 dispatch. The Rust tests isolate all rows, sparse gaps, dense versus
sparse selection, a constrained alternative and budget refusal.

### Post-hoc phase amendment, 2027-01-02

[Initial H readings](receipts/first-H.txt) retain the order measurement
and the failed fast trial. Even before changing addition order the H
dirty peak differed from the original scalar by 1.73444e−12 of peak,
and the visibility peak by 1.13631e−12. After changing order the
differences were 2.15405e−12 and 1.42026e−12, with V RMS 1.04462e−12.
The serial plane-order result and SIMD result matched byte for byte.
The strict scalar-comparison gate therefore failed on D, paired D and V.

The cause is rounding at two points in the w phase. Re-expressing the
same w and q offset in units of a different dw rounds both coordinates
again. Then rounding the product of a large layer number and Z before
subtracting its integral part discards fractional turns. At thousands of
turns those errors are comparable to the requested epsilon. The existing
high-turn direct limit O70 still applies.

For each candidate compute T = max |w| max |q−q0| in turns. When
2π 2⁻⁵³ T ≥ epsilon, one binary64 product's angular rounding budget
already reaches epsilon. Keep the control coordinate system for w in
that regime. Use edge 0.2 for every candidate, i.e. dw = 0.2/r,
recount occupied planes, and keep the same cost weights. UV padding
and beta still follow the search. For plane phases reduce using
`t.mul_add(Z, -round(t*Z))`, retaining the low product bits through
subtraction. Conjugate the same result for prediction. This does not
recover bits lost when forming coordinates. The dyadic unit test
isolates a known lost bit for each sign. No scalar arithmetic or gate
changed.

At fixed W=16, beta/W=2.30 and 512×512 padded lengths on H, changing
dw alone from 20.939741766115453 to 16.751793412892365 wavelengths
in the planned scalar reduced the dirty and prediction peak differences
against the original control to 2.48815e−13 and 1.91128e−13. The
[extra 96 field checks](search/guard.txt) use the same experiment
with `--guard`. This w interval is a subset of every measured interval.
No extra tuning to wheel outputs was performed.

The Rust caller may scope a pass with `with_budget`. When either grid
length is shorter than W, repeated wraps may produce up to nine runs
per axis. The estimate then charges 12288 bytes per active sample in
place of 2048 to accommodate those split records.

## Round 5, O12–16, 2027-01-02

The [odd search](search/odd5.txt) and [sensitive phase check](search/guard5.txt)
repeat the round 3 O12 procedure with `search/planner.py --odd` and
`--odd --guard`. All 204 candidate fits, the separate half-offset readings
and 48 complete validation fields per spacing rule are retained. Inputs are
unchanged apart from support. The left endpoint is ceil(c − W/2). For odd W,
subtract one from ceil(c) when ceil(c) − c is at least 1/2, then subtract
floor(W/2). This avoids loss of the half cell for large c. The fractional
argument for tap j is the distance from the left endpoint of the continuous
window to the first grid cell. With argument f the tap distance is
j − W/2 + f. Odd half-integer ties and even integer ties both include the
left endpoint.

The smallest measured response product across the normal validation fields
is 0.01407948 and all 96→192 changes are below 4.6e−14. Floors use the
round 3 fourfold margin and include the alternate w interval. In particular
W5 is rejected at 1e−4 even with padding 2.5, and W7 is rejected at 1e−4
with padding 1.75. All nonwinning beta values stay in the search file.

| Row | W | Padding | Beta/W | Worst field error | Request floor |
|---:|---:|---:|---:|---:|---:|
|18|5|1.5|1.95|2.991e−3|1.3e−2|
|19|5|1.75|2.10|1.123e−3|5e−3|
|20|5|2|2.25|4.218e−4|2e−3|
|21|5|2.5|2.40|1.869e−4|8e−4|
|22|7|1.5|2.00|1.131e−4|5e−4|
|23|7|1.75|2.15|2.664e−5|1.2e−4|
|24|7|2|2.30|6.254e−6|3e−5|
|25|7|2.5|2.45|1.885e−6|8e−6|
|26|9|1.5|2.05|2.554e−6|1.2e−5|
|27|9|1.75|2.20|3.798e−7|2e−6|
|28|9|2|2.25|1.169e−7|5e−7|
|29|9|2.5|2.40|1.682e−8|8e−8|

Parameter selection still evaluates the mathematical kernel. In the trial
operator, approximate each tap separately at the roots of the Chebyshev
polynomial of order degree+1. Convert the interpolant to powers of 2f−1,
round coefficients to working precision, then use fused Horner evaluation.
The degree is W+3 in f32 and W+6 in f64. The independent factored control
continues to evaluate the exponential. The direct tests and replay judge the
combined arithmetic, including the polynomial, gridding and FFT roundoff.
The order of plan selection is single pass first, then the round 3 work score
with the new byte estimate, then table order. The count of occupied planes
includes both wings. Narrow spans reuse two bitsets per spacing, one for
each parity. Wide spans use ordered distinct starts, with another scan if
the bounded set fills. No span-sized allocation is made.

## Round 7 · working precision at 1.5 padding · 2 January 2027

The earlier row targets came from the mathematical window. They omit
the rounding introduced by f32 taps, gridding and transforms. The automatic
trial planner now requires **7e−5 for f32 width 9 at 1.5**. It retains
1.2e−5 for f64, the public row's nominal target and the explicit override
semantics. At 7e−5 the width-8 row also qualifies and usually costs less.
A caller constrained to exactly 1.5 can now get an infeasible result
between the two floors. No scalar or precision switch was added.

[Search](search/floor7.py), [raw results](receipts/floor7.txt).
For each seed, reuse 1,024 independent draws across the four rows.
Even rectangular sides 20–100, padding rounded up to even, one, four,
one or two samples cyclically, independent field widths 0.01–0.2 rad,
u and v up to 0.45 cycles per cell, signed w up to 700 wavelengths.
Use the actual complex64 inputs. Compare every dirty pixel to the
binary64 direct sum, reporting max absolute error divided by the sum
of visibility magnitudes. This is a targeted single-pixel stress test
in addition to O63–65. Both sets were read before choosing the floor.

| Width | Nominal | Seed 259 maximum | Seed 7259 maximum | Above nominal / 2048 |
|---:|---:|---:|---:|---:|
| 5 | 1.3e−2 | 2.702e−3 | 2.475e−3 | 0 |
| 7 | 5e−4 | 1.265e−4 | 1.177e−4 | 0 |
| 8 | 7e−5 | 2.393e−5 | 1.965e−5 | 0 |
| 9 | 1.2e−5 | 5.527e−5 | 4.045e−5 | 280 |

Width 9 failed most severely at (0,0) in draws 259/278 and 7259/928.
Widening the rounded data and changing only the working precision on
the same forced row and grid reduced the maxima to 1.377e−6 and
1.898e−6. The field inverse reached 67.31 and 63.99. This isolates the
excess to working precision. The individual contributions of the taps,
grid and FFT and the role of the corner correction are unknown.
The new floor uses the existing width-8 threshold, about 27% above
the observed maximum. It is an empirical guard. The regression uses
automatic selection at 1.3e−5 and checks both peak error and retention
of the f64 plan. The final build reproduced all eight search summaries.

Round 7 collects all four spacings during the same activity scan. Encode
each signed centre as twice its ceiling minus the half-cell tie bit.
Rounding this integer up or down after division by two recovers the two
parities. A fixed mask holds codes −512 to 511. Ordered sparse sets
store the tails. If the budget cannot retain the distinct tail codes,
the previous bounded streaming union remains available for that spacing.
The score coefficients and tie ordering stay frozen.
