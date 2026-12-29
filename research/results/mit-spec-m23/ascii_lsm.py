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


    def compact(srcs):
        return [(a.name, a.ra, a.dec, a.i, {k:v for k,v in vars(a).items()
                 if k not in ("name","ra","dec","i") and v != getattr(s.Source("",0,0,0),k)})
                for a in srcs]


    fmt = "name ra_d dec_d i"
    h = "#format: " + fmt
    for a in ("", "foo", fmt, h, "  #FORMAT: Name Ra_D DEC_d I", "# format: "+fmt,
              "format: "+fmt, "#format:"+fmt,"#format: name name ra dec i", "#format: ra_d dec_d i",
              "name ra dec i","name ra_d dec_d","name ra_rad dec_rad i spi", "name ra_d dec_d i tags..."):
        show("hdr:"+a, s.parse_format, a)


    def read(text,*args,**kw):
        return compact(s.loads(text,*args,**kw))


    row = "X 1 2 3"
    for n,t in enumerate(("", "#hello", "   "+h+"\n X 1 2 3 ", "# hello\n\n"+h+"\n"+row,
                            row+"\n"+h, h+"\n"+row+" # hi", h+"\n"+row+" extra", h+"\nX 1 2",
                            h+"\n"+row+"\n#format: name dec_d ra_d i\n"+row, "\ufeff"+h+"\n"+row,
                            "# FORMAT: "+fmt+"\n"+row, "#FORMAT: Name RA_d DEC_d I\n"+row,
                            h+"\nX 1 2 bad", h+"\nX 1 2 3\nX 4 5 6", "X 1 0 0 -2 0 0 3",
                            "X 1 0 0 -2 0 0 3 1 2 3 .4 8 12 3 90 55", h+"\n #foo\n\n"+row)):
        show("file"+str(n), read, t)
    show("manual", read, row, fmt)
    show("override", read, h+"\n"+row,"name dec_d ra_d i")
    show("format", read, row, format=fmt)
    show("fmt", read, row, fmt=fmt)
    show("dict", read, row, dict(zip(fmt.split(),range(4))))
    cols = dict(zip(fmt.split(),range(4)))
    for r in ("", "#abc", row+" 0","X 1 2",row):
        show("line:"+r, s.parse_line, r, cols, 8)
    show("lineno", s.parse_line, row, cols, lineno=5)
    for n,(fields,data) in enumerate([
        ("ra_d dec_d i","1 2 3"), ("name ra dec i",row),("name ra_rad dec_rad i",row),
        ("name ra_h dec_d i",row),("name ra_m dec_m i",row),("name ra_d ra_m ra_s dec_d dec_m dec_s i","X -2 30 10 -0 30 10 3"),
        ("name ra_h ra_m ra_s dec_d dec_m dec_s i","X -2 30 10 -0 30 10 3"),
        ("name ra_rad ra_d ra_h dec_rad dec_d i","X .1 10 20 .2 15 2"),
        ("name ra_d dec_d i","X 400 -110 -1"),(fmt,"X nan inf -inf"),(fmt,"X 2 3 nan"),
        (fmt+" q u v rm foo tag i_err foo_err ra_err dec_err emaj_s_err pa_err spi2_err",
         row+" 1 2 3 4 ZZ kk -3 -2 .2 .4 1 5 .1"),
        (fmt+" emaj emin pa",row+" 1 2 3"),(fmt+" emaj_d emin_m pa_s",row+" 1 2 3"),
        (fmt+" emaj_rad emaj_s emaj_d pa_rad pa_d",row+" 1 2 3 4 5"),
        (fmt+" spi2 spi4 spi9 spi10 freq0",row+" 2 4 9 10 123"),
        (fmt+" spi spi1 spi3 spi4 spi10 freq0",row+" 1 2 3 4 10 123"),
        (fmt+" spi",row+" 0"),(fmt+" spi",row+" -1"),(fmt+" spi freq0",row+" 1 0"),
        (fmt+" freq0",row+" 0"),(fmt+" emaj_s",row+" -2"), (fmt+" q",row+" nan"),
        (fmt+" pa_rad",row+" nan"), (fmt+" freq0",row+" nan"), (fmt+" spi freq0",row+" nan 1"),
        (fmt+" tags...",row+" a b c"),(fmt+" i_err",row+" -"),(fmt+" q",row+" -"),
        ("name ra_d dec_d", "X 1 2"), ("name i", "X 1"),(fmt+" Foo",row+" abc"),
        (fmt+" ra_d_err emaj_err emin_err spi_err rm_err",row+" .1 .2 .3 .4 .5"),
        (fmt+" q u v",row), (fmt+" #foo",row+" 6"),
    ]):
        show("cols"+str(n), read, "#format: "+fields+"\n"+data)
    for f in ("  #format: name i", "name... i... x.y a.. c....", "name,ra_d,dec_d,i", "#format:"):
        show("more",s.parse_format,f)
    for key in ("freq0","default_freq0","ref_freq"):
        show(key,read,h+"\n"+row, **{key:12})
    for n,t in enumerate(["\n"+h+"\n"+row,"#foo\n"+h+"\n"+row, "#format: name ra_d dec_d I\n"+row,
                          "#format: name ra_d dec_rad ra_rad i\nX 1 2 3 4", "#format: name ra_h dec i\n"+row,
                          "#format: name ra_h dec_d dec_s i\nX -1 -1 -10 1",h+" freq0 spi\n"+row+" 0 1",
                          h+" pa_m pa_d emaj_s emaj_m emaj_d\n"+row+" 10 20 2 4 6", h+" ra_x dec_x emaj_h pa_x log_si\n"+row+" 1 2 3 4 false",
                          h+" tags...\n"+row, h+" name\nX 1 2 3 X", "#format: name ra_d dec_d i\nx 1 2 3#hi"]):
        show("plus"+str(n),read,t,12.)
    for n in ("", "#a", "a#b", "a,b","a\tc","é","A'B"):
        show("name"+ascii(n),s.dumps_ascii,[s.Source(n,1,2,3)])
    x = s.Source("X",1,2,3,spi=(.5,2.,0.),log_si=False, errors={"i":.1},extra={"foo":"T"})
    show("loss",s.dumps_ascii,[x,s.Source("a",0,0,3)])
    show("long",s.dumps_ascii,[s.Source("Y",1,2,3,spi=tuple(range(11)))])
    show("ws-long",s.dumps_wsclean,[x,s.Source("a",0,0,3)],100)
    show("ws-false",s.dumps_wsclean,[x,s.Source("a",0,0,3)],False)


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> hdr: ValueError 'empty lsm format line'
#> hdr:foo {'foo': 0}
#> hdr:name ra_d dec_d i {'name': 0, 'ra_d': 1, 'dec_d': 2, 'i': 3}
#> hdr:#format: name ra_d dec_d i {'name': 0, 'ra_d': 1, 'dec_d': 2, 'i': 3}
#> hdr:  #FORMAT: Name Ra_D DEC_d I {'#FORMAT:': 0, 'Name': 1, 'Ra_D': 2, 'DEC_d': 3, 'I': 4}
#> hdr:# format: name ra_d dec_d i {'#': 0, 'format:': 1, 'name': 2, 'ra_d': 3, 'dec_d': 4, 'i': 5}
#> hdr:format: name ra_d dec_d i {'format:': 0, 'name': 1, 'ra_d': 2, 'dec_d': 3, 'i': 4}
#> hdr:#format:name ra_d dec_d i {'name': 0, 'ra_d': 1, 'dec_d': 2, 'i': 3}
#> hdr:#format: name name ra dec i ValueError "duplicate lsm column 'name'"
#> hdr:#format: ra_d dec_d i {'ra_d': 0, 'dec_d': 1, 'i': 2}
#> hdr:name ra dec i {'name': 0, 'ra': 1, 'dec': 2, 'i': 3}
#> hdr:name ra_d dec_d {'name': 0, 'ra_d': 1, 'dec_d': 2}
#> hdr:name ra_rad dec_rad i spi {'name': 0, 'ra_rad': 1, 'dec_rad': 2, 'i': 3, 'spi': 4}
#> hdr:name ra_d dec_d i tags... {'name': 0, 'ra_d': 1, 'dec_d': 2, 'i': 3, 'tags': 4}
#> file0 []
#> file1 []
#> file2 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> file3 ValueError 'lsm line 4: lsm line has 4 fields, format needs more'
#> file4 ValueError 'lsm line 1: lsm line has 4 fields, format needs more'
#> file5 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> file6 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> file7 ValueError 'lsm line 2: lsm line has 3 fields, format needs more'
#> file8 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {}), ('X', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> file9 ValueError 'lsm line 1: lsm line has 5 fields, format needs more'
#> file10 ValueError 'lsm line 2: lsm line has 4 fields, format needs more'
#> file11 ValueError 'lsm line 2: lsm line has 4 fields, format needs more'
#> file12 ValueError "lsm line 2: could not convert string to float: 'bad'"
#> file13 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {}), ('X', 0.06981317007977318, 0.08726646259971647, 6.0, {})]
#> file14 ValueError 'lsm line 1: lsm line has 8 fields, format needs more'
#> file15 [('X', 0.2617993877991494, -0.03490658503988659, 3.0, {'q': 1.0, 'u': 2.0, 'v': 3.0, 'freq0': 55.0, 'spi': (0.4,), 'emaj': 5.817764173314432e-05, 'emin': 1.454441043328608e-05, 'pa': 1.5707963267948966, 'extra': {'rm': '8'}})]
#> file16 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> manual ValueError 'lsm line 1: lsm line has 4 fields, format needs more'
#> override [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 'name dec_d ra_d i'})]
#> format TypeError "loads() got an unexpected keyword argument 'format'"
#> fmt TypeError "loads() got an unexpected keyword argument 'fmt'"
#> dict ValueError 'lsm line 1: lsm line has 4 fields, format needs more'
#> line: ValueError 'lsm line has 0 fields, format needs more'
#> line:#abc ValueError 'lsm line has 1 fields, format needs more'
#> line:X 1 2 3 0 Source(name='X', ra=0.017453292519943295, dec=0.03490658503988659, i=3.0, q=0.0, u=0.0, v=0.0, freq0=8, spi=(), emaj=0.0, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True)
#> line:X 1 2 ValueError 'lsm line has 3 fields, format needs more'
#> line:X 1 2 3 Source(name='X', ra=0.017453292519943295, dec=0.03490658503988659, i=3.0, q=0.0, u=0.0, v=0.0, freq0=8, spi=(), emaj=0.0, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True)
#> lineno TypeError "parse_line() got an unexpected keyword argument 'lineno'"
#> cols0 [('', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> cols1 ValueError 'lsm line 2: lsm format lacks an RA column (ra_h, ra_d or ra_rad)'
#> cols2 [('X', 1.0, 2.0, 3.0, {})]
#> cols3 [('X', 0.2617993877991494, 0.03490658503988659, 3.0, {})]
#> cols4 ValueError 'lsm line 2: lsm format lacks an RA column (ra_h, ra_d or ra_rad)'
#> cols5 [('X', -0.03490658503988659, -0.0087751276280826, 3.0, {})]
#> cols6 [('X', -0.39197186117705984, -0.0087751276280826, 3.0, {})]
#> cols7 [('X', 5.235987755982989, 0.2617993877991494, 2.0, {})]
#> cols8 [('X', 6.981317007977318, -1.9198621771937625, -1.0, {})]
#> cols9 [('X', nan, inf, -inf, {})]
#> cols10 [('X', 0.03490658503988659, 0.05235987755982989, nan, {})]
#> cols11 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'q': 1.0, 'u': 2.0, 'v': 3.0, 'errors': {'i': -3.0, 'foo': -2.0, 'ra': 0.2, 'dec': 0.4, 'emaj_s': 1.0, 'pa': 5.0, 'spi2': 0.1}, 'extra': {'rm': '4', 'foo': 'ZZ', 'tag': 'kk'}})]
#> cols12 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'extra': {'emaj': '1', 'emin': '2', 'pa': '3'}})]
#> cols13 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'emaj': 0.017453292519943295, 'emin': 0.0005817764173314432, 'pa': 1.454441043328608e-05})]
#> cols14 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'emaj': 1.0, 'pa': 4.0})]
#> cols15 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 123.0, 'spi': (0.0, 2.0, 0.0, 4.0, 0.0, 0.0, 0.0, 0.0, 9.0), 'extra': {'spi10': '10'}})]
#> cols16 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 123.0, 'spi': (1.0, 0.0, 3.0, 4.0), 'extra': {'spi1': '2', 'spi10': '10'}})]
#> cols17 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> cols18 ValueError "lsm line 2: source 'X' has a spectral index but no freq0"
#> cols19 ValueError "lsm line 2: lsm: source 'X' has a spectral index and freq0 0.0; the reference frequency must be positive and finite"
#> cols20 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 0.0})]
#> cols21 ValueError "lsm line 2: lsm: source 'X' has emaj -9.69627362219072e-06; a Gaussian axis (FWHM) must be finite and not negative"
#> cols22 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'q': nan})]
#> cols23 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'pa': nan})]
#> cols24 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': nan})]
#> cols25 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 1.0, 'spi': (nan,)})]
#> cols26 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'extra': {'tags': 'a'}})]
#> cols27 ValueError "lsm line 2: could not convert string to float: '-'"
#> cols28 ValueError "lsm line 2: could not convert string to float: '-'"
#> cols29 ValueError 'lsm line 2: lsm format lacks the flux column i'
#> cols30 ValueError 'lsm line 2: lsm format lacks an RA column (ra_h, ra_d or ra_rad)'
#> cols31 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'extra': {'Foo': 'abc'}})]
#> cols32 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'errors': {'ra_d': 0.1, 'emaj': 0.2, 'emin': 0.3, 'spi': 0.4, 'rm': 0.5}})]
#> cols33 ValueError 'lsm line 2: lsm line has 4 fields, format needs more'
#> cols34 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'extra': {'#foo': '6'}})]
#> more {'#format:': 0, 'name': 1, 'i': 2}
#> more {'name': 0, 'i': 1, 'x.y': 2, 'a..': 3, 'c.': 4}
#> more {'name,ra_d,dec_d,i': 0}
#> more ValueError 'empty lsm format line'
#> freq0 TypeError "loads() got an unexpected keyword argument 'freq0'"
#> default_freq0 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 12})]
#> ref_freq TypeError "loads() got an unexpected keyword argument 'ref_freq'"
#> plus0 ValueError 'lsm line 3: lsm line has 4 fields, format needs more'
#> plus1 ValueError 'lsm line 3: lsm line has 4 fields, format needs more'
#> plus2 ValueError 'lsm line 2: lsm format lacks the flux column i'
#> plus3 [('X', 0.017453292519943295, 2.0, 4.0, {'freq0': 12.0})]
#> plus4 ValueError 'lsm line 2: lsm format lacks a Dec column (dec_d or dec_rad)'
#> plus5 [('X', -0.2617993877991494, -0.01740481115183234, 1.0, {'freq0': 12.0})]
#> plus6 ValueError "lsm line 2: lsm: source 'X' has a spectral index and freq0 0.0; the reference frequency must be positive and finite"
#> plus7 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 12.0, 'emaj': 0.10471975511965978, 'pa': 0.3490658503988659})]
#> plus8 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 12.0, 'extra': {'ra_x': '1', 'dec_x': '2', 'emaj_h': '3', 'pa_x': '4', 'log_si': 'false'}})]
#> plus9 ValueError 'lsm line 2: lsm line has 4 fields, format needs more'
#> plus10 ValueError "duplicate lsm column 'name'"
#> plus11 ValueError "lsm line 2: could not convert string to float: '3#hi'"
#> name'' ValueError "source name '' cannot be written as Tigger ASCII"
#> name'#a' '#format: name ra_rad dec_rad i q u v freq0 emaj_rad emin_rad pa_rad\n#a 1.0 2.0 3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0\n'
#> name'a#b' '#format: name ra_rad dec_rad i q u v freq0 emaj_rad emin_rad pa_rad\na#b 1.0 2.0 3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0\n'
#> name'a,b' '#format: name ra_rad dec_rad i q u v freq0 emaj_rad emin_rad pa_rad\na,b 1.0 2.0 3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0\n'
#> name'a\tc' '#format: name ra_rad dec_rad i q u v freq0 emaj_rad emin_rad pa_rad\na\tc 1.0 2.0 3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0\n'
#> name'\xe9' '#format: name ra_rad dec_rad i q u v freq0 emaj_rad emin_rad pa_rad\n\xe9 1.0 2.0 3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0\n'
#> name"A'B" "#format: name ra_rad dec_rad i q u v freq0 emaj_rad emin_rad pa_rad\nA'B 1.0 2.0 3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0\n"
#> loss '#format: name ra_rad dec_rad i q u v spi spi2 spi3 freq0 emaj_rad emin_rad pa_rad\nX 1.0 2.0 3.0 0.0 0.0 0.0 0.5 2.0 0.0 0.0 0.0 0.0 0.0\na 0.0 0.0 3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0\n'
#> long '#format: name ra_rad dec_rad i q u v spi spi2 spi3 spi4 spi5 spi6 spi7 spi8 spi9 spi10 spi11 freq0 emaj_rad emin_rad pa_rad\nY 1.0 2.0 3.0 0.0 0.0 0.0 0.0 1.0 2.0 3.0 4.0 5.0 6.0 7.0 8.0 9.0 10.0 0.0 0.0 0.0 0.0\n'
#> ws-long 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\nX,POINT,03:49:10.9870831398,+114.35.29.612494193,3.0,[0.5,2.0,0.0],false,0.0,,,\na,POINT,00:00:00.0000000000,+00.00.00.000000000,3.0,[0.0,0.0,0.0],true,0.0,,,\n'
#> ws-false 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\nX,POINT,03:49:10.9870831398,+114.35.29.612494193,3.0,[0.5,2.0,0.0],false,0.0,,,\na,POINT,00:00:00.0000000000,+00.00.00.000000000,3.0,[],true,0.0,,,\n'
