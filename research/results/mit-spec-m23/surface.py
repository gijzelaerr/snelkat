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
    import snel
    import numpy as np
    from snel.formats import sky as s
    print("versions", sys.version.split()[0], getattr(snel, "__version__", "?"), np.__version__)
    try:
        import Tigger
        print("Tigger available")
    except BaseException as e:
        print("Tigger", type(e).__name__, str(e))
    print("exports", [n for n in dir(s) if not n.startswith("_")])
    print("constants", s.DEFAULT_FORMAT, s.ANGLE_UNITS, s.MAX_SPI_TERMS, s.CLUSTERCAT_DTYPE)
    p = s.Source("A", 1., -.2, 3.)
    print("point", p, [k for k in dir(p) if not k.startswith("_")])
    for f in (s.dumps_ascii, s.dumps_wsclean, s.dumps_html):
        show(f.__name__, f, [p])
    show("model", s.loads_html, s.dumps_html([p]))
    show("table", s.components, [p], (0., 0.))
    show("summary", s.summary, [p])
    show("cat", s.clustercat_from_sources, [p], (0., 0.))
    show("dico", s.dicomodel_summary, {})
    print("format", ascii(s.WSCLEAN_FORMAT), "readers", list(s.READERS))
    print("globals", sorted(s.DICOMODEL_GLOBALS))
    for name in ("Source Model load loads load_any save_any load_bbs loads_bbs "
                 "load_html loads_html load_wsclean loads_wsclean dumps_ascii dumps_html "
                 "dumps_wsclean components direction_cosines summary kind_of parse_line "
                 "parse_format clustercat_from_sources read_clustercat write_clustercat "
                 "load_dicomodel dicomodel_summary restricted_load").split():
        f = getattr(s, name)
        show(name, f)
        show(name + "+", f, *([None] * 20))
    show("flux", p.flux)
    show("mutate", setattr, p, "name", "T")
    m = show("M", s.Model, [p])
    show("Mset", setattr, m, "name", "T")
    show("html opts", s.dumps_html, [], name="abc", ra0=1., dec0=2., freq0=3.)
    show("html model", s.dumps_html, m)

    import dataclasses
    print("kinds",[(x.__name__,dataclasses.is_dataclass(x)) for x in (s.Source,s.Model)])
    print("globals-type",type(s.DICOMODEL_GLOBALS).__name__,type(s.CLUSTERCAT_DTYPE).__name__)
    p2=s.Source("T",1.,-.2,3.)
    print("equal",p2==p, p.errors is p2.errors,p.extra is p2.extra,m.attributes is s.Model([]).attributes)
    print("all",s.Source(*range(15)),s.Model(*range(6)))
    print("types",type(s.loads("")).__name__,type(s.loads_bbs("")).__name__,type(s.loads_wsclean(s.WSCLEAN_FORMAT)).__name__)
    print("cast",s.Source("G",0,0,1,emaj=-3).gaussian)
    print("dtype",s.direction_cosines(np.array([1],dtype="f4"),np.array([2],dtype="f4"),0.,0.)[0].dtype)
    print("sum",s.summary([s.Source("",0.,0.,float(x)) for x in [1.e20]+[1.]*14+[-1.e20]]))
    for f in (s.dumps_html,s.dumps_wsclean,s.dumps_ascii,s.summary):
        show(f.__name__+"-iter",lambda:len(f(iter([p,p2]))))


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> versions 3.12.12 0.7.0 2.5.5
#> Tigger ModuleNotFoundError No module named 'Tigger'
#> exports ['ANGLE_UNITS', 'CLUSTERCAT_DTYPE', 'DEFAULT_FORMAT', 'DICOMODEL_GLOBALS', 'MAX_SPI_TERMS', 'Model', 'Path', 'READERS', 'RestrictedUnpickler', 'Source', 'WSCLEAN_FORMAT', 'ast', 'clustercat_from_sources', 'components', 'dataclass', 'dicomodel_summary', 'direction_cosines', 'dumps_ascii', 'dumps_html', 'dumps_wsclean', 'field', 'html', 'kind_of', 'load', 'load_any', 'load_bbs', 'load_dicomodel', 'load_html', 'load_wsclean', 'loads', 'loads_bbs', 'loads_html', 'loads_wsclean', 'math', 'np', 'parse_format', 'parse_line', 'pickle', 're', 'read_clustercat', 'restricted_load', 'save_any', 'summary', 'write_clustercat']
#> constants name ra_h ra_m ra_s dec_d dec_m dec_s i q u v spi rm emaj_s emin_s pa_d freq0 {'rad': 1.0, 'd': 0.017453292519943295, 'm': 0.0002908882086657216, 's': 4.84813681109536e-06} 9 [('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')]
#> point Source(name='A', ra=1.0, dec=-0.2, i=3.0, q=0.0, u=0.0, v=0.0, freq0=None, spi=(), emaj=0.0, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True) ['dec', 'emaj', 'emin', 'errors', 'extra', 'flux', 'freq0', 'gaussian', 'i', 'log_si', 'name', 'pa', 'q', 'ra', 'spi', 'u', 'v']
#> dumps_ascii '#format: name ra_rad dec_rad i q u v freq0 emaj_rad emin_rad pa_rad\nA 1.0 -0.2 3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0\n'
#> dumps_wsclean 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\nA,POINT,03:49:10.9870831398,-11.27.32.961249419,3.0,[],true,0.0,,,\n'
#> dumps_html '<HTML><BODY mdltype=SkyModel>\n<H1>Source list</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<TR mdltype=Source ><TD mdltype=str mdlval="\'A\'"><A>name:A</A> </TD> <TD mdltype=Position ><A mdltype=float mdlval="1.0"><A>ra:1.0</A> </A> <A mdltype=float mdlval="-0.2"><A>dec:-0.2</A> </A> </TD> <TD mdltype=Polarization ><A mdltype=float mdlval="3.0"><A>I:3.0</A> </A> <A mdltype=float mdlval="0.0"><A>Q:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>U:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>V:0.0</A> </A> </TD> </TR>\n\n</TABLE>\n<H1>Plot styles</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<A mdltype=dict mdlattr="plotstyles" ></A> </TABLE>\n\n<H1>Other properties</H1>\n</BODY></HTML>\n'
#> model Model(sources=[Source(name='A', ra=1.0, dec=-0.2, i=3.0, q=0.0, u=0.0, v=0.0, freq0=None, spi=(), emaj=0.0, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True)], freq0=None, ra0=None, dec0=None, name=None, attributes={})
#> table {'lm': array([[ 0.82469759, -0.19866933]]), 'kind': array([0], dtype=uint8), 'flux': array([3.]), 'coeffs': array([[0.]]), 'log_poly': array([ True]), 'ref_freq': array([1.]), 'gauss_shape': array([[0., 0., 0.]])}
#> summary {'components': 1, 'gaussians': 0, 'polarised': 0, 'reference_frequencies_hz': [], 'max_spectral_terms': 0, 'total_flux_jy_at_freq0': 3.0, 'brightest': 'A'}
#> cat array([(b'A', 1., -0.2, 3., 0, 0.82469759, -0.19866933)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> dico {'type': None, 'ref_freq': None, 'model_shape': [], 'components': 0, 'keys': []}
#> format 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation' readers ['.lsm.html', '.html', '.skymodel', '.bbs', '.wsclean']
#> globals [('collections', 'OrderedDict'), ('numpy', 'dtype'), ('numpy', 'ndarray'), ('numpy._core.multiarray', '_reconstruct'), ('numpy._core.multiarray', 'scalar'), ('numpy.core.multiarray', '_reconstruct'), ('numpy.core.multiarray', 'scalar')]
#> Source TypeError "Source.__init__() missing 4 required positional arguments: 'name', 'ra', 'dec', and 'i'"
#> Source+ TypeError 'Source.__init__() takes from 5 to 16 positional arguments but 21 were given'
#> Model TypeError "Model.__init__() missing 1 required positional argument: 'sources'"
#> Model+ TypeError 'Model.__init__() takes from 2 to 7 positional arguments but 21 were given'
#> load TypeError "load() missing 1 required positional argument: 'path'"
#> load+ TypeError 'load() takes from 1 to 2 positional arguments but 20 were given'
#> loads TypeError "loads() missing 1 required positional argument: 'text'"
#> loads+ TypeError 'loads() takes from 1 to 2 positional arguments but 20 were given'
#> load_any TypeError "load_any() missing 1 required positional argument: 'path'"
#> load_any+ TypeError 'load_any() takes 1 positional argument but 20 were given'
#> save_any TypeError "save_any() missing 2 required positional arguments: 'sources' and 'path'"
#> save_any+ TypeError 'save_any() takes from 2 to 3 positional arguments but 20 were given'
#> load_bbs TypeError "load_bbs() missing 1 required positional argument: 'path'"
#> load_bbs+ TypeError 'load_bbs() takes 1 positional argument but 20 were given'
#> loads_bbs TypeError "loads_bbs() missing 1 required positional argument: 'text'"
#> loads_bbs+ TypeError 'loads_bbs() takes 1 positional argument but 20 were given'
#> load_html TypeError "load_html() missing 1 required positional argument: 'path'"
#> load_html+ TypeError 'load_html() takes 1 positional argument but 20 were given'
#> loads_html TypeError "loads_html() missing 1 required positional argument: 'text'"
#> loads_html+ TypeError 'loads_html() takes 1 positional argument but 20 were given'
#> load_wsclean TypeError "load_wsclean() missing 1 required positional argument: 'path'"
#> load_wsclean+ TypeError 'load_wsclean() takes 1 positional argument but 20 were given'
#> loads_wsclean TypeError "loads_wsclean() missing 1 required positional argument: 'text'"
#> loads_wsclean+ TypeError 'loads_wsclean() takes 1 positional argument but 20 were given'
#> dumps_ascii TypeError "dumps_ascii() missing 1 required positional argument: 'sources'"
#> dumps_ascii+ TypeError 'dumps_ascii() takes 1 positional argument but 20 were given'
#> dumps_html TypeError "dumps_html() missing 1 required positional argument: 'sources'"
#> dumps_html+ TypeError 'dumps_html() takes from 1 to 5 positional arguments but 20 were given'
#> dumps_wsclean TypeError "dumps_wsclean() missing 1 required positional argument: 'sources'"
#> dumps_wsclean+ TypeError 'dumps_wsclean() takes from 1 to 2 positional arguments but 20 were given'
#> components TypeError "components() missing 2 required positional arguments: 'sources' and 'phase_centre'"
#> components+ TypeError 'components() takes 2 positional arguments but 20 were given'
#> direction_cosines TypeError "direction_cosines() missing 4 required positional arguments: 'ra', 'dec', 'ra0', and 'dec0'"
#> direction_cosines+ TypeError 'direction_cosines() takes 4 positional arguments but 20 were given'
#> summary TypeError "summary() missing 1 required positional argument: 'sources'"
#> summary+ TypeError 'summary() takes 1 positional argument but 20 were given'
#> kind_of TypeError "kind_of() missing 1 required positional argument: 'path'"
#> kind_of+ TypeError 'kind_of() takes 1 positional argument but 20 were given'
#> parse_line TypeError "parse_line() missing 2 required positional arguments: 'line' and 'columns'"
#> parse_line+ TypeError 'parse_line() takes from 2 to 3 positional arguments but 20 were given'
#> parse_format TypeError "parse_format() missing 1 required positional argument: 'line'"
#> parse_format+ TypeError 'parse_format() takes 1 positional argument but 20 were given'
#> clustercat_from_sources TypeError "clustercat_from_sources() missing 2 required positional arguments: 'sources' and 'phase_centre'"
#> clustercat_from_sources+ TypeError 'clustercat_from_sources() takes from 2 to 3 positional arguments but 20 were given'
#> read_clustercat TypeError "read_clustercat() missing 1 required positional argument: 'path'"
#> read_clustercat+ TypeError 'read_clustercat() takes 1 positional argument but 20 were given'
#> write_clustercat TypeError "write_clustercat() missing 2 required positional arguments: 'path' and 'records'"
#> write_clustercat+ TypeError 'write_clustercat() takes 2 positional arguments but 20 were given'
#> load_dicomodel TypeError "load_dicomodel() missing 1 required positional argument: 'path'"
#> load_dicomodel+ TypeError 'load_dicomodel() takes 1 positional argument but 20 were given'
#> dicomodel_summary TypeError "dicomodel_summary() missing 1 required positional argument: 'd'"
#> dicomodel_summary+ TypeError 'dicomodel_summary() takes 1 positional argument but 20 were given'
#> restricted_load TypeError "restricted_load() missing 1 required positional argument: 'stream'"
#> restricted_load+ TypeError 'restricted_load() takes 1 positional argument but 20 were given'
#> flux TypeError "Source.flux() missing 1 required positional argument: 'frequency'"
#> mutate None
#> M Model(sources=[Source(name='T', ra=1.0, dec=-0.2, i=3.0, q=0.0, u=0.0, v=0.0, freq0=None, spi=(), emaj=0.0, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True)], freq0=None, ra0=None, dec0=None, name=None, attributes={})
#> Mset None
#> html opts '<HTML><BODY mdltype=SkyModel>\n<TITLE mdltype=str mdlattr="name" mdlval="\'abc\'"><A>Sky model: abc</A> </TITLE> \n<H1>Source list</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n</TABLE>\n<H1>Plot styles</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<A mdltype=dict mdlattr="plotstyles" ></A> </TABLE>\n\n<H1>Other properties</H1>\n<P><A mdltype=float mdlattr="freq0" mdlval="3.0"><A>Reference frequency, Hz: 3.0</A> </A> </P>\n<P><A mdltype=float mdlattr="ra0" mdlval="1.0"><A>Field centre ra: 1.0</A> </A> <A mdltype=float mdlattr="dec0" mdlval="2.0"><A>dec: 2.0</A> </A> </P>\n</BODY></HTML>\n'
#> html model TypeError "'Model' object is not iterable"
#> kinds [('Source', True), ('Model', True)]
#> globals-type set VoidDType
#> equal True False False False
#> all Source(name=0, ra=1, dec=2, i=3, q=4, u=5, v=6, freq0=7, spi=8, emaj=9, emin=10, pa=11, errors=12, extra=13, log_si=14) Model(sources=0, freq0=1, ra0=2, dec0=3, name=4, attributes=5)
#> types list list list
#> cast True
#> dtype float64
#> sum {'components': 16, 'gaussians': 0, 'polarised': 0, 'reference_frequencies_hz': [], 'max_spectral_terms': 0, 'total_flux_jy_at_freq0': 0.0, 'brightest': ''}
#> dumps_html-iter 1135
#> dumps_wsclean-iter 117
#> dumps_ascii-iter 68
#> summary-iter TypeError "object of type 'list_iterator' has no len()"
