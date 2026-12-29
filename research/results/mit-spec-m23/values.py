# SPDX-License-Identifier: MIT
"""M23 public I/O probe. Run from the export root, isolated, warnings off."""
import sys
sys.stdout.reconfigure(errors="backslashreplace")


def show(label, fn, *args, **kwargs):
    try:
        v = fn(*args, **kwargs)
        print(label, ascii(v))
        return v
    except BaseException as e:
        print(label, type(e).__name__, ascii(str(e)))


def probe():
    from snel.formats import sky as s
    import numpy as np
    np.set_printoptions(precision=17)
    cases = [s.Source("first", 1., .3, -7., v=1., freq0=2., spi=(2.,.5), emin=.2, pa=.7),
             s.Source("tie", 1.2, .35, -7., freq0=4., spi=(.1,.25,.5), log_si=False),
             s.Source("null", 1., .3, -9., freq0=0., emaj=-.5, pa=.4),
             s.Source("plain", 1, 0, -12, pa=.9, log_si=False),
             s.Source("none", 1., .3, 1., spi=(1.,)),
             s.Source("zero", 1., .3, 2., freq0=0., spi=(2.,)),
             s.Source("neg", 1., .3, 3., freq0=-1., spi=(.5,)),
             s.Source("ten", 1., .3, 4., spi=tuple(range(10)), freq0=10.)]
    for x in cases:
        print(x.name, x.gaussian)
        show("scalar", lambda: (x.flux(4.),type(x.flux(4.)).__name__))
        show("vector", x.flux, [0.,-1.,1.,2.,4.,8.])
    for label, group in [("empty", []), ("single",[cases[3]]), ("mixed", cases[:4]), ("raw",cases[4:])]:
        show(label, s.summary, group)
        t = show(label+"-table", s.components, group, (1.,.3))
        if t:
            print("arrays", [(k,v.dtype.str,v.shape) for k,v in t.items()])
    show("dir", s.direction_cosines, [1.1,1.2], [.31,.29], 1.,.3)
    show("broadcast", s.direction_cosines, [1.1,1.2], .31, 1.,.3)
    show("frequency", s.summary, cases[::-1]+cases[:1])
    show("zeros", s.components, [s.Source("N",0,0,1,spi=(0.,0.),freq0=0.)], (0,0))
    show("sep", s.summary, [s.Source("V",0,0,1,v=-1), s.Source("U",0,0,1,u=-1)])
    show("ref", s.components, [s.Source("S",0,0,2,freq0=x) for x in [0.,-2.,None,123.]], (0.,0.))


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> first True
#> scalar (np.float64(-35.603039631995934), 'float64')
#> vector array([                 nan,                  nan,   -2.225189976999746,
#>          -7.               ,  -35.603039631995934, -292.7751473253821  ])
#> tie False
#> scalar (np.float64(-7.0), 'float64')
#> vector array([-7.35     , -7.7109375, -7.1453125, -7.05     , -7.       ,
#>        -6.15     ])
#> null True
#> scalar (-9.0, 'float')
#> vector array([-9., -9., -9., -9., -9., -9.])
#> plain False
#> scalar (-12, 'int')
#> vector array([-12, -12, -12, -12, -12, -12])
#> none False
#> scalar TypeError "unsupported operand type(s) for /: 'float' and 'NoneType'"
#> vector TypeError "unsupported operand type(s) for /: 'float' and 'NoneType'"
#> zero False
#> scalar (np.float64(inf), 'float64')
#> vector array([nan, nan, inf, inf, inf, inf])
#> neg False
#> scalar (np.float64(nan), 'float64')
#> vector array([ 0.,  3., nan, nan, nan, nan])
#> ten False
#> scalar (np.float64(33.59478351298579), 'float64')
#> vector array([                    nan,                     nan,
#>                            inf, 7.2544835132274722e+293,
#>        3.3594783512985792e+001, 4.1353718294519455e+000])
#> empty {'components': 0, 'gaussians': 0, 'polarised': 0, 'reference_frequencies_hz': [], 'max_spectral_terms': 0, 'total_flux_jy_at_freq0': 0.0, 'brightest': None}
#> empty-table ValueError 'no sources'
#> single {'components': 1, 'gaussians': 0, 'polarised': 0, 'reference_frequencies_hz': [], 'max_spectral_terms': 0, 'total_flux_jy_at_freq0': -12.0, 'brightest': 'plain'}
#> single-table {'lm': array([[ 0.                 , -0.29552020666133955]]), 'kind': array([0], dtype=uint8), 'flux': array([-12.]), 'coeffs': array([[0.]]), 'log_poly': array([False]), 'ref_freq': array([1.]), 'gauss_shape': array([[0. , 0. , 0.9]])}
#> arrays [('lm', '<f8', (1, 2)), ('kind', '|u1', (1,)), ('flux', '<f8', (1,)), ('coeffs', '<f8', (1, 1)), ('log_poly', '|b1', (1,)), ('ref_freq', '<f8', (1,)), ('gauss_shape', '<f8', (1, 3))]
#> mixed {'components': 4, 'gaussians': 2, 'polarised': 1, 'reference_frequencies_hz': [2.0, 4.0], 'max_spectral_terms': 3, 'total_flux_jy_at_freq0': -35.0, 'brightest': 'first'}
#> mixed-table {'lm': array([[ 0.                 ,  0.                 ],
#>        [ 0.18662454822852992,  0.05551275938570915],
#>        [ 0.                 ,  0.                 ],
#>        [ 0.                 , -0.29552020666133955]]), 'kind': array([1, 0, 1, 0], dtype=uint8), 'flux': array([ -7.,  -7.,  -9., -12.]), 'coeffs': array([[2.  , 0.5 , 0.  ],
#>        [0.1 , 0.25, 0.5 ],
#>        [0.  , 0.  , 0.  ],
#>        [0.  , 0.  , 0.  ]]), 'log_poly': array([ True, False,  True, False]), 'ref_freq': array([2., 4., 1., 1.]), 'gauss_shape': array([[ 0. ,  0.2,  0.7],
#>        [ 0. ,  0. ,  0. ],
#>        [-0.5,  0. ,  0.4],
#>        [ 0. ,  0. ,  0.9]])}
#> arrays [('lm', '<f8', (4, 2)), ('kind', '|u1', (4,)), ('flux', '<f8', (4,)), ('coeffs', '<f8', (4, 3)), ('log_poly', '|b1', (4,)), ('ref_freq', '<f8', (4,)), ('gauss_shape', '<f8', (4, 3))]
#> raw {'components': 4, 'gaussians': 0, 'polarised': 0, 'reference_frequencies_hz': [-1.0, 10.0], 'max_spectral_terms': 10, 'total_flux_jy_at_freq0': 10.0, 'brightest': 'ten'}
#> raw-table {'lm': array([[0., 0.],
#>        [0., 0.],
#>        [0., 0.],
#>        [0., 0.]]), 'kind': array([0, 0, 0, 0], dtype=uint8), 'flux': array([1., 2., 3., 4.]), 'coeffs': array([[1. , 0. , 0. , 0. , 0. , 0. , 0. , 0. , 0. , 0. ],
#>        [2. , 0. , 0. , 0. , 0. , 0. , 0. , 0. , 0. , 0. ],
#>        [0.5, 0. , 0. , 0. , 0. , 0. , 0. , 0. , 0. , 0. ],
#>        [0. , 1. , 2. , 3. , 4. , 5. , 6. , 7. , 8. , 9. ]]), 'log_poly': array([ True,  True,  True,  True]), 'ref_freq': array([ 1.,  1., -1., 10.]), 'gauss_shape': array([[0., 0., 0.],
#>        [0., 0., 0.],
#>        [0., 0., 0.],
#>        [0., 0., 0.]])}
#> arrays [('lm', '<f8', (4, 2)), ('kind', '|u1', (4,)), ('flux', '<f8', (4,)), ('coeffs', '<f8', (4, 10)), ('log_poly', '|b1', (4,)), ('ref_freq', '<f8', (4,)), ('gauss_shape', '<f8', (4, 3))]
#> dir (array([0.09507471406916174, 0.19037366948657344]), array([ 0.01140583015100394, -0.00435507831328347]))
#> broadcast (array([0.09507471406916174, 0.1891994730228663 ]), array([0.01140583015100394, 0.01560977234608241]))
#> frequency {'components': 9, 'gaussians': 3, 'polarised': 2, 'reference_frequencies_hz': [-1.0, 2.0, 4.0, 10.0], 'max_spectral_terms': 10, 'total_flux_jy_at_freq0': -32.0, 'brightest': 'ten'}
#> zeros {'lm': array([[0., 0.]]), 'kind': array([0], dtype=uint8), 'flux': array([1.]), 'coeffs': array([[0., 0.]]), 'log_poly': array([ True]), 'ref_freq': array([1.]), 'gauss_shape': array([[0., 0., 0.]])}
#> sep {'components': 2, 'gaussians': 0, 'polarised': 2, 'reference_frequencies_hz': [], 'max_spectral_terms': 0, 'total_flux_jy_at_freq0': 2.0, 'brightest': 'V'}
#> ref {'lm': array([[0., 0.],
#>        [0., 0.],
#>        [0., 0.],
#>        [0., 0.]]), 'kind': array([0, 0, 0, 0], dtype=uint8), 'flux': array([2., 2., 2., 2.]), 'coeffs': array([[0.],
#>        [0.],
#>        [0.],
#>        [0.]]), 'log_poly': array([ True,  True,  True,  True]), 'ref_freq': array([  1.,  -2.,   1., 123.]), 'gauss_shape': array([[0., 0., 0.],
#>        [0., 0., 0.],
#>        [0., 0., 0.],
#>        [0., 0., 0.]])}
