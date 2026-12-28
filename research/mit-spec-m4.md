# M4 · The w-stacking gridder and its adjoint (#259)

**Frozen specification, 28 December 2026 · main export · spec writer only.**
The replacement is for the exact `wgrid` operator. The separate `wstack`
driver remains outside M4. The reason for replacement is the licence of
the existing implementation. A second approximation can meet the requested
accuracy and still disagree with the first by their combined errors.
That is why the primary numerical reference is the direct sum.

**Hold before implementation.** The rules are fixed. The per-image
measurements, baseline spread, compatibility decisions and owner release
choice are still open (§8). There is no candidate, default change, speed
claim or release clearance here. The supplied #259 brief and surviving
callers establish the need in this export. There is no live issue or Git
history in the evidence.

**143 rules** · 7 public, 18 probe, 110 own, 8 pending.

Only numbered rows are rules. P cites a public statement paraphrased with
its equation or section. B cites a black-box observation, with script and
output keyed in §6. O is our requirement, including the supplied decisions
and the interfaces in our own callers. Q records a pending decision or
measurement. Tables of readings and schemas are evidence. The list of
sources and abbreviations is in §9. Later revisions carry a date and the
reason for changing the frozen protocol.

## 1. Mathematical contract

Indices start at zero. A sample `k=(r,c)` is one baseline row at one
channel, a pixel `p=(i,j)` is one element of a real array. D denotes the
raw dirty image, P the raw point spread function and V prediction. In
equations, `z` denotes measured complex visibilities and `I` a real sky.
The upper-case W in a kernel width is unrelated to a baseline's w.

| ID | Requirement | Basis |
| --- | --- | --- |
| P01 | Use the direction cosine `n=sqrt(1−l²−m²)` and convert baselines in metres to wavelengths at each channel. | Public A, eq. 1 and following sentence define the three direction cosines, baseline units and wavelength. |
| O01 | Take `(u,v,w)=uvw[r,:] × freq[c]/299792458` with frequency in Hz. Use f64 geometry for both precisions. | own · API, G |
| B01 | With `s_a=−1` for a flipped axis and +1 otherwise, set `l=center_x+s_u(i−nx/2)pixsize_x` and `m=center_y+s_v(j−ny/2)pixsize_y` in radians. The centre stays fixed. | I geometry, including wrong-centre control |
| O02 | For a curved field use `r²=l²+m²<1` and `q=n−1=−r²/(1+n)`. Use the rationalised form throughout, including the reference. | own · D §3, R1 M4-8 |
| B02 | Use `φ=2π(ul+vm+s_w wq)`. With `do_wgridding=False` omit the w term entirely. | I geometry, L, T |
| B03 | Set `b_p=1/n` only with w gridding **and** `divide_by_n`, otherwise 1. A flat call ignores division. | I geometry, L divn |
| B04 | A zero mask byte excludes the sample. Every other byte includes it once. A missing mask includes all. | I selection and geometry, T |
| B05 | `a_k` is zero on excluded cells, otherwise the real weight, default 1. Include signed weights. Apply a once in each direction. | I geometry and cancellation, L |
| O03 | Return `D_p=b_p Re Σ_k a_k z_k exp(+iφ_kp)` with no pixel area, FFT scale, sum-of-weights division or extra conjugate copy. | own · API convention, I geometry |
| O04 | Return `V_k=a_k Σ_p b_p I_p exp(−iφ_kp)` in original row and channel order, including complex zeros for unselected cells. | own · API, I geometry |
| O05 | P is D with every included visibility equal to `1+0i`. Keep the requested extent including a full `2N × 2N` PSF for an N-square CLEAN image. | own · C, M, D §2 |
| P02 | Test adjointness on real images by equating `Σ I_p D_p` and `Re Σ conj(V_k) z_k`. | Public A §5.1 eq. 36 takes the real part of the complex dot product for a real input space. |
| B06 | To align ducc0 0.42.0 pass the same geometry, precision, mask, weights, u/v flips and explicit w and division switches, with `flip_w` inverted. | I geometry, T unaligned control |
| B07 | `allow_nshift` permits a computational phase offset. Neither setting changes the requested sky coordinates or phase. | I geometry, V with shift permission on and off |
| B08 | Do not assume point symmetry of the finished PSF at nonzero w. | T reversal |

## 2. Independent numerical method

K is the scalar control in the reviewed design. The following specifies the
transform including phase origins so that a fresh implementation can be
checked without any old plan values. A uses the opposite w convention in
eq. 1. The signs in §1 settle the convention here.

| ID | Requirement | Basis |
| --- | --- | --- |
| P03 | Interpolate in all three Fourier coordinates, distributing a sample across the w layers covered by its window. | Public Y §5, algorithm 5 step 2 describes assigning weighted copies to neighbouring layers. |
| P04 | Form each dirty plane by a 2-D transform of gridded samples, apply its w phase, accumulate, then correct the image. | Public A §3.1 eqs. 26–27 and following paragraph describe this order. |
| P05 | For prediction correct the image, apply the conjugate screen, zero-pad, transform, correlate with the windows and undo the phase origin. | Public Y §5 algorithm 6 steps 2–5 describe the reverse map. |
| P06 | Use the compact exponential of a semicircle candidate `K(t)=exp(β(sqrt(1−t²)−1))` for `abs(t)≤1` and zero elsewhere, with `t=2s/W` for distance s in grid cells. | Public B eqs. 1.8, 3.3–3.4 define the normalised profile and rescaling by half the support. |
| P07 | Evaluate the window transform by Gauss–Legendre quadrature of its Fourier integral. | Public B §3.1.1 after the deconvolution step describes quadrature for real even kernels. |
| O06 | For padded even lengths `nu,nv` use centred indices `h=i−nx/2, j′=j−ny/2` and `X=h/nu, Y=j′/nv`. The u,v sample coordinates in cells are `U=s_u u dx nu, F=s_v v dy nv` with `dx,dy=pixsize_x,y`. Wrap grid addresses periodically. | own · expansion of B01–B02 |
| O07 | For w spacing `dw>0` in wavelengths choose a reference `q0` (zero if shifting forbidden). Use `Z=dw(q−q0)` and `H=s_w w/dw`. The input phase in turns is `A=u center_x+v center_y+s_w w q0`. Thus `A+UX+FY+HZ=φ/(2π)`. | own · B02, Y §5 |
| O08 | For inversion spread `a z exp(+2πi A)` onto integer triples `(a′,b′,t)` using the product of real axis windows at distances `a′−U,b′−F,t−H`. Include the full support past both ends of the w range. Use one deterministic tie convention at the support endpoints in both directions. | own · P03, P06 |
| O09 | Use the unnormalised positive-exponent transform at `(X,Y)` and screen `exp(+2πi tZ)`. Sum the real contributions. For flat calls use one plane, `A=u center_x+v center_y` and no w window, phase or correction. | own · O03, O07 |
| O10 | For each axis define `R(x)=∫ K(2s/W) cos(2πsx) ds` on `[−W/2,W/2]` in cell units. Multiply the accumulated image by `b_p/(R_u(X)R_v(Y)R_w(Z))`, omitting the last factor for flat calls. | own · P04, P07 |
| O11 | Apply exactly the transposed real-linear operations for V, including the same correction, crop/pad pair, conjugated phases, unnormalised negative-exponent transform, matching footprint and final weight. Restore signed w and original row order if any symmetry was exploited. | own · O04, P02, P05 |
| O12 | Generate and document independent widths, β, padding and w spacings. Measure residuals on fractional cell offsets across the whole field including corners, verify response convergence by increasing quadrature order and validate on disjoint offsets, signs, shifts and aspect ratios. Retain search ranges, rejected settings and errors. | own · D §2 K |
| O13 | Exclude unstable plans with zero, near-zero or unresolved correction denominators. Report the minimum absolute response product, maximum absolute reciprocal on the perimeter including corners, its pixel, and the maximum on the retained field. Report any extra `1/n` factor separately. | own · R2 M4-R2, D §2 |
| O14 | Choose a feasible plan reproducibly at fixed precision, geometry, selection, ε, allowed oversampling `[sigma_min,sigma_max]` and memory. Freeze the cost calibration and tie order. Account for active footprints and occupied padded transforms, including scratch, with no timing or thread count in runtime selection. | own · D §2 K |
| O15 | Stream occupied planes within the memory budget. Do not drop small nonzero terms. Fail explicitly if no plan can meet the constraints. | own · D §2 |
| O16 | Keep independent parameter generation records. No copied coefficients, table reconstruction, tuning to match a binary's plan choices or legacy calls inside the candidate. | own · brief, D §§2–3 |

## 3. Caller contract

### 3.1 Arrays, options and results

Here `T` is the chosen working real type, `Z<T>` is
`rustfft::num_complex::Complex<T>`, `N=nrow × nchan` and `J=nx × ny`.
In the compact signatures below input arrays are borrowed slices, outputs
are exclusive mutable slices, `?` denotes Option and `Result<X>` means
`Result<X,String>`. The common prefix `g` expands to
`&Options, uvw:&[f64], freq:&[f64]`. Field order below is binding at the
FFI and extension boundaries.

| ID | Requirement | Basis |
| --- | --- | --- |
| O17 | Use row-major contiguous storage. UVW is `(nrow,3)`, frequency `(nchan,)`, visibilities, weights and mask `(nrow,nchan)`, images `(nx,ny)` with l first. One complex element is real then imaginary. | own · API, F, E |
| O18 | Supply copyable, comparable, defaultable `Options`. Use `nx,ny:usize`, `pixsize_x,pixsize_y,epsilon,center_x,center_y,sigma_min,sigma_max:f64`, `do_wgridding,divide_by_n,flip_u,flip_v,flip_w,allow_nshift:bool` and `kernel:Option<KernelChoice>`, whose `index,nu,nv` are usize. | own · F, M |
| O19 | Default the centres to 0, sigma bounds to 1.1 and 2.6, w gridding and n-shift permission on, division and flips off, kernel automatic. The operator takes explicit dimensions, cell sizes and ε. | own · API, C, M |
| O20 | `WgridderOptions` is repr(C) in O18 order with six i32 switches (nonzero true) and `kernel_index:i64,nu:usize,nv:usize` in place of kernel. A negative index means automatic. The extension takes exactly 18 f64 values in this order, default last three `−1,0,0`. | own · F, E 1118–1144 |
| O21 | `N_INFO=14`. Return `Plan.to_array()` as f64 in order `kernel_index, supp, nu, nv, nplanes, nvis, wmin_d, wmax_d, nm1min, nm1max, nshift, dw, wmin, ofactor`. Python converts the first six to integers. Keep these plan fields readable. | own · F, E, API, G |
| O22 | Report the actual plan identifier, support, padded sizes, plane count, active cell count, active absolute w extrema in wavelengths, q extrema, applied shift, plane spacing, first plane coordinate and oversampling. Document origin and sign in the new report. Use a separate diagnostic for O13 without extending the caller's 14-double buffer. | own · O21, I w bounds |
| O23 | Provide `Real` for f32 and f64 sufficient for FFT numeric operations, thread sharing, `scratch::Plain`, conversion `T::of(f64)`, `.to() -> f64`, `.to_f64()`, `T::weights(&[T])` and `T::vis_data(&[Z<T>])`. Export `C_LIGHT=299792458.0` as f64. | own · M, G, F |
| O24 | Borrow `VisData::{Unit,C64,C128}` and `Weights::{None,F32,F64,F32Product}`. The non-unit variants hold N-element slices of the named type, product has two f32 slices. Convert samples and weights to T as by explicit casts. | own · F, API |
| B09 | Form a two-f32 weight product with one f32 multiplication before conversion, including on the double path. | I mixed |
| O25 | Use `Options.check_grid() -> Result<()>` before early exits in callers that rely on it. Reject an undersized explicit grid on either axis, including when weights or rows are empty and when the PSF doubles the extent. | own · C 146–155, G 857–869, M 465. The wheel's empty override exception is recorded in I. |

### 3.2 Rust entry points and resident state

| ID | Requirement | Basis |
| --- | --- | --- |
| O26 | `vis2dirty<T>(g, z:[Z<T>], w:?[T], mask:?[u8], out:[T]) -> Result<Plan>` computes D. | own · F, C |
| O27 | `dirty2vis<T>(g, I:[T], w:?[T], mask:?[u8], out:[Z<T>]) -> Result<Plan>` computes V. | own · F, C |
| O28 | `vis2dirty_multi<T>(g, z:VisData, w:Weights, mask:?[u8], dirty:?[T], psf:?[T]) -> Result<Plan>` fills either or both images with one shared plan. At least one output is required. | own · F, G, C |
| O29 | `vis2dirty_multi_held<T>` adds a final `held:usize` budget to O28, including PSF-only calls with Unit and no dirty buffer. Varying the number of simultaneous grids must preserve bits. | own · M 582–606 |
| O30 | `dirty2vis_multi<T>(g, I:[T], w:Weights, mask:?[u8], out:[Z<T>]) -> Result<Plan>` accepts borrowed weights separately from working precision. | own · F |
| O31 | `plan<T>(g, z:?[Z<T>], w:?[T], mask:?[u8]) -> Result<Plan>` plans without a transform. None for z requests weight-only activity. | own · G benchmark 185–209, F. The benchmark passes None. |
| O32 | `gridding_footprint<T>(g, weights:[f64], held:usize)` returns a fallible pair with a pass byte estimate as second member. The caller ignores the first member. Its type is unconstrained by this call. | own · M 126–136 only consumes the second member |
| O33 | `Prepared<T>::new(g, w:Weights) -> Result<Self>` owns reusable geometry and activity independently of input lifetimes. `.holding(usize) -> Self` limits retained grids. The caller can share via Arc, drop UVW and request two grids for majors. | own · M 79, 213–219, 281–320, 396, S |
| O34 | `&self.vis2dirty(VisData,Weights,out:[T])` and `&self.dirty2vis(I:[T],Weights,out:[Z<T>])` are fallible. Use prepared selection, apply requested weights once, and allow unweighted prediction on that selection. | own · M 612–640, S 481–534 |
| O35 | `sorted(&[X]) -> Result<Vec<X>>` for native weights and `Complex<f32>` data selects active cells in one deterministic common permutation. Validate lengths and preserve the original indices needed for reductions. | own · M 233–290, 316 |
| O36 | `residual(VisData, w:[T], model:?[T], out:[T]) -> Result<f64>` forms `e=z−V_unweighted(model)` in T, fills D(e) with w and returns `Σ w (Re(e)²+Im(e)²)` accumulated in f64 in original sample order. None for model means zero prediction. The caller halves this result. | own · M 732–799 |
| O37 | `residual_sorted` has O36's signature on compacted data and weights. Require the same image and scalar bits as dense residuals, including after sharing, parking or restoring. | own · M 1008–1035, 1141–1214 |
| O38 | Support fallible shared `park(&Arc<TempFile>)` and `restore()`. Keep scratch ownership valid across readers, release resident storage on park and reuse a saved copy on later cycles. Propagate I/O errors. | own · M 377–409, 666–674, 1160–1211, scratch API |
| O39 | `release_grids()` frees reusable grids without losing geometry. `pass_bytes() -> usize` and `memory()` entries `(&'static str,usize)` must account for actual storage, including resident labels starting `gridder: sorted` and `gridder: baselines` and separate parked bytes. | own · M 126–136, 499–540, 654–662, 1174–1204 |
| O40 | Only reuse a plan for equal complete options, UVW, frequency, active selection, precision and compatible weights. Recompute data-dependent values. Test cold, reused, released and streamed results. | own · M 233–320, 1230–1285, D §2 R |
| O41 | Keep `simd_level_name()`, `PLANE_GROUP` and `set_default_plane_group` callable. Preserve the existing SIMD caps `baseline` and `avx2`, plane grouping and opt-in stderr timings. Dispatch reporting must identify the path used. | own · E 3063, core.py 234–247 and 280–285, gemclean_sim example |
| O42 | Maintain `kernel_count()` and `kernel_row(usize)` returning an optional row with fields `w:usize, ofactor,epsilon,beta,e0:f64, ndim:integer, singleprec:bool` for callers. Table identity is retired. No old numeric ID may silently name a new kernel. See Q01. | own · F, API, G benchmark 374–390, D §4 |

### 3.3 C, extension and Python

C names use prefix `snelkat_core_wgridder_` and suffix `_f32` or
`_f64` for operators. `c` below expands to `opts*,nrow,nchan,uvw*,freq*`
with usize counts. `info` is the final writable O21 buffer.

| ID | Requirement | Basis |
| --- | --- | --- |
| O43 | Preserve C `vis2dirty(c,vis,wgt,mask,dirty,info)` and `dirty2vis(c,dirty,wgt,mask,vis,info)` with native T for data components and weights. Use 2N interleaved components for visibilities, J reals for the image. | own · F |
| O44 | Preserve C `vis2dirty_ex(c,vis,vis_kind,wgt,wgt_kind,mask,dirty,psf,info)`. `_ex2` inserts wgt2 immediately after wgt. C `dirty2vis_ex(c,dirty,wgt,wgt_kind,mask,vis,info)` has native output. | own · F |
| O45 | Interpret i32 visibility kinds 0/1/2 as Unit/C64/C128 and weight kinds 0/1/2/3 as None/F32/F64/F32Product. Kind 3 requires both pointers and ex2. Allow null mask, absent weights and omitted images as specified in O28. Reject unknown kinds or missing required pointers. | own · F |
| O46 | Require live aligned contiguous arrays for the duration of a call, disjoint writable outputs and checked lengths and size products. Overwrite all successful outputs, including empty-selection zeros. | own · F, E |
| O47 | Return status 0 on success, 1 for invalid arguments and 2 for caught panics. Preserve per-thread `last_error(buf,len)` returning the full byte count, copying at most len bytes without a terminator, null buffer for a size query. | own · F |
| O48 | C `kernel_row(index,out)` writes seven f64 values in O42 order on status 0, returns 1 for absent row or null output. Python `kernel_row` returns a typed tuple or None, `kernel_table()` enumerates to the first None. | own · F, API |
| O49 | Extension `wgridder_vis2dirty_{f32,f64}(opts,uvw,freq,vis,wgt,wgt2,mask,dirty,psf,info)` calls ex2. Accept None for unit vis, absent weights, mask or an unused output. | own · E 1258–1385 |
| O50 | Extension `wgridder_dirty2vis_{f32,f64}(opts,uvw,freq,dirty,wgt,mask,vis_real_view,info)` calls ex. Check buffer counts, kinds and contiguity before dispatch, release the GIL for both operations and preserve the status. | own · E 1392–1488 |
| O51 | `snel.core_wgridder` uses the extension. Status 1 becomes ValueError with `wgridder_last_error()`, other nonzero status RuntimeError. Reject unknown options with TypeError. | own · API, E, I validation |
| O52 | Python keyword-only `vis2dirty` requires `uvw,freq,vis,npix_x,npix_y,pixsize_x,pixsize_y,epsilon`. `wgt,mask` default None and `return_info` False. Accept O19 options including the kernel triple. Return D, or (D,info). | own · API |
| O53 | Python `dirty2vis` takes the O52 keywords with `dirty` replacing vis and dimensions inferred from it. Return V, or (V,info). | own · API |
| O54 | Python `dirty_psf` adds `single=False,wgt2=None` to O52. Return (D,P) or (D,P,info). Require wgt for wgt2. With two f32 arrays use B09, otherwise take the NumPy product before dispatch. | own · API |
| O55 | Convert coordinates to contiguous f64 and mask to u8. Borrow contiguous c64/c128 data and f32/f64 weights, otherwise coerce to c128 and f64 respectively. Standalone D follows c64 → f32, otherwise f64. V follows f32 → c64, otherwise c128. Paired output follows single. | own · API, I mixed |
| B10 | Standalone D excludes exact zero visibilities from activity. Paired D and P and prediction use the weight/mask selection even at such cells. | I selection |
| B11 | Zero rows, no selected cells or all zero weights produce raw zero arrays. A zero sky predicts zeros. Zero visibilities alone leave the paired PSF active. | I selection including zero sky |
| B12 | Skip masked and zero-weight NaN/Inf samples before arithmetic. Active nonfinite data propagate into D and leave the paired unit PSF independent. A masked NaN weight left D finite, an active one made it nonfinite. | I selection and boundary |
| B13 | Refuse a nonfinite UVW row if any channel on that row has nonzero mask and all supplied weight factors nonzero. Allow an entirely excluded row. | I validation and selection, API check_uvw |
| B14 | Require nonempty, positive, nondecreasing frequencies. Equal adjacent frequencies are accepted. Reject wrong shapes, odd extents, nonpositive pixel sizes and nonpositive ε. | I validation and selection |
| B15 | Reject an out-of-range kernel index, odd or undersized live grid, infeasible ε or incompatible sigma bounds with ValueError. | I validation |
| O56 | Use finite geometry, positive even extents and a defined n wherever needed. Reject invalid calls safely. Preserve the existing #507 and #558 tests, including active NaN and excluded zero-weight rows. | own · API, tests. Unverified boundaries in Q02. |
| B16 | `fits_image(uvw,freq,data,weights,width,height,scale_arcsec,epsilon=1e−6,single=False,imaging_weights=None,**kw)` uses `dx=dy=scale_arcsec π/648000` with v and w flipped. Transpose both arrays, divide by the same raw P[width/2,height/2] in working precision, then cast to f64. | I mixed, API |
| O57 | Preserve FITS result keys `dirty,psf,info,info_psf,psf_centre_raw` and common plan info. A zero centre has no unit-peak normalisation. Retain the validity comparison separately from the raw-zero gate. | own · API, I blank fits |
| B17 | Public `invert(uvw,freq,data,weights,imaging_weights,…,gridder="wgrid")` at ε=1e−6 returns `dirty,psf,gridder,stats,wgridder`. The last includes the plan, backend, ε and raw centre. With no weight the driver raises RuntimeError. | I mixed and boundary, wheel only |
| B18 | For the driver let `p=weights × imaging_weights`, live where p≠0. Report `gridded_count=nvis`, `image_weight=sum(p)`, `visibility_weight_sum=sum(weights[live])` in double, `max_gridded_weight=max(p)`, `min_w,max_w=wmin_d,wmax_d`, `n_w_layers=nplanes` and `psf_normalization=image_weight/raw centre`. | I stats |
| O58 | Keep `wstack` as the other driver's default. For wgrid propagate group plans, campaign backend, entry point, thread count and ε, FITS `WSCGKRNL=supp, RANGGRID=wgrid, RANGEPS=epsilon` and unchanged weight/count headers. | own · core_imaging, core_campaign, DF2 tests |
| O59 | The lightcurve dirty-only call uses native c64 and f32 inputs, double work, v/w flips, transpose and division by its supplied weight sum. CLEAN uses sum-normalised weights for inversion and unweighted prediction. Keep those normalisations outside the raw operator. | own · lightcurve 766–784, M 450–465, C 141–145 |

## 4. Accuracy, adjoint and reproducibility gates

`X` is the reference, `Y` the result, `E=Y−X`, `ε` the requested
accuracy. Raw D, P, paired D, paired P and V are separate products.

| ID | Requirement | Basis |
| --- | --- | --- |
| O60 | Compute `rms(x)=sqrt(Σ abs(x)²/Nentries)` without centring and `peak(x)=max abs(x)` using complex modulus. Compare the same valid entries, including defined inactive zeros. Compare shape, dtype, validity and nonfinite locations first. | own · D §3 |
| O61 | Use the direct §1 sum on the actual rounded inputs whenever feasible. Form phases and sums accurately, with compensated or higher-precision accumulation. Preserve the input product rounding in B09. | own · D §3, U |
| O62 | Estimate binary64 phasor roundoff by `16 × 2⁻⁵³ (1+2πT)`, T the largest sum of absolute phase terms in turns. This estimate adds no tolerance. Increase precision through phase formation and summation if reference error can decide the result, or mark unresolved. | own · D §3 |
| O63 | Direct, ordinary case. Require `rms(E) ≤ ε rms(X)`. | own · coordinator 28 Dec |
| O64 | Direct, ordinary case. Require `peak(E) ≤ 3 ε peak(X)`. | own · coordinator 28 Dec |
| O65 | Predeclare cancelling products. Require `peak(E) ≤ 3 ε L`, with `L=max_p abs(b_p) Σ_k abs(a_k z_k)` for D (unit z for P) and `L=max_k abs(a_k) Σ_p abs(b_p I_p)` for V. Report absolute rms and maximum too. No division by a vanishing signal. | own · coordinator, D §3 |
| O66 | Empty controls require exact numerical zero, including every inactive V cell. Keep signed-zero bits in all equality tests. | own · D §3 |
| O67 | Only when a direct sum is too large, record the operation count, reason, versions, host, flags, ε, precision and thread count. Use aligned ducc0 as X with direct checks on affordable subsets, including corners and long baselines. A failed direct check stands. | own · coordinator, D §3 |
| O68 | For the O67 fallback require `rms(E) ≤ 2 ε rms(X)` and `peak(E) ≤ 6 ε peak(X)`. Keep cancellation cases small and direct. | own · coordinator |
| O69 | For every case and metric compare new and 0.7.0 to the **same** reference on identical inputs. Report both errors, ratio when defined, new-minus-old rms and maximum, and repeat/reference uncertainty. More than twice the old error needs a stated cause before replacement, even inside the limits. Treat old zero and new nonzero as an increase needing explanation. | own · coordinator |
| O70 | For the thousands-of-turns `1e−12` case use H's 50-digit phase reference on its exact subset and report both misses relative to the old wheel. Record this as an exception with its status, never a pass by wheel agreement or a wider general limit. Keep ordinary gates at `1e−9` and coarser. | own · coordinator #744, H |
| O71 | With matched options and selection compute P02's dots s,t in high precision. Require `abs(s−t)/max(abs(s),abs(t)) ≤ 1e−12` in f64, zero if both vanish. Include flat and curved, shifted and flipped cases. No exception for an old wheel miss. | own · D §3, I |
| O72 | Report that same relative error in f32. Also screen `abs(s−t)/max(‖I‖₂‖D‖₂,‖V‖₂‖z‖₂) ≤ 1e−5` with zero discrepancy for two zero dots. The screen alone cannot qualify a path. | own · D §3 |
| O73 | Keep stricter existing checks. In particular retain the seed-8 norm-product test below `1e−12` and the metamorphic limit `8 machine_epsilon (supp^d + log₂(nu nv))` on `abs(s−t)/(‖V‖₂‖z‖₂)` with d=3 for multiple w planes and 2 otherwise. | own · test_core_wgridder 98–125, test_metamorphic 100–152 |
| O74 | At fixed plan, **same addition order only**, require optimised versus our scalar control within `1e−12` in both rms/rms and max/peak. Test zero controls directly. Exact controls below override this allowance. | own · R2 M4-R2 |
| O75 | If order changes, first measure scalar sensitivity on the same cases, precision and plan using the original and proposed orders, recording both norms, worst pixel, O13 correction and repeats. Freeze the measured order envelope before evaluating optimised results. An unexplained excess blocks the switch. Keep O63–O73 independent. | own · R2 M4-R2 |
| O76 | For pure scheduling, order-preserving scalar-equivalent paths, held grid budgets, prepared versus cold, cached versus computed and residual storage modes require floating `to_bits` or raw byte equality on the fixtures. No assertion of equivalence from arithmetic alone. | own · brief, D §3, M |
| O77 | At fixed platform, build, backend, SIMD and arithmetic, require identical SHA-256 per output on repeats and across every thread count, including 1, 4 and 16. Run fresh processes, record actual counts and compare arrays, files, stable metadata and status. Separate volatile timings. | own · coordinator, D §3 |
| O78 | With the option off, compare default files byte for byte, relative file sets, gains, masks, flags, model columns, beams, reports and FITS planes against the original manifests on Linux and Windows. Any default change stops for the owner. No hash rebaseline by the implementer. | own · brief, D §4 |
| O79 | Keep prior table-identity and same-ε comparator fixtures as historical controls. For the independent candidate test generated coverage, direct accuracy and adjointness instead of requiring a particular coefficient table or the old library-to-library rounding. Preserve every independent stricter test. | own · D §§3–4, R1 M4-1 |

## 5. Downstream images and speed

### 5.1 Image gates before any candidate code

For product p, `A_p` is 0.7.0 at ε, `B_p` is 0.7.0 at ε/10,
`Y_p` is the new gridder at ε. The original R1 review is distinct
from finding **M4-R1 in review 2**, which supersedes D §3 steps 4–5
for fixed depth.

| ID | Requirement | Basis |
| --- | --- | --- |
| O80 | Pin every downstream fixture, selection, input hashes, flags, weights, starting model, geometry, full PSF extent, beam, mask, thread count, command, environment, seed and executable. Use independent input copies and fresh outputs. Separate each image, channel, Stokes plane, MFS product and depth. | own · D §3 |
| O81 | Repeat each old arm twice, changing only ε. Pin `-single -wgridder-accuracy 1e-4` versus `1e-5` for production, `-double -wgridder-accuracy 1e-6` versus `1e-7` for GD. Otherwise use ε and ε/10 at the same precision. Verify actual settings. Unsupported pairs block judgement. | own · D §3 |
| O82 | Start with `-niter 0`. Capture full joined PSFs by `-replay-dump` from **each** inversion. Predict a fixed sky and reimage prediction differences with frozen weights and a common reference operator. | own · D §3 |
| O83 | At fixed CLEAN depth freeze mask and common beam, disable adaptive stops where possible and verify equal actual major and component counts. Equal caps alone do not qualify. If needed, repeat at a common attainable depth chosen on A,B before the candidate, otherwise mark unmatched. | own · D §3 |
| O84 | Measure on matching finite pixels for dirty, unit-peak full PSF, residual, common-beam-convolved model, restored and reimaged prediction products. Retain raw normalisation, beam, physical units and validity masks. A changed validity mask fails. | own · D §3 |
| O85 | Define σ from the original off-source residual as `1.4826 median(abs(x−median(x)))` on the frozen region. Record the conversion to the product's units. An undefined noise scale or incomparable units require a resolved control. | own · D §3 |
| O86 | For m = rms and maximum separately let `S_p,m` be the largest reproducible paired `m(A_p−B_p)`. Record repeat scatter and measure `e_p`, the old gridder's **relative rms error at ε on that same product**, as `rms(A_p−X_p)/rms(X_p)` for a resolved same-product reference X. Record the reference construction, domain and scale separately from the shift. A point result, another image's error or a nominal ε cannot supply this denominator. | own · D §3, R2 M4-R1 |
| O87 | Freeze `L_p,m = S_p,m × ε / e_p`. Use the same **rms** denominator for both metrics. If e is expressed in units of ε, divide the shift by that number. The numerator allowance is one ε even on a large image. | own · R2 M4-R1 |
| O88 | If `L_p,rms > 0.01σ` **or** `L_p,max > 0.05σ`, report the product and both limits and **stop for the owner before code**. Do not clip or relax a limit. | own · brief, R2 M4-R1 |
| O89 | Where the denominator is missing, zero or unresolved, or the shift is zero, rounded away or dominated by repeat noise, obtain a better-resolved old control or an advance owner decision. No candidate-derived tolerance. | own · D §3, R2 M4-R1 |
| O90 | At verified fixed depth judge `m(Y_p−B_p) ≤ L_p,m` for **both** metrics on **every** product, always comparing to old ε/10. Operator gates remain mandatory. | own · R2 M4-R1 |
| O91 | For free-running CLEAN including smoke-sky keep normal stops. Freeze apertures, catalogue, positions, matching radius and off-source regions on A. From normal-stop A,B repeats freeze per-image limits for integrated and peak flux, noise and matched positions, using the same scaling as a starting point only. Preserve independent science limits. | own · D §3, R2 M4-R1 |
| O92 | Compare normal-stop candidate science measures with the old normal-stop control. Report missing or extra sources, masks, pixel changes, stops and depth. Investigate differences without imposing fixed-depth pixel bounds across different solutions. | own · D §3 |
| O93 | Trace each changed image through later predictions and solves. Recheck all affected beam, flux, gain, flag, held-out, convergence and release comparisons on the final pin. Retain old misses and receipts. | own · D §4 |

### 5.2 Replacement and optional speed switches

| ID | Requirement | Basis |
| --- | --- | --- |
| O94 | Before code the coordinator profiles 0.7.0 separately for ordinary inversion, full 2N unit PSF, prediction including solve prediction, and combined work. Use single 1e−4 and double 1e−6 at 1 and 16 threads, G7 GC/GD, R0s image one and chain at current mask depth with the fast loop, and joined multiscale dev-img-3k. Count true repeated PSFs. | own · D §1 |
| O95 | Preregister each affected workload, matched work and complete normal-stop job. On nash only, the host coordinator runs warm exclusive 16-thread comparisons at fixed affinity, memory policy, builds, inputs, precision, ε and products. Keep instrumented attribution separate from timed walls. | own · D §2 |
| O96 | **Before code**, publish three valid warm 0.7.0 baseline walls B per workload and freeze `δ=(max B−min B)/median B` separately for each. | own · brief, D §2 |
| O97 | Run three interleaved pairs old/new, new/old, old/new per workload. Retain all attempts, rejection reasons, call counts, settings, stop, hashes, quality, inclusive wall, tree CPU and peak RSS. Resolve drift or invalid load and repeat the series without widening δ. | own · D §2 |
| O98 | Replacement requires all correctness gates, confirmed complete coverage with no legacy fallback and `median(new wall / paired 0.7.0 wall) ≤ 1+δ` **on each workload**. A tie qualifies. Include a same-build attribution control and report current main separately. | own · owner and coordinator, D §2 |
| O99 | An optional switch must pass correctness, reduce inclusive wall in **every valid target pair** against the same parent with only that switch off, and avoid any median regression elsewhere. Ambiguous results leave it off. It cannot replace O98. | own · D §2 |
| O100 | Keep K for licensing. Only fund tiled spread S or batched gather V where ordinary work is material and measured active kernel updates per core-second are at most half the matched one-core practical ceiling. Log cold and warm costs for reuse R and FFT changes F. | own · D §§1–2 |
| O101 | Test a real-input PSF shortcut only on eligible centred square f32 unit inputs with real weights and no added input phase, against the full complex control. Apply w phase before taking real parts, handle DC and Nyquist once. A narrower PSF is outside M4. | own · D §2 P |
| O102 | Only test completed PSF reuse on verified repeated standalone calls with immutable identical inputs, ordered coordinates, selection, masks, weights, options, plan, build and environment. Verify bytes on hits and misses on changes. Include handoff and storage costs. | own · D §2 A |

## 6. Black-box evidence and frozen cases

These are readings of the old binaries, not results for a replacement.
The following keys pair scripts and outputs. The new scripts print to
stdout. The tables here are their compact receipts, including misses.
All synthetic runs in this session used the authorised Windows wheel
environment on glacier on 28 December 2026 with snelkat 0.7.0, ducc0
0.42.0 and NumPy 2.5.5. Reproduction from the export root, where
`$py` is the supplied black-box Python executable, uses these commands.

```powershell
$env:CARGO_BUILD_JOBS='4'
$env:RAYON_NUM_THREADS='4'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
& $py -I -B .\research\results\mit-design-m4\probe.py
& $py -I -B -u .\research\results\mit-spec-m4\interface.py
& $py -I -B .\research\results\mit-spec-m4\rounded.py base shift unequal cancel
& $py -I -B .\research\results\mit-spec-m4\rounded.py divn widew
& $py -I -B .\research\results\mit-spec-m4\rounded.py large
```

### T · reviewed point probe, repeated here

[Script](results/mit-design-m4/probe.py) and [original output summary, §3](mit-design-m4.md).
Seed 259, L base geometry and data below, unit source (7,18) and w
multiplied by 1 or 32 **after** the base scaling. Maximum active w phase
at this pixel 0.85568 and 27.38168 turns. Estimated phasor rounding
scales 4.63e−13 and 7.22e−13. Only V is tested against a direct sum
here. Pairs below are relative rms / relative maximum, **not** divided
by ε. f4 and f8 denote f32 and f64 throughout.

| w multiplier | Type and ε | Wheel V | ducc0 V | Wheel dot gap | SHA-256 prefix D,P,V |
| --- | --- | --- | --- | --- | --- |
| 1 | f4 0.0001 | 8.08e-6 / 1.92e-5 | 8.07e-6 / 1.93e-5 | 5.94e-8 | 0521d6798219 |
| 1 | f8 1e-06 | 2.60e-7 / 4.07e-7 | 1.01e-7 / 1.66e-7 | 5.91e-16 | b00f141dccea |
| 1 | f8 1e-10 | 8.45e-12 / 1.38e-11 | 8.45e-12 / 1.38e-11 | 1.77e-15 | f4dd7d63318d |
| 1 | f8 1e-12 | 2.37e-13 / 3.75e-13 | 2.37e-13 / 3.75e-13 | 7.38e-16 | d69f79c4f26d |
| 32 | f4 0.0001 | 8.09e-6 / 1.82e-5 | 8.09e-6 / 1.83e-5 | 5.53e-7 | 5fad57eecad9 |
| 32 | f8 1e-06 | 5.62e-8 / 6.68e-8 | 5.62e-8 / 6.68e-8 | 8.45e-14 | 3ce96f8fea0d |
| 32 | f8 1e-10 | 1.35e-12 / 2.38e-12 | 1.35e-12 / 2.37e-12 | 1.75e-14 | c0b985e0640f |

All seven point checks passed. Raw in-process repeats of D,P,V matched
byte for byte for each row. Reversing the data sign changed D and kept
paired P bytes. Changing one mask bit changed P bytes. With the wrong w
sign the point maximum error was about 1.98 of peak. At f64 1e−6 the
base PSF reversal difference was 0.108 of peak versus 5.69e−16 with w
zeroed. For ×32 the wheel–ducc0 D difference was 3.45e−9 of peak versus
3.09e−13 for V. Review 2 observed order sensitivity near an edge in the
comparison tool. Amplification by the correction is a hypothesis.

### I · interface and dense-sky checks

[Script](results/mit-spec-m4/interface.py), seed 259, 13×3, 32×24,
steps (0.003,0.002), shifted centre (0.018,−0.021) for geometry, signed
weights, mask bytes 0,1,2, 35 active, f64 ε=1e−9. For each pair of
switches the eight choices of u,v,w flips were compared to the full
direct matrix. Columns give worst relative rms / maximum across the
eight, the largest wheel dot gap and the wrong-centre V rms control
(which flips the baseline including the centre). V off disables
`allow_nshift`. The ducc0 calls specify one thread.

| w / divide | D | P | V | V off | Dot | ducc0 D | ducc0 V | Wrong centre |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| False / False | 2.8999e-11 / 8.8439e-11 | 2.929e-11 / 5.0816e-11 | 3.4883e-11 / 2.6391e-11 | 3.4883e-11 / 2.6391e-11 | 1.5484e-11 | 2.9232e-11 / 8.8701e-11 | 3.4942e-11 / 2.6263e-11 | 1.4239 |
| False / True | 2.8999e-11 / 8.8439e-11 | 2.929e-11 / 5.0816e-11 | 3.4883e-11 / 2.6391e-11 | 3.4883e-11 / 2.6391e-11 | 1.5484e-11 | 2.9232e-11 / 8.8701e-11 | 3.4942e-11 / 2.6263e-11 | 1.4239 |
| True / False | 1.1164e-10 / 2.0329e-10 | 1.1462e-10 / 1.2177e-10 | 1.504e-10 / 1.9212e-10 | 5.0688e-11 / 5.3105e-11 | 9.2811e-14 | 1.1163e-10 / 2.0329e-10 | 1.504e-10 / 1.9211e-10 | 1.6903 |
| True / True | 1.1164e-10 / 2.032e-10 | 1.1461e-10 / 1.2183e-10 | 1.5039e-10 / 1.9202e-10 | 5.0695e-11 / 5.3149e-11 | 3.2251e-14 | 1.1164e-10 / 2.032e-10 | 1.5039e-10 / 1.9202e-10 | 1.6904 |

**Four old adjoint misses.** With w disabled and both u and v flipped,
for each value of divide, the 60-digit dots give 5.154298325662270
and 5.154298325619976 (gap 8.20577e−12) without w flip and
5.154298325635693 and 5.154298325555884 (1.54840e−11) with it.
Both operators pass the direct error limits. The cause of these dot
misses is unknown. The initial hypothesis that the flips also reverse
the centre failed. One intermediate diagnostic print was cut short by
a closed output pipe. The complete run above exited successfully.

| I output | Observed result |
| --- | --- |
| Selection, unshifted D,P,V | SHA-256 `c1a73fc7381cb330e6bf7c110ba4ace209d6fc6ed7445327a2682a1e772cf5f0`. O21 fields in order. Active absolute w bounds matched. Replacing 2 by 1 kept D bytes. |
| Weight-bearing visibility set to zero | D-only nvis 34, paired 35. Paired P bytes unchanged. |
| No rows, no weight or no selection | Zero active cells, zero nonzeros in D-only, D, P and V. Zero sky also gave zero nonzeros in V. |
| All data zero with weights retained | D-only nvis 0, paired 35. D zeros and 768 nonzero P pixels. |
| NaN or Inf behind mask or weight zero | D-only, paired D and P each matched finite-control bytes. Inactive NaN UVW also preserved D bytes. |
| Active NaN or Inf | Zero finite D pixels in both calls. P bytes matched the finite control. |
| Mixed inputs | f32/c64 and f64/c128 output pairs. In both modes D and P matched the preformed f32 weight product and separate cast calls byte for byte. |
| FITS and public driver | (24,32), raw centre matched. Both arrays matched transposed normalised controls and driver bytes. All eight stats checks in the probe passed. Empty FITS raw centre 0, no finite dirty pixels. Driver raised RuntimeError (“no visibility carries weight”). |
| NaN weight | 768 finite D pixels behind the mask, zero finite D pixels at a live sample. |
| Horizon diagnostic, outside O02 | Zero baseline, 1/16 step. At (1,12), (0,12), (0,0) flat D and V were within 1e−9 of 1. With w enabled and division off this also held at zero baseline. With w and division on D gave 2.873684832, +Inf, 0 respectively. All three impulse predictions were nonfinite on that grid. No extrapolation to other baselines. |
| Accepted | Equal positive channel frequencies, nx=2, public override (0,64,64) at ε=1e−4. Row 0 present, row 10⁸ absent. No row values collected. |
| Rejected with ValueError | Wrong vis shape, active bad UVW (row 4), no channels (message refers to UVW), descending, zero or negative frequency, odd image, zero or negative cell, ε=0, f64 1e−14, f32 1e−9, reversed sigma bounds, out-of-range index, odd grid and live 2×2 grid. Unknown option raised TypeError. |
| Empty activity with a 2×2 override | Wheel accepted it. Current callers explicitly check geometry before work. See O25 and Q01. |
| Cancellation, two nearly opposite samples and adjacent ±1 pixels | D absolute rms 1.53351e−14, max/L 7.37208e−14. V absolute rms 1.14241e−11, max/L 5.71205e−12. Both pass. |

### L · glacier geometry ledger

[Generator and direct sums](results/mit-m4-limits/limits_probe.py) and
[full output](results/mit-m4-limits/glacier-20261228.jsonl), supplied by
glacier. SHA-256 `6f06e246e9e7e2cecea638ceaded5a08f125bd6f22b34c54b4a38f070e96d264`.
The script's public calls use default worker settings. Actual host thread
counts were not recorded in the JSONL.

Each case restarts NumPy default_rng(259), draws 512 triples uniformly
from ±500 m, scales w by 4 and uses four evenly spaced channels from
0.9 to 1.2 GHz inclusive. Then independent standard normal real and
imaginary parts, uniform weights [0.2,1), mask uniform >0.2,
40 random flat pixel indices followed by 40 normal amplitudes assigned
in order. Exceptions below. Centres and pixel sizes in radians.

| Case | nx × ny | dx, dy | cx, cy | Divide | Max w turns | Exception |
| --- | --- | --- | --- | --- | --- | --- |
| base-128 | 128² | .0002, .0002 | 0, 0 | no | 1.307 | — |
| shift-256 | 256² | .0002, .0002 | .012, −.007 | no | 9.820 | — |
| unequal-384x160 | 384×160 | .00015, .00031 | −.004, .009 | no | 8.766 | — |
| divn-wide-256 | 256² | .0012, .0012 | 0, 0 | yes | 190.41 | — |
| wide-w-256 | 256² | .0012, .0012 | 0, 0 | yes | 7616.33 | ±2000 m, w ×40 instead of ×4 |
| cancel-128 | 128² | .0002, .0002 | 0, 0 | no | 1.307 | Sky +1 at (42,32), −1 at (43,32) |
| large-1024x768 | 1024×768 | .0001, .0001 | .003, .002 | no | 18.180 | 1024 rows |

Each pair is `rms(E)/rms(X) / ε` and `peak(E)/peak(X) / ε`. For
cancel the archive uses summed input instead of peak for both products,
with the unmasked maximum weight for V. Only V's input was changed,
so D also has the ordinary base check. The 1e−4 rows use f32, others
f64. The archive formed the f32 reference **before** input casts.
U below repeats those cases after rounding. No large 1e−12 reading was
supplied.

| Case | ε | Wheel D | Wheel V | ducc0 D | ducc0 V |
| --- | --- | --- | --- | --- | --- |
| base-128 | 1e-4 | 0.0730 / 0.104 | 0.0750 / 0.0852 | 0.0731 / 0.103 | 0.0751 / 0.0857 |
| base-128 | 1e-6 | 0.170 / 0.306 | 0.156 / 0.159 | 0.0833 / 0.155 | 0.0730 / 0.0752 |
| base-128 | 1e-9 | 0.111 / 0.168 | 0.108 / 0.115 | 0.111 / 0.168 | 0.108 / 0.115 |
| base-128 | 1e-12 | 0.158 / 0.202 | 0.157 / 0.202 | 0.158 / 0.202 | 0.157 / 0.202 |
| shift-256 | 1e-4 | 0.0726 / 0.107 | 0.0614 / 0.0588 | 0.0726 / 0.106 | 0.0614 / 0.0584 |
| shift-256 | 1e-6 | 0.0568 / 0.200 | 0.0642 / 0.0576 | 0.0568 / 0.200 | 0.0642 / 0.0574 |
| shift-256 | 1e-9 | 0.0208 / 0.0509 | 0.0211 / 0.0187 | 0.0208 / 0.0497 | 0.0210 / 0.0181 |
| shift-256 | 1e-12 | 0.0743 / 0.137 | 0.0815 / 0.0980 | 0.0741 / 0.131 | 0.0813 / 0.0951 |
| unequal-384x160 | 1e-4 | 0.0741 / 0.0933 | 0.0786 / 0.0778 | 0.0742 / 0.0926 | 0.0787 / 0.0775 |
| unequal-384x160 | 1e-6 | 0.0544 / 0.136 | 0.0704 / 0.0687 | 0.0544 / 0.136 | 0.0704 / 0.0687 |
| unequal-384x160 | 1e-9 | 0.0392 / 0.114 | 0.0403 / 0.0443 | 0.112 / 0.191 | 0.126 / 0.146 |
| unequal-384x160 | 1e-12 | 0.0763 / 0.139 | 0.0815 / 0.0952 | 0.0761 / 0.142 | 0.0814 / 0.0931 |
| divn-wide-256 | 1e-4 | 0.0731 / 0.107 | 0.0569 / 0.0658 | 0.0731 / 0.105 | 0.0569 / 0.0668 |
| divn-wide-256 | 1e-6 | 0.0571 / 0.159 | 0.0632 / 0.0645 | 0.0571 / 0.159 | 0.0632 / 0.0647 |
| divn-wide-256 | 1e-9 | 0.0209 / 0.0468 | 0.0205 / 0.0157 | 0.0210 / 0.0518 | 0.0205 / 0.0160 |
| divn-wide-256 | 1e-12 | 0.132 / 0.196 | 0.131 / 0.153 | 0.132 / 0.192 | 0.130 / 0.152 |
| wide-w-256 | 1e-4 | 0.0738 / 0.125 | 0.0578 / 0.0575 | 0.0738 / 0.125 | 0.0578 / 0.0576 |
| wide-w-256 | 1e-6 | 0.0574 / 0.147 | 0.0607 / 0.0506 | 0.0574 / 0.147 | 0.0608 / 0.0504 |
| wide-w-256 | 1e-9 | 0.0245 / 0.0648 | 0.0247 / 0.0286 | 0.0245 / 0.0648 | 0.0248 / 0.0285 |
| wide-w-256 | 1e-12 | 2.54 / 5.72 | 2.69 / 4.43 | 2.54 / 5.72 | 2.69 / 4.43 |
| cancel-128 | 1e-4 | 0.0730 / 0.0105 | 0.0536 / 0.0829 | 0.0731 / 0.0104 | 0.0536 / 0.0839 |
| cancel-128 | 1e-6 | 0.170 / 0.0309 | 0.0720 / 0.132 | 0.0833 / 0.0157 | 0.0367 / 0.0533 |
| cancel-128 | 1e-9 | 0.111 / 0.0170 | 0.0244 / 0.0362 | 0.111 / 0.0170 | 0.0244 / 0.0362 |
| cancel-128 | 1e-12 | 0.158 / 0.0204 | 0.103 / 0.158 | 0.158 / 0.0204 | 0.103 / 0.159 |
| large-1024x768 | 1e-4 | 0.0728 / 0.101 | 0.0864 / 0.0958 | 0.0728 / 0.0999 | 0.0864 / 0.0958 |
| large-1024x768 | 1e-6 | 0.0576 / 0.144 | 0.0350 / 0.0374 | 0.0576 / 0.144 | 0.0350 / 0.0374 |
| large-1024x768 | 1e-9 | 0.0212 / 0.0578 | 0.0153 / 0.0167 | 0.0212 / 0.0523 | 0.0153 / 0.0167 |

26 of 27 settings passed both archived D and V screens for both
tools. Both failed wide-w-256 at 1e−12. L is the full-array binary64
diagnostic there. H is the deciding reference.

### U · rounded f32 controls

[Script](results/mit-spec-m4/rounded.py), same generator and ε=1e−4.
The script reuses the supplied direct sums after widening **already
rounded** visibilities, weights and sky. Cancellation uses O65's
selected maximum weight. Same units as L, explicit ducc0 one thread.
Both tools passed all seven settings. The direct sums in L and U use
binary64 NumPy reductions, so O62 still applies on a close call.

| L case stem | Wheel D | Wheel V | ducc0 D | ducc0 V |
| --- | --- | --- | --- | --- |
| base | 0.0730223 / 0.103805 | 0.0750402 / 0.085177 | 0.0730573 / 0.102869 | 0.0750978 / 0.0856744 |
| shift | 0.0726122 / 0.106635 | 0.0613657 / 0.058804 | 0.0726201 / 0.106167 | 0.061363 / 0.0584052 |
| unequal | 0.0741007 / 0.0933036 | 0.0785852 / 0.0777494 | 0.0741697 / 0.0926453 | 0.0786612 / 0.0774766 |
| cancel | 0.0730223 / 0.0104843 | 0.0536464 / 0.0829395 | 0.0730573 / 0.0103898 | 0.0536047 / 0.0839898 |
| divn | 0.0731216 / 0.107072 | 0.0568543 / 0.0656392 | 0.073117 / 0.10487 | 0.0569251 / 0.0667148 |
| widew | 0.0738004 / 0.124664 | 0.0577683 / 0.0574642 | 0.0737891 / 0.125103 | 0.0577845 / 0.0575603 |
| large | 0.0727761 / 0.10145 | 0.0864435 / 0.0957438 | 0.0728066 / 0.0998856 | 0.0864323 / 0.095758 |

### H · thousands of turns, #744

[Reference script](results/mit-m4-limits/widew_hp.py) and
[glacier output](results/mit-m4-limits/widew_hp.json), SHA-256
`ae3f56074a449ed45612b050a973218a7bedd421e5b3aef1939426d6ffe2aabb`.
Seed 7 draws 60 x then 60 y indices, adds all four corners, then draws
60 rows with all four channels. Coordinates and phases use 50 decimal
digits through reduction modulo one turn. Trigonometric evaluation and
summation thereafter use binary64. The error numerators cover **64
pixels and 240 visibilities**, normalised by the full binary64 direct
rms and peak, in units of 1e−12. A full 50-digit image was never measured.

| Tool | D rms / max | V rms / max | Status |
| --- | --- | --- | --- |
| 0.7.0 | 3.52109 / 3.32913 | 3.02095 / 3.22993 | misses both limits |
| ducc0 0.42.0 | 3.52276 / 3.33207 | 3.01977 / 3.22850 | misses both limits |
| Binary64 direct vs H | — / 1.21269 | — / 1.27515 | reference diagnostic |
| MIT vs H and ratio to 0.7.0 | pending | pending | report size and direction of miss |

The binary64 reference explains some uncertainty but the misses remain
against H. Their root cause is unknown. L passes at 1e−9, 1e−6 and
1e−4 for this geometry. Neither H nor L proves anything about a new
implementation.

## 7. Required coverage and receipt forms

| ID | Requirement | Basis |
| --- | --- | --- |
| O103 | Replay all T, I, L, U and H cases. Include direct P, unit, separate and paired D/P, V and adjoint checks on matching inputs. U supplies L's f32 rounded controls. Report missing products as pending. | own · D §3, brief |
| O104 | Extend L base at its four precisions/settings to a central impulse, each corner, the T point, dense normal sky, zero sky, zero w, flat calls, each w sign in isolation and both signs, every flip, centre shift, n-shift on/off, signed and zero weights, nonbinary and empty masks, active zero and masked NaN. Change one factor per control before combining. | own · D §3, I |
| O105 | Keep seed 3, 32², 40 rows × 2 channels at 1.0/1.3 GHz, field 0.2 and maximum w 600 wavelengths from test_core_wgridder. Draw u,v independently uniform ±0.45/cell and w uniform ±600 in wavelengths at 1.3 GHz. Then draw normal real and imaginary data and uniform weights [0.5,1.5). Include seed 8 with seed-1 dense sky and a separate 2-unit source at (5,20), seed 12 comparator, seed 21 borrowed inputs, and the metamorphic shifts, conjugation, PSF and mutation tests. | own · test_core_wgridder, test_metamorphic |
| O106 | Exercise native and mixed types, single versus double, two weights versus product, zero and invalid arguments, FITS orientation, and plane groups 1,3,4. Test plan invalidation on changed options, mask, ordering, geometry or weights. Reuse for five majors and compare each with cold computation. | own · DF2, M, D §2 |
| O107 | The optional optimisation screen uses seed 259, 512² and 1024², 16384 rows × 8 channels, random, concentrated, seam and hot-tile coverage, signed long and zero w, empty and partly masked bands, sparse and dense skies. Keep directions inside the disc and u,v sampled. Include awkward rectangles for FFT changes. | own · D §2 |
| O108 | For that screen use one warm-up and three alternating pairs under a fixed worker budget. Reject incorrect switches, excess memory or no median inclusive saving on target. A glacier result cannot qualify a switch. | own · D §2 |
| O109 | Preserve the GeMClean full PSF, beam, memory, reports, multi-input, replay and start-model controls, Gram and certified paths, dev-smoke, dev-img-3k, A1 small image/Sp/Sd/lightcurve outputs, archived gains and all affected selfcal, line, polarisation, mosaic, DD and release gates. Include a real inversion when replay bypasses gridding. | own · D §4 |
| O110 | Keep a receipt per setting with build and wheel pins, host, CPU/SIMD, precision, ε, threads, seed, ordered input hashes, shape, cells, shifts, signs, selection, active count, w range, full options, reference precision/domain, plan diagnostics, per-product errors, old ratios, adjoint, raw SHA-256, wall, CPU, RSS, status and reason for any rejected run. | own · D §§1–4 |

Each slot below expands per precision, ε and product. Measured L and U
values are above. No candidate readings were supplied.

| Glacier case | Old D,V / ducc0 D,V | Raw P / paired / adjoint | Candidate metrics, ratio, hashes and receipt |
| --- | --- | --- | --- |
| Large 1024×768 | L large, U large | pending | pending |
| Shifted centre | L shift, U shift | pending | pending |
| Unequal axes | L unequal, U unequal | pending | pending |
| Division by n | L divn, U divn | pending | pending |
| Base and cancelling | L base/cancel, U base/cancel | pending | pending |
| Thousands of turns | L wide-w, U widew, H | pending | pending |

| Image ledger per case, channel, Stokes/MFS, product | Old ε, ε/10, type and verified depths | Repeats, units, σ, e and reference | Shifts and scaled limits | Owner stop, paths and hashes |
| --- | --- | --- | --- | --- |
| Fixed dirty and full PSF | pending | pending | pending | pending |
| Frozen-sky prediction, reimaged | pending | pending | pending | pending |
| Fixed-depth residual, convolved model, restored | pending | pending | pending | pending |
| Free CLEAN integrated and peak flux, noise, position | pending | pending | pending | pending |

| Cost ledger per workload and stop mode | Three baseline walls and δ | Paired wall ratios | CPU, RSS, hashes, status and receipt |
| --- | --- | --- | --- |
| 0.7.0 → complete candidate | pending | pending | pending |
| Parent off → optional switch on | parent control | pending | pending |

## 8. Pending decisions and measurements

| ID | Open item | Disposition |
| --- | --- | --- |
| Q01 | Indexed overrides and row query | Pending owner decision before integration. Preserve the old API on the unchanged path. A distinct versioned namespace for independent plans or explicit retirement needs approval. Until decided, an unrecognised legacy ID must fail clearly on the new path. Include callers that use row 0 to test sizes and sharing. |
| Q02 | Boundaries beyond the validated field | Pending owner disposition of horizon/out-of-disc inputs, nonfinite geometry beyond #507 and empty-override differences. I records the zero-baseline and blank-image observations. The curved accuracy domain remains `r²<1` across the retained field. |
| Q03 | Image limits | Pending glacier controls and limits from O80–O92 **before code**, including same-product e and reference for each nonlinear product. No downstream values were supplied. Either σ ceiling exceeded stops for the owner. |
| Q04 | Baseline profile and spread | Pending host coordinator O94–O96 before code. No nash run by the spec writer. |
| Q05 | Scalar order sensitivity | Pending the independent scalar implementation for each changed order, before that optimisation is judged. Include edge correction and dot tests. |
| Q06 | Known old misses | Pending diagnosis of #744 and I's flat shifted dot discrepancy. Preserve the H comparison and O71 gate. No mitigation inferred from these observations. |
| Q07 | Remaining coverage | Pending full case receipts, thread sweep, memory, archive, CI and release controls with the new implementation. Confirm integrations outside the surviving callers on the release pin. |
| Q08 | Start and promotion | Pending independent spec review, clean-room log audit and owner release choice. Owner controls any change to defaults or reference hashes. |

## 9. Reading and provenance register

The only external URLs opened were the following papers. Dates are the
fetch dates for the cited public statements. Section and equation numbers
refer to these PDFs.

| Key | Paper | Fetched |
| --- | --- | --- |
| A | Arras et al., [Efficient wide-field radio interferometry response](https://arxiv.org/pdf/2010.10122), eq. 1, §§3.1, 5–5.1 | 2026-12-28 |
| B | Barnett, Magland and af Klinteberg, [A parallel non-uniform fast Fourier transform library based on an “exponential of semicircle” kernel](https://arxiv.org/pdf/1808.06736), §§1.2, 3.1.1 | 2026-12-28 |
| Y | Ye et al., [High accuracy wide field imaging method in radio interferometry](https://arxiv.org/pdf/2101.11172), §§4–6, algorithms 5–6 | 2026-12-28 |

Local documents and files consulted, including excerpts, matching lines
and API declarations. Paths are relative to the supplied export.
No references embedded in those documents are counted as reads.

| Key | Paths or input |
| --- | --- |
| Brief | Owner's stdin #259 assignment and coordinator instructions, `AGENTS.md`, `research/README.md` (index excerpts), `research/STATE.md` (current status and recent log excerpt) |
| D | [Reviewed design](mit-design-m4.md) |
| R1, R2 | [First review](results/mit-design-m4/REVIEW-1.md), [second review](results/mit-design-m4/REVIEW-2.md) |
| T, L, H | `research/results/mit-design-m4/probe.py` and `research/results/mit-m4-limits/` files `limits_probe.py`, `glacier-20261228.jsonl`, `widew_hp.py`, `widew_hp.json` |
| I, U | New `research/results/mit-spec-m4/interface.py` and `rounded.py`, their stdout and this note |
| API | `python/snel/core_wgridder.py`, public wrapper and contract |
| F, E | `core/src/ffi_wgridder.rs`, `core/py/src/lib.rs` and `core/py/src/clean.rs` |
| C, M, S | `core/src/clean_certified.rs`, `core/src/gemclean/measure.rs` and `core/src/gemclean/stale_bound.rs`, caller and fixture excerpts |
| G | `core/src/gridder_gram.rs`, `core/src/bin/gridder_gram_bench.rs` and `core/src/bin/gram_solver_bench.rs`, call sites |
| Other Rust matches under `core/src/` | `lib.rs`, `clean_major.rs`, `prox_solver.rs`, `gemclean/sim.rs`, `gemclean/memlimit.rs`, `gemclean/kernels.rs`, `gemclean/scratch.rs` (types and signatures) |
| Other Rust matches under `core/` | `examples/stack57.rs`, `examples/clean_major_cycles.rs`, `examples/gemclean_sim.rs`, `examples/stop_rule_probe.rs`, `examples/clean_certified.rs`, `benches/fft_layout/passes.rs` and `benches/fft_layout/build.rs` (benchmark wiring only) |
| Python matches under `python/snel/` | `core.py`, `core_cli.py`, `core_campaign.py`, `core_imaging.py`, `lightcurve.py` and incidental `nplanes` matches in `f5net.py` |
| Tests under `tests/`, including DF2 | `test_core_wgridder.py`, `test_wgridder_nan_558.py`, `test_df2b_wgrid.py`, `test_df2c_campaign_gridder.py`, `test_metamorphic.py`, `test_numerics_507.py`, `test_lightcurve_read_565.py`, `test_df_exact_418.py` and `test_w4_3_kernels.py` (selected cases, assertions or names). Filename hits only for `test_core_cli.py` and `test_d1_docs.py`. |

Black boxes were called through public functions only. The driver contract
in B17–B18 comes from the public wheel. No installed files, excluded
sources, version history or live issues were opened. No further document
required a stop.

## For the coordinator

The spec and two MIT probe scripts are ready for the clean-room handoff.
The next records are Q01–Q04 and the independent review. Register both
probe paths in the two source inventories on import, since those inventories
are absent here. Preserve the failed controls. The measured spread and
per-image limits remain empty until their owners supply the receipts.

## Amendments from review 4 (2026-12-28), binding

Review 4 (Claude, clean room) wrote the text below. It is copied here from the review without any change of content,
by the glacier session, which writes no spec text of its own. Where it differs from a rule above, it wins.

### The eight pending items

| Item | State | Text to add |
|---|---|---|
| Q01 kernel index | Settled as a proposal. No default changes. | "Keep the function names, shapes and range behaviour: row 0 exists, an unknown index gives None or ValueError. Numbers belong to the table of that build only. Report the gridder implementation beside the index. Do not promise that an old number means the same kernel." |
| Q02 boundaries | Settled by measurement, next table. | See below. |
| Q03 image limits | Formula settled (O80 to O92). Only glacier's numbers are missing. | "Freeze the numbers before the first image made with the new gridder. Scalar code does not wait for them. Stop for the owner only above 0.01 sigma rms or 0.05 sigma maximum." |
| Q04 timing spread | Rule settled: no slower than 0.7.0 on nash beyond the spread of the repeats. Numbers are missing. | "Freeze the numbers before the first timing of a candidate. Scalar code does not wait for them." |
| Q05 order of sums | Not blocking. | "Measure it with the finished scalar control, by the procedure in O75, before judging each changed order." |
| Q06 old misses | Both causes found, below. | See below. |
| Q07 remaining coverage | Belongs to the finished candidate. Not blocking. | "Before promotion, not before code." |
| Q08 start and promotion | Start is cleared by this review and the audit. | "Promotion, defaults and reference hashes stay with the owner." |

**Q02, what 0.7.0 does.** The new gridder should do the same, following the coordinator's line.

| Case | 0.7.0 |
|---|---|
| Pixel outside the unit disc, w used | Uses `n - 1 = -sqrt(r^2 - 1) - 1`. Factor 1 without the division by n. With the division, the image is 0 there and the pixel adds nothing to a prediction. |
| Pixel exactly on the horizon, with the division | Image is +Inf, and a prediction is all NaN. Without w: normal. |
| NaN or Inf coordinates on rows of zero weight | Accepted. Output is finite, and the prediction is 0 there. |
| NaN or Inf centre, Inf pixel size, NaN frequency | Accepted, but the output is not finite. |
| NaN pixel size, NaN accuracy, image size 0 | ValueError |
| Inf frequency | ValueError "too many w planes" |
| All weights zero | Any override is accepted, also one too small, odd or with a huge index. |
| Live data with a bad override | ValueError: "grid too small", "image and grid sizes must be even", or "kernel index out of range" |
| Kernel index -1 | Automatic, sizes are ignored |

Two additions. First, "Accept every geometry and accuracy that 0.7.0 accepts". Second, the stricter `check_grid` in the callers stays as it is (O25). On the horizon case I recommend copying 0.7.0 for now and reporting it, because a user can reach it.

**Q06, the #744 case.** The cause is the rounding of double-precision phases, not the kernel. A plain direct sum in double precision has the same kind of error.

| Turns of phase | 0.7.0 at 1e-12 | Plain direct sum in double |
|---|---|---|
| 2,321 | 2.3e-13 | 3.7e-13 |
| 2,767 | 5.0e-13 | 4.0e-13 |
| 3,753 | 1.0e-12 | 5.5e-13 |
| 9,388 | 3.3e-12 | 1.5e-12 |

At 1e-9 the error hardly depends on the turns. The reference used 80-bit numbers. Add to O70: "No gridder with plain double-precision phases can promise 1e-12 there. A fix needs phases in extended precision. Without it this is a documented limit."

**Q06, the flat shifted adjoint miss.** The absolute mismatch is the same as in the other flat cases, about 1e-14 of the size of the inputs. The limit is missed because the dot product itself happens to be tiny there, 0.2 % of its scale. ducc0 misses it too, with 4.4e-11 and 3.3e-11. Flips and centre are not the cause. The rounding is amplified by the edge correction of the image.

O71 now says "no exception for an old wheel miss". Proposed text: "Keep 1e-12 relative to the dot product. For a case declared before the run to have a dot below 1 % of the product of the norms, judge the mismatch divided by the product of the norms instead, limit 1e-13." 0.7.0's largest value there was 4e-14, except one case at accuracy 1e-7 with 8.3e-14. This changes a gate, so the coordinator must adopt it with a date.

### What can be written now

- The scalar control operator (O06 to O16).
- The direct sums and the gate harness (O60 to O79, O103 to O106).
- Option checks, array types, the C and Python interfaces, with the Q01 and Q02 text above.

Waiting: every fast path, image comparisons (Q03) and speed claims (Q04).


**O71, adopted by the coordinator on 28 December 2026, before any M4 code exists:** keep 1e-12 relative to the dot product. For a case declared before the run to have a dot product below 1 % of the product of the norms, judge the mismatch divided by the product of the norms instead, limit 1e-13. Reason: a tiny dot product, not the gridder, makes the old measure fail; ducc0 misses it too.

**Coordinator (2026-12-28), order of work:** these parts can be written now: the scalar control operator (O06 to O16), the direct sums and the gate harness (O60 to O79, O103 to O106), and the option checks, array types and C and Python interfaces with the Q01 and Q02 text. The first speed test is the prediction inner loop alone, on one core, with realistic sorted coordinates and real tile loading, on nash; then the same for gridding; before any planner, FFT or interface work for speed. Q03 and Q04 numbers come from glacier and nash before the first image and the first timing.

### What shows first whether it can be faster

Test one thing before any planner, FFT or interface is written: **the inner loop of the prediction**, which reads grid cells for one visibility. Use one core, realistic sorted coordinates and real tile loading. Then test the same loop for gridding.

The reason, measured in this container on one core, 1024 by 1024 pixels:

| Case | Gridding, per visibility | Prediction, per visibility |
|---|---|---|
| f32, accuracy 1e-4 | 607 ns | 1,113 ns |
| f64, accuracy 1e-6 | 1,447 ns | 2,393 ns |

0.7.0 does 0.31 to 0.56 G cell updates a second in f32. A simple loop of mine reaches 4.6 to 5.0 G on data that is already in the fastest cache. That loop leaves out tile loading, sorting, kernel evaluation and cache misses, so it is a ceiling and not a forecast. It passes the test in O100 to go on. If the loop with real tile loading does not reach twice 0.7.0's rate on nash, a much faster gridder is unlikely. This container is not nash, so make no speed claim from these numbers.

### Smaller

- Replay O103 on Linux too. The digests hold for one platform only.
- Save the outputs of `interface.py` and `rounded.py` on the branch. They are only in the spec's tables.
