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
    a = s.Source('X "<&\'é>', -0.125, -0., -1., 2., -3., .4, 5e8, (-.2, .3, 0.), .002, .001, -.75,
                 dict(i=1., q=2., u=3., v=4., ra=.1, dec=.2, spi=.3, spi2=.4, emaj=.5, emin=.6, pa=.7),
                 dict(tag="yes", rm="2", cluster="C"), False)
    b = s.Source("B", 0, 0, 2, freq0=0, spi=(0.,), emaj=0., emin=1.)
    c = s.Source("C", 7., .1, 1., freq0=15., emaj=.3)
    d = s.Source("D", 1., .3, 3., freq0=12., spi=(.7,))
    for label, args in [("all", ([a,b], 12., 1., 2., "G<&'\"")), ("minor", ([c,d],)), ("single", ([d], 0., 1.)), ("empty", ([],None,None,-.5,""))]:
        t = show(label, s.dumps_html, *args)
        if t:
            show("in-"+label, s.loads_html, t)
    for label, args in [("mix", ([a,b,c,d],)), ("log", ([d],)), ("empty", ([],)), ("override", ([a,c,d], 456.))]:
        show("ws-"+label, s.dumps_wsclean, *args)
        if len(args)==1:
            show("ascii-"+label, s.dumps_ascii, *args)
    show("ws-opt", s.dumps_wsclean, [d], freq0=21.)
    show("html-missing", s.dumps_html, [s.Source("a", 0., 0., 3., spi=(1.,))])


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> all '<HTML><BODY mdltype=SkyModel>\n<TITLE mdltype=str mdlattr="name" mdlval="\'G<&\\\'\\"\'"><A>Sky model: G<&\'"</A> </TITLE> \n<H1>Source list</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<TR mdltype=Source ><TD mdltype=str mdlval="\'X \\"<&\\\'\xe9>\'"><A>name:X "<&\'\xe9></A> </TD> <TD mdltype=Position ><A mdltype=float mdlval="-0.125"><A>ra:-0.125</A> </A> <A mdltype=float mdlval="-0.0"><A>dec:-0.0</A> </A> <A mdltype=float mdlattr="dec_err" mdlval="0.2"><A>dec_err:0.2</A> </A> <A mdltype=float mdlattr="ra_err" mdlval="0.1"><A>ra_err:0.1</A> </A> </TD> <TD mdltype=Polarization ><A mdltype=float mdlval="-1.0"><A>I:-1.0</A> </A> <A mdltype=float mdlval="2.0"><A>Q:2.0</A> </A> <A mdltype=float mdlval="-3.0"><A>U:-3.0</A> </A> <A mdltype=float mdlval="0.4"><A>V:0.4</A> </A> <A mdltype=float mdlattr="I_err" mdlval="1.0"><A>I_err:1.0</A> </A> <A mdltype=float mdlattr="Q_err" mdlval="2.0"><A>Q_err:2.0</A> </A> <A mdltype=float mdlattr="U_err" mdlval="3.0"><A>U_err:3.0</A> </A> <A mdltype=float mdlattr="V_err" mdlval="4.0"><A>V_err:4.0</A> </A> </TD> <TD mdltype=Gaussian mdlattr="shape" ><A>shape:</A> <A mdltype=float mdlval="0.002"><A>ex:0.002</A> </A> <A mdltype=float mdlval="0.001"><A>ey:0.001</A> </A> <A mdltype=float mdlval="-0.75"><A>pa:-0.75</A> </A> <A mdltype=float mdlattr="ex_err" mdlval="0.5"><A>ex_err:0.5</A> </A> <A mdltype=float mdlattr="ey_err" mdlval="0.6"><A>ey_err:0.6</A> </A> <A mdltype=float mdlattr="pa_err" mdlval="0.7"><A>pa_err:0.7</A> </A> </TD> <TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=list ><A>spi:</A> <A mdltype=float mdlval="-0.2"><A>0:-0.2</A> </A> <A mdltype=float mdlval="0.3"><A>1:0.3</A> </A> <A mdltype=float mdlval="0.0"><A>2:0.0</A> </A> </A> <A mdltype=float mdlval="500000000.0"><A>freq0:500000000.0</A> </A> </TD> <TD mdltype=str mdlattr="cluster" mdlval="\'C\'"><A>cluster:C</A> </TD> <TD mdltype=str mdlattr="tag" mdlval="\'yes\'"><A>tag:yes</A> </TD> </TR>\n\n<TR mdltype=Source ><TD mdltype=str mdlval="\'B\'"><A>name:B</A> </TD> <TD mdltype=Position ><A mdltype=int mdlval="0"><A>ra:0</A> </A> <A mdltype=int mdlval="0"><A>dec:0</A> </A> </TD> <TD mdltype=Polarization ><A mdltype=int mdlval="2"><A>I:2</A> </A> <A mdltype=float mdlval="0.0"><A>Q:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>U:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>V:0.0</A> </A> </TD> <TD mdltype=Gaussian mdlattr="shape" ><A>shape:</A> <A mdltype=float mdlval="0.0"><A>ex:0.0</A> </A> <A mdltype=float mdlval="1.0"><A>ey:1.0</A> </A> <A mdltype=float mdlval="0.0"><A>pa:0.0</A> </A> </TD> <TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=float mdlval="0.0"><A>spi:0.0</A> </A> <A mdltype=int mdlval="0"><A>freq0:0</A> </A> </TD> </TR>\n\n</TABLE>\n<H1>Plot styles</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<A mdltype=dict mdlattr="plotstyles" ></A> </TABLE>\n\n<H1>Other properties</H1>\n<P><A mdltype=float mdlattr="freq0" mdlval="12.0"><A>Reference frequency, Hz: 12.0</A> </A> </P>\n<P><A mdltype=float mdlattr="ra0" mdlval="1.0"><A>Field centre ra: 1.0</A> </A> <A mdltype=float mdlattr="dec0" mdlval="2.0"><A>dec: 2.0</A> </A> </P>\n</BODY></HTML>\n'
#> in-all SyntaxError 'unterminated string literal (detected at line 1) (<unknown>, line 1)'
#> minor '<HTML><BODY mdltype=SkyModel>\n<H1>Source list</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<TR mdltype=Source ><TD mdltype=str mdlval="\'C\'"><A>name:C</A> </TD> <TD mdltype=Position ><A mdltype=float mdlval="7.0"><A>ra:7.0</A> </A> <A mdltype=float mdlval="0.1"><A>dec:0.1</A> </A> </TD> <TD mdltype=Polarization ><A mdltype=float mdlval="1.0"><A>I:1.0</A> </A> <A mdltype=float mdlval="0.0"><A>Q:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>U:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>V:0.0</A> </A> </TD> <TD mdltype=Gaussian mdlattr="shape" ><A>shape:</A> <A mdltype=float mdlval="0.3"><A>ex:0.3</A> </A> <A mdltype=float mdlval="0.0"><A>ey:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>pa:0.0</A> </A> </TD> </TR>\n\n<TR mdltype=Source ><TD mdltype=str mdlval="\'D\'"><A>name:D</A> </TD> <TD mdltype=Position ><A mdltype=float mdlval="1.0"><A>ra:1.0</A> </A> <A mdltype=float mdlval="0.3"><A>dec:0.3</A> </A> </TD> <TD mdltype=Polarization ><A mdltype=float mdlval="3.0"><A>I:3.0</A> </A> <A mdltype=float mdlval="0.0"><A>Q:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>U:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>V:0.0</A> </A> </TD> <TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=float mdlval="0.7"><A>spi:0.7</A> </A> <A mdltype=float mdlval="12.0"><A>freq0:12.0</A> </A> </TD> </TR>\n\n</TABLE>\n<H1>Plot styles</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<A mdltype=dict mdlattr="plotstyles" ></A> </TABLE>\n\n<H1>Other properties</H1>\n</BODY></HTML>\n'
#> in-minor Model(sources=[Source(name='C', ra=7.0, dec=0.1, i=1.0, q=0.0, u=0.0, v=0.0, freq0=None, spi=(), emaj=0.3, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True), Source(name='D', ra=1.0, dec=0.3, i=3.0, q=0.0, u=0.0, v=0.0, freq0=12.0, spi=(0.7,), emaj=0.0, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True)], freq0=None, ra0=None, dec0=None, name=None, attributes={})
#> single '<HTML><BODY mdltype=SkyModel>\n<H1>Source list</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<TR mdltype=Source ><TD mdltype=str mdlval="\'D\'"><A>name:D</A> </TD> <TD mdltype=Position ><A mdltype=float mdlval="1.0"><A>ra:1.0</A> </A> <A mdltype=float mdlval="0.3"><A>dec:0.3</A> </A> </TD> <TD mdltype=Polarization ><A mdltype=float mdlval="3.0"><A>I:3.0</A> </A> <A mdltype=float mdlval="0.0"><A>Q:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>U:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>V:0.0</A> </A> </TD> <TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=float mdlval="0.7"><A>spi:0.7</A> </A> <A mdltype=float mdlval="12.0"><A>freq0:12.0</A> </A> </TD> </TR>\n\n</TABLE>\n<H1>Plot styles</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<A mdltype=dict mdlattr="plotstyles" ></A> </TABLE>\n\n<H1>Other properties</H1>\n<P><A mdltype=float mdlattr="freq0" mdlval="0.0"><A>Reference frequency, Hz: 0.0</A> </A> </P>\n<P><A mdltype=float mdlattr="ra0" mdlval="1.0"><A>Field centre ra: 1.0</A> </A> <A mdltype=NoneType mdlattr="dec0" mdlval="None"><A>dec: None</A> </A> </P>\n</BODY></HTML>\n'
#> in-single Model(sources=[Source(name='D', ra=1.0, dec=0.3, i=3.0, q=0.0, u=0.0, v=0.0, freq0=12.0, spi=(0.7,), emaj=0.0, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True)], freq0=0.0, ra0=1.0, dec0=None, name=None, attributes={})
#> empty '<HTML><BODY mdltype=SkyModel>\n<TITLE mdltype=str mdlattr="name" mdlval="\'\'"><A>Sky model: </A> </TITLE> \n<H1>Source list</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n</TABLE>\n<H1>Plot styles</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<A mdltype=dict mdlattr="plotstyles" ></A> </TABLE>\n\n<H1>Other properties</H1>\n<P><A mdltype=NoneType mdlattr="ra0" mdlval="None"><A>Field centre ra: None</A> </A> <A mdltype=float mdlattr="dec0" mdlval="-0.5"><A>dec: -0.5</A> </A> </P>\n</BODY></HTML>\n'
#> in-empty Model(sources=[], freq0=None, ra0=None, dec0=-0.5, name='', attributes={})
#> ws-mix 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\nX "<&\'\xe9>,GAUSSIAN,23:31:21.1266146075,-00.00.00.000000000,-1.0,[-0.2,0.3,0.0],false,500000000.0,412.52961249419275,206.26480624709637,-42.97183463481174\nB,GAUSSIAN,00:00:00.0000000000,+00.00.00.000000000,2.0,[0.0,0.0,0.0],true,0.0,0.0,206264.80624709636,0.0\nC,GAUSSIAN,02:44:16.9095819783,+05.43.46.480624710,1.0,[0.0,0.0,0.0],true,15.0,61879.441874128905,0.0,0.0\nD,POINT,03:49:10.9870831398,+17.11.19.441874129,3.0,[0.7,0.0,0.0],true,12.0,,,\n'
#> ascii-mix ValueError 'source name \'X "<&\\\'\xe9>\' cannot be written as Tigger ASCII'
#> ws-log 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\nD,POINT,03:49:10.9870831398,+17.11.19.441874129,3.0,[0.7],true,12.0,,,\n'
#> ascii-log '#format: name ra_rad dec_rad i q u v spi freq0 emaj_rad emin_rad pa_rad\nD 1.0 0.3 3.0 0.0 0.0 0.0 0.7 12.0 0.0 0.0 0.0\n'
#> ws-empty 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\n'
#> ascii-empty '#format: name ra_rad dec_rad i q u v freq0 emaj_rad emin_rad pa_rad\n'
#> ws-override 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\nX "<&\'\xe9>,GAUSSIAN,23:31:21.1266146075,-00.00.00.000000000,-1.0,[-0.2,0.3,0.0],false,500000000.0,412.52961249419275,206.26480624709637,-42.97183463481174\nC,GAUSSIAN,02:44:16.9095819783,+05.43.46.480624710,1.0,[0.0,0.0,0.0],true,15.0,61879.441874128905,0.0,0.0\nD,POINT,03:49:10.9870831398,+17.11.19.441874129,3.0,[0.7,0.0,0.0],true,12.0,,,\n'
#> ws-opt TypeError "dumps_wsclean() got an unexpected keyword argument 'freq0'"
#> html-missing '<HTML><BODY mdltype=SkyModel>\n<H1>Source list</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<TR mdltype=Source ><TD mdltype=str mdlval="\'a\'"><A>name:a</A> </TD> <TD mdltype=Position ><A mdltype=float mdlval="0.0"><A>ra:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>dec:0.0</A> </A> </TD> <TD mdltype=Polarization ><A mdltype=float mdlval="3.0"><A>I:3.0</A> </A> <A mdltype=float mdlval="0.0"><A>Q:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>U:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>V:0.0</A> </A> </TD> <TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=float mdlval="1.0"><A>spi:1.0</A> </A> <A mdltype=NoneType mdlval="None"><A>freq0:None</A> </A> </TD> </TR>\n\n</TABLE>\n<H1>Plot styles</H1>\n<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>\n<A mdltype=dict mdlattr="plotstyles" ></A> </TABLE>\n\n<H1>Other properties</H1>\n</BODY></HTML>\n'
