import sys, numpy as np
sys.path.insert(0, "tests")
from test_cal_pol import _loaded, _array, _polarised_model
from snel import cal_pol
nant, ntime = 4, 1
a1, a2, t = _array(nant, ntime)
tb = np.zeros(len(a1), np.int64)
rng = np.random.default_rng(771)
for nchan in (4096, 32768):
    freq = 856e6 + 856e6 * (np.arange(nchan) + 0.5) / nchan
    nu0 = freq.mean()
    model = _polarised_model(len(a1), nchan, np.zeros(len(a1)))
    taus = rng.uniform(-20, 20, 30)
    row = []
    for frac in (0.75, 0.8, 0.82, 0.84, 0.86, 0.88, 0.9, 0.95):
        skip = np.zeros(nchan, bool)
        n = int(round(frac * nchan)); s0 = (nchan - n) // 2
        skip[s0:s0 + n] = True
        worst = 0.0; nflag = 0
        for tau in taus:
            kc = np.exp(2j * np.pi * tau * 1e-9 * (freq - nu0))
            d = model.copy(); d[..., 1] *= kc; d[..., 2] *= np.conj(kc)
            k = cal_pol.kcross_solve(_loaded(d, model, a1, a2, tb, freq, nant), skip=skip)
            if not k.ok[0]: nflag += 1; continue
            worst = max(worst, abs(k.delay_ns[0] - tau))
        row.append(f"{frac*100:.0f}%: {worst:.3f} ns ({nflag} flagged)")
    print(nchan, " | ".join(row), flush=True)
