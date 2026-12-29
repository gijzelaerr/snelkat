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


    import math
    import numpy as np
    from snel import lsm
    print("shim", [(x,getattr(lsm,x) is getattr(s,x)) for x in lsm.__all__])
    row="X 1 2 3"
    cols=s.parse_format("name ra_d dec_d i")
    show("line",s.parse_line,row,cols,default_freq0=5.)
    for n,txt in enumerate(["#format: name ra_d dec_d i\nX\t1\t2\t3", "#format: name ra_d dec_d i\nX 1 2 3",
                           "#format:name ra_d dec_d i\nX 1 2 3", "#format: name ra_rad dec_rad i\nX -0 -0 3",
                           "#format: name ra_h dec_d i\nX -0 -0 3",
                           "#format: name ra_h ra_s dec_d dec_s i\nX 1 60 1 60 3",
                           "#format: name ra_h ra_m dec_d dec_m i\nX 1 30 1 30 3",
                           "#format: name ra_h dec_d i freq0 spi\nX 0 0 1 0 1",
                           "#format: name ra_h dec_d i foo_err\nX 1 2 3 hi",
                           "#format: name ra_d dec_d i freq0 spi emaj_s\nX 0 0 1 0 1 -2",
                           "#format: name ra_d dec_d i\nX 1 2 3\n  Y 4 5 6\n\nbad",
                           "#format: name ra_d dec_d i q\nX 1 2 3 #foo",
                           "#format: name ra_d dec_d i spi freq0\nX 1 2 3 .2 123\nY 0 1 3 .2 0",
                           "#format: name ra_d dec_d i emaj_m emaj_s\nX 0 0 1 2 3",
                           "#format: name ra_d dec_d i dec_h ra_s\nX 1 2 3 4 5",
                           "#format: name ra_d dec_d i foo...bar foo...\nX 1 2 3 4 5",
                           "#format: name ra_d dec_d i spi\nX 1 2 3 1",
                           "#format: name ra_d dec_d i\n  # hi\nX 1 2 3",
                           "#format: name ra_d dec_d i spi\nX 1 2 3 0"]):
        show("asc"+str(n),lambda:compact(s.loads(txt,123.)))
    for n,fmt in enumerate(["#format: name name...","name...x other...","name ...",".name. a.b.c", "#format: name ra_d dec_d i foo... bar"]):
        show("fmt"+str(n),s.parse_format,fmt)
    for key in ["a b"," a","a ","\t","a\nb"]:
        show("ascname"+ascii(key),s.dumps_ascii,[s.Source(key,1,2,3)])
    for n,(ra,dec) in enumerate([("-0:1:2","-0.1.2"),("-0:0:0","-0.0.0"),("1.5:2:3","1.2.3"),
                                ("01:2.5:3","1.2.3"),("1:-2:3","1.-2.3"),("1:2:3","1.2.3.4.5"),
                                ("1:2:3:4","1.2.3"),("12:0:0","-0:30:0"),("3.4.5","-0.30.0"),
                                ("-1.0","-2"),("1:2:3","1:2:3"),("01:02:03","4:5:6"),
                                ("1:2:3","1.2.03e-1"),("1:2:3","1.2.03.00"),("1:2:3","-0.5"),
                                ("1:2:3","1.2.03deg"),("1:2:3","-1.2.3")]):
        t=f"Format=Name,Type,Ra,Dec,I\ns,POINT,{ra},{dec},1"
        for f in (s.loads_wsclean,s.loads_bbs):
            show(f.__name__+str(n),lambda:compact(f(t)))
    for n,(f,r) in enumerate([("SpectralIndex:2,SpectralIndex:0,SpectralIndex:3","4,3,5"),
                              ("SpectralIndex:A,SpectralIndex:11,SpectralIndex:-1","1,2,3"),
                              ("SpectralIndex,SpectralIndex:0","[0],2"),
                              ("SpectralIndex,SpectralIndex:0","0,3"), ("LogarithmicSI","False"),
                              ("SpectralIndex,ReferenceFrequency","-1,123"),
                              ("SpectralIndex,ReferenceFrequency","[1] ,123"),
                              ("SpectralIndex,ReferenceFrequency","[1,2],123"),("Patch","''"),
                              ("ReferenceFrequency='4'",""),("LogarithmicSI='true'",""),
                              ("SpectralIndex0,SI,Spidx","1,2,3"), ("ReferenceFrequency","nan"),
                              ("SpectralIndex:0,SpectralIndex:1,SpectralIndex:2","1,,2"),
                              ("SpectralIndex:99","1"),("Patch,Type","P,POINT"), ("SpectralIndex,ReferenceFrequency","1],5"),
                              ("SpectralIndex,ReferenceFrequency","[1,5"),("SpectralIndex,ReferenceFrequency","[[2]],5")]):
        t="Format=Name,Type,Ra,Dec,I,"+f+"\ns,P,0:0:0,0.0.0,1,"+r
        for fn in (s.loads_wsclean,s.loads_bbs):
            show(fn.__name__+"si"+str(n),lambda:compact(fn(t)))
    for x in [np.array(2.),np.array([2.,3.]),[1.,3.],np.array([1.,2.],dtype=np.float32)]:
        for p in (s.Source("n",0,0,1),s.Source("l",0,0,2.,spi=(1.,),freq0=2.)):
            show(p.name,lambda:(p.flux(x),type(p.flux(x)).__name__))
    show("dcscalar",s.direction_cosines,1.,.2,0.,0.)
    show("dcfloat",s.direction_cosines,np.array([1.],np.float32),np.array([.2],np.float32),0.,0.)
    show("sum",s.summary,[s.Source(str(i),0,0,x) for i,x in enumerate([1.e20,1.,-1.e20])])
    show("sumnan",s.summary,[s.Source(str(i),0,0,x) for i,x in enumerate([1.,float("nan"),3.])])
    show("ws",s.dumps_wsclean,[s.Source("S",1.,2.,4.,spi=(.1,)),s.Source("P",1.,2.,3.)],pad_spectra=False)
    for n,head in enumerate(["SI","SI,ReferenceFrequency","SpectralIndex,SI,ReferenceFrequency","SI,LogarithmicSI,ReferenceFrequency",
                             "SIPolynomial,LogSI,ReferenceFrequency","Freq0,RefFreq,Frequency,Shape,AxisRatio,PositionAngle,Scale,SI,StokesI,Index,ReferenceWavelength,Ra,Dec",
                             "SI,SI2,SI3,ReferenceFrequency", "SIPolynomial,LogSI,ReferenceFrequency","SI,ReferenceFrequency","SI,ReferenceFrequency",
                             "SI,ReferenceFrequency","SpectralIndex,SI,ReferenceFrequency","SpectralIndex,SI,ReferenceFrequency"]):
        vals=["[2]","[2,.3],12","[.1],[2],12","-1,true,12","[2],false,12",
              "1,2,3,4,5,6,7,8,9,10,11,1:2:3,4.5.6","1,2,3,55","1,2,55","3,10","true,10","xxx,10",",3,10","[],3,10"]
        x="Format=Name,Type,Ra,Dec,I,"+head+"\ns,P,0:0:0,0.0.0,1,"+vals[n]
        show("SI"+str(n),lambda:compact(s.loads_wsclean(x)))
    for x in ["a b", "a","a,b","x='A'", "I=123", "x='a b'", "Foo:1", "x='a,b'", "x = 'a'"]:
        t="Format = Name, Ra, Dec, I, "+x+"\nA,0:0:0,0.0.0,2,"
        show("header"+x,lambda:compact(s.loads_wsclean(t)))
    show("flux-negative",lambda:s.Source("n",0,0,1,spi=(1.,),freq0=1.,log_si=False).flux([-1.,0.,1.]))
    for k in ("ssi","sin","si","ra","dec","i","error","spectralindex","Name","Q","SI","SpectralIndexDegree"):
        if k=="Name":
            continue
        show("key"+k,lambda:compact(s.loads_wsclean("Format=Name,Ra,Dec,I,"+k+"\ns,0:0:0,0.0.0,2,3")))

    for names in ("Format,Namex,Index,Frequency,SI,ra,aj,jor,entation,pe,Typex,Orien,or,Axis,Reference,me,Log,Forma",
                  "x,y,z,A,B,C,Namei,Format = X,ReferenceFre,AxisX"):
        t="Format = Name,Ra,Dec,I,"+names+"\nX,0:0:0,0.0.0,1"+",a"*len(names.split(","))
        show("substrings",lambda:compact(s.loads_wsclean(t)))


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> shim [('DEFAULT_FORMAT', True), ('Source', True), ('components', True), ('direction_cosines', True), ('load', True), ('loads', True), ('parse_format', True), ('parse_line', True), ('summary', True)]
#> line Source(name='X', ra=0.017453292519943295, dec=0.03490658503988659, i=3.0, q=0.0, u=0.0, v=0.0, freq0=5.0, spi=(), emaj=0.0, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True)
#> asc0 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 123.0})]
#> asc1 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 123.0})]
#> asc2 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 123.0})]
#> asc3 [('X', -0.0, -0.0, 3.0, {'freq0': 123.0})]
#> asc4 [('X', 0.0, -0.0, 3.0, {'freq0': 123.0})]
#> asc5 [('X', 0.26616271092913524, 0.017744180728609015, 3.0, {'freq0': 123.0})]
#> asc6 [('X', 0.39269908169872414, 0.026179938779914945, 3.0, {'freq0': 123.0})]
#> asc7 ValueError "lsm line 2: lsm: source 'X' has a spectral index and freq0 0.0; the reference frequency must be positive and finite"
#> asc8 ValueError "lsm line 2: could not convert string to float: 'hi'"
#> asc9 ValueError "lsm line 2: lsm: source 'X' has a spectral index and freq0 0.0; the reference frequency must be positive and finite"
#> asc10 ValueError 'lsm line 5: lsm line has 1 fields, format needs more'
#> asc11 ValueError "lsm line 2: could not convert string to float: '#foo'"
#> asc12 ValueError "lsm line 3: lsm: source 'Y' has a spectral index and freq0 0.0; the reference frequency must be positive and finite"
#> asc13 [('X', 0.0, 0.0, 1.0, {'freq0': 123.0, 'emaj': 0.0005817764173314432})]
#> asc14 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 123.0, 'extra': {'dec_h': '4'}})]
#> asc15 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 123.0, 'extra': {'foo...bar': '4', 'foo': '5'}})]
#> asc16 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 123.0, 'spi': (1.0,)})]
#> asc17 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 123.0})]
#> asc18 [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 123.0})]
#> fmt0 ValueError "duplicate lsm column 'name'"
#> fmt1 {'name...x': 0, 'other': 1}
#> fmt2 {'name': 0, '': 1}
#> fmt3 {'.name.': 0, 'a.b.c': 1}
#> fmt4 {'name': 0, 'ra_d': 1, 'dec_d': 2, 'i': 3, 'foo': 4, 'bar': 5}
#> ascname'a b' ValueError "source name 'a b' cannot be written as Tigger ASCII"
#> ascname' a' ValueError "source name ' a' cannot be written as Tigger ASCII"
#> ascname'a ' ValueError "source name 'a ' cannot be written as Tigger ASCII"
#> ascname'\t' '#format: name ra_rad dec_rad i q u v freq0 emaj_rad emin_rad pa_rad\n\t 1.0 2.0 3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0\n'
#> ascname'a\nb' '#format: name ra_rad dec_rad i q u v freq0 emaj_rad emin_rad pa_rad\na\nb 1.0 2.0 3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0\n'
#> loads_wsclean0 [('s', -0.004508767234318685, -0.0003005844822879123, 1.0, {})]
#> loads_bbs0 [('s', -0.004508767234318685, -0.0003005844822879123, 1.0, {})]
#> loads_wsclean1 [('s', -0.0, -0.0, 1.0, {})]
#> loads_bbs1 [('s', -0.0, -0.0, 1.0, {})]
#> loads_wsclean2 [('s', 0.4016438941151951, 0.018049613347708025, 1.0, {})]
#> loads_bbs2 [('s', 0.4016438941151951, 0.018049613347708025, 1.0, {})]
#> loads_wsclean3 [('s', 0.27292586178061323, 0.018049613347708025, 1.0, {})]
#> loads_bbs3 [('s', 0.2729258617806133, 0.018049613347708025, 1.0, {})]
#> loads_wsclean4 [('s', 0.253290907695677, 0.01688606051304514, 1.0, {})]
#> loads_bbs4 [('s', 0.2532909076956771, 0.01688606051304514, 1.0, {})]
#> loads_wsclean5 ValueError "could not convert string to float: '3.4.5'"
#> loads_bbs5 ValueError "could not convert string to float: '3.4.5'"
#> loads_wsclean6 ValueError 'too many values to unpack (expected 3)'
#> loads_bbs6 ValueError 'too many values to unpack (expected 3)'
#> loads_wsclean7 ValueError 'not enough values to unpack (expected 3, got 1)'
#> loads_bbs7 [('s', 3.141592653589793, -0.008726646259971648, 1.0, {})]
#> loads_wsclean8 ValueError 'not enough values to unpack (expected 3, got 1)'
#> loads_bbs8 [('s', 0.053547671078548256, -0.008726646259971648, 1.0, {})]
#> loads_wsclean9 ValueError 'not enough values to unpack (expected 3, got 1)'
#> loads_bbs9 [('s', -0.017453292519943295, -0.03490658503988659, 1.0, {})]
#> loads_wsclean10 ValueError 'not enough values to unpack (expected 3, got 1)'
#> loads_bbs10 [('s', 0.27074420021562035, 0.018049613347708025, 1.0, {})]
#> loads_wsclean11 ValueError 'not enough values to unpack (expected 3, got 1)'
#> loads_bbs11 [('s', 0.27074420021562035, 0.07129669994396837, 1.0, {})]
#> loads_wsclean12 [('s', 0.27074420021562035, 0.018036523378318067, 1.0, {})]
#> loads_bbs12 [('s', 0.27074420021562035, 0.01803652337831807, 1.0, {})]
#> loads_wsclean13 [('s', 0.27074420021562035, 0.018049613347708025, 1.0, {})]
#> loads_bbs13 [('s', 0.27074420021562035, 0.018049613347708025, 1.0, {})]
#> loads_wsclean14 ValueError 'not enough values to unpack (expected 3, got 2)'
#> loads_bbs14 [('s', 0.27074420021562035, -0.008726646259971648, 1.0, {})]
#> loads_wsclean15 ValueError "could not convert string to float: '03deg'"
#> loads_bbs15 ValueError "could not convert string to float: '03deg'"
#> loads_wsclean16 [('s', 0.27074420021562035, -0.018049613347708025, 1.0, {})]
#> loads_bbs16 [('s', 0.27074420021562035, -0.018049613347708025, 1.0, {})]
#> loads_wscleansi0 [('s', 0.0, 0.0, 1.0, {'extra': {'SpectralIndex:2': '4', 'SpectralIndex:0': '3', 'SpectralIndex:3': '5'}})]
#> loads_bbssi0 [('s', 0.0, 0.0, 1.0, {'spi': (3.0, 4.0, 5.0)})]
#> loads_wscleansi1 [('s', 0.0, 0.0, 1.0, {'extra': {'SpectralIndex:A': '1', 'SpectralIndex:11': '2', 'SpectralIndex:-1': '3'}})]
#> loads_bbssi1 ValueError "invalid literal for int() with base 10: 'A'"
#> loads_wscleansi2 [('s', 0.0, 0.0, 1.0, {'extra': {'SpectralIndex:0': '2'}})]
#> loads_bbssi2 [('s', 0.0, 0.0, 1.0, {})]
#> loads_wscleansi3 [('s', 0.0, 0.0, 1.0, {'extra': {'SpectralIndex:0': '3'}})]
#> loads_bbssi3 [('s', 0.0, 0.0, 1.0, {})]
#> loads_wscleansi4 [('s', 0.0, 0.0, 1.0, {'log_si': False})]
#> loads_bbssi4 [('s', 0.0, 0.0, 1.0, {'log_si': False})]
#> loads_wscleansi5 [('s', 0.0, 0.0, 1.0, {'freq0': 123.0, 'spi': (-1.0,)})]
#> loads_bbssi5 [('s', 0.0, 0.0, 1.0, {'freq0': 123.0, 'spi': (-1.0,)})]
#> loads_wscleansi6 [('s', 0.0, 0.0, 1.0, {'freq0': 123.0, 'spi': (1.0,)})]
#> loads_bbssi6 [('s', 0.0, 0.0, 1.0, {'freq0': 123.0, 'spi': (1.0,)})]
#> loads_wscleansi7 [('s', 0.0, 0.0, 1.0, {'freq0': 123.0, 'spi': (1.0, 2.0)})]
#> loads_bbssi7 [('s', 0.0, 0.0, 1.0, {'freq0': 123.0, 'spi': (1.0, 2.0)})]
#> loads_wscleansi8 [('s', 0.0, 0.0, 1.0, {'extra': {'Patch': "''"}})]
#> loads_bbssi8 [("'':s", 0.0, 0.0, 1.0, {'extra': {'Patch': "''"}})]
#> loads_wscleansi9 [('s', 0.0, 0.0, 1.0, {'freq0': 4.0})]
#> loads_bbssi9 [('s', 0.0, 0.0, 1.0, {'freq0': 4.0})]
#> loads_wscleansi10 [('s', 0.0, 0.0, 1.0, {})]
#> loads_bbssi10 [('s', 0.0, 0.0, 1.0, {})]
#> loads_wscleansi11 [('s', 0.0, 0.0, 1.0, {'extra': {'SpectralIndex0': '1', 'Spidx': '3'}})]
#> loads_bbssi11 [('s', 0.0, 0.0, 1.0, {})]
#> loads_wscleansi12 [('s', 0.0, 0.0, 1.0, {'freq0': nan})]
#> loads_bbssi12 [('s', 0.0, 0.0, 1.0, {'freq0': nan})]
#> loads_wscleansi13 [('s', 0.0, 0.0, 1.0, {'extra': {'SpectralIndex:0': '1', 'SpectralIndex:2': '2'}})]
#> loads_bbssi13 [('s', 0.0, 0.0, 1.0, {'spi': (1.0, 2.0)})]
#> loads_wscleansi14 [('s', 0.0, 0.0, 1.0, {'extra': {'SpectralIndex:99': '1'}})]
#> loads_bbssi14 [('s', 0.0, 0.0, 1.0, {'spi': (1.0,)})]
#> loads_wscleansi15 [('s', 0.0, 0.0, 1.0, {'extra': {'Patch': 'P'}})]
#> loads_bbssi15 [('P:s', 0.0, 0.0, 1.0, {'extra': {'Patch': 'P'}})]
#> loads_wscleansi16 ValueError 'WSClean line 2 has 2 fields, expected 7'
#> loads_bbssi16 ValueError "could not convert string to float: ''"
#> loads_wscleansi17 [('s', 0.0, 0.0, 1.0, {'freq0': 5.0, 'spi': (1.0,)})]
#> loads_bbssi17 [('s', 0.0, 0.0, 1.0, {'freq0': 5.0, 'spi': (1.0,)})]
#> loads_wscleansi18 [('s', 0.0, 0.0, 1.0, {'freq0': 5.0, 'spi': (2.0,)})]
#> loads_bbssi18 [('s', 0.0, 0.0, 1.0, {'freq0': 5.0, 'spi': (2.0,)})]
#> n (1, 'int')
#> l (np.float64(2.0), 'float64')
#> n (array([1, 1]), 'ndarray')
#> l (array([2., 3.]), 'ndarray')
#> n (array([1, 1]), 'ndarray')
#> l (array([1., 3.]), 'ndarray')
#> n (array([1, 1]), 'ndarray')
#> l (array([1., 2.]), 'ndarray')
#> dcscalar (np.float64(0.8246975884333746), np.float64(0.19866933079506122))
#> dcfloat (array([0.82469759]), array([0.19866933]))
#> sum {'components': 3, 'gaussians': 0, 'polarised': 0, 'reference_frequencies_hz': [], 'max_spectral_terms': 0, 'total_flux_jy_at_freq0': 0.0, 'brightest': '0'}
#> sumnan {'components': 3, 'gaussians': 0, 'polarised': 0, 'reference_frequencies_hz': [], 'max_spectral_terms': 0, 'total_flux_jy_at_freq0': nan, 'brightest': '1'}
#> ws 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\nS,POINT,03:49:10.9870831398,+114.35.29.612494193,4.0,[0.1],true,0.0,,,\nP,POINT,03:49:10.9870831398,+114.35.29.612494193,3.0,[],true,0.0,,,\n'
#> SI0 [('s', 0.0, 0.0, 1.0, {})]
#> SI1 [('s', 0.0, 0.0, 1.0, {'freq0': 12.0})]
#> SI2 [('s', 0.0, 0.0, 1.0, {'freq0': 12.0, 'spi': (0.1,)})]
#> SI3 [('s', 0.0, 0.0, 1.0, {'freq0': 12.0})]
#> SI4 [('s', 0.0, 0.0, 1.0, {'freq0': 12.0, 'extra': {'SIPolynomial': '[2]', 'LogSI': 'false'}})]
#> SI5 [('s', 0.27074420021562035, 0.07129669994396837, 1.0, {'extra': {'Freq0': '1', 'RefFreq': '2', 'Shape': '4', 'AxisRatio': '5', 'PositionAngle': '6', 'Scale': '7', 'StokesI': '9', 'ReferenceWavelength': '11'}})]
#> SI6 [('s', 0.0, 0.0, 1.0, {'freq0': 55.0, 'extra': {'SI2': '2', 'SI3': '3'}})]
#> SI7 [('s', 0.0, 0.0, 1.0, {'freq0': 55.0, 'extra': {'SIPolynomial': '1', 'LogSI': '2'}})]
#> SI8 [('s', 0.0, 0.0, 1.0, {'freq0': 10.0})]
#> SI9 [('s', 0.0, 0.0, 1.0, {'freq0': 10.0})]
#> SI10 [('s', 0.0, 0.0, 1.0, {'freq0': 10.0})]
#> SI11 [('s', 0.0, 0.0, 1.0, {'freq0': 10.0})]
#> SI12 [('s', 0.0, 0.0, 1.0, {'freq0': 10.0})]
#> headera b [('A', 0.0, 0.0, 2.0, {})]
#> headera [('A', 0.0, 0.0, 2.0, {})]
#> headera,b ValueError 'WSClean line 2 has 5 fields, expected 6'
#> headerx='A' [('A', 0.0, 0.0, 2.0, {})]
#> headerI=123 [('A', 0.0, 0.0, 2.0, {})]
#> headerx='a b' [('A', 0.0, 0.0, 2.0, {})]
#> headerFoo:1 [('A', 0.0, 0.0, 2.0, {})]
#> headerx='a,b' ValueError 'WSClean line 2 has 5 fields, expected 6'
#> headerx = 'a' [('A', 0.0, 0.0, 2.0, {})]
#> flux-negative array([-1.,  0.,  1.])
#> keyssi [('s', 0.0, 0.0, 2.0, {'extra': {'ssi': '3'}})]
#> keysin [('s', 0.0, 0.0, 2.0, {'extra': {'sin': '3'}})]
#> keysi [('s', 0.0, 0.0, 2.0, {'extra': {'si': '3'}})]
#> keyra [('s', 0.0, 0.0, 2.0, {})]
#> keydec [('s', 0.0, 0.0, 2.0, {'extra': {'dec': '3'}})]
#> keyi [('s', 0.0, 0.0, 2.0, {})]
#> keyerror [('s', 0.0, 0.0, 2.0, {'extra': {'error': '3'}})]
#> keyspectralindex [('s', 0.0, 0.0, 2.0, {'extra': {'spectralindex': '3'}})]
#> keyQ [('s', 0.0, 0.0, 2.0, {'extra': {'Q': '3'}})]
#> keySI [('s', 0.0, 0.0, 2.0, {})]
#> keySpectralIndexDegree [('s', 0.0, 0.0, 2.0, {'extra': {'SpectralIndexDegree': '3'}})]
#> substrings [('X', 0.0, 0.0, 1.0, {'extra': {'Namex': 'a', 'Typex': 'a'}})]
#> substrings [('X', 0.0, 0.0, 1.0, {'extra': {'z': 'a', 'B': 'a', 'C': 'a', 'Namei': 'a', 'Format = X': 'a', 'AxisX': 'a'}})]
