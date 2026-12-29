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


    import re
    import numpy as np
    for n,kw in enumerate([
        dict(spi=(-1.,),freq0=9.,errors={"spi":.2,"spi2":.3,"freq0":.1,"i":0.}),
        dict(spi=(-1.,2.),freq0=9.,errors={"spi":.2,"spi2":.3,"spi3":.5}),
        dict(spi=(-1.,2.),freq0=9.,errors={"spi":.2}),
        dict(spi=(-1.,2.),freq0=9.,errors={"spi2":.3}),
        dict(spi=(-1.,2.,3.),freq0=9.,errors={"spi":.2,"spi2":.3,"spi3":.4}),
        dict(spi=(-1.,2.),freq0=9.,errors={"spi":0.,"spi2":0.}),
        dict(freq0=10.,extra={"rm":2.3,"freq0":9.,"z":"Z","a":"A","r":.1,"Iapp":1.,"foo":1,"bar":True}),
        dict(extra={"rm":"2.3","F":"1","x":None,"a":False,"b":0,"c":"","n":1j}),
        dict(extra={"L":[1,2],"T":(2,3),"D":{"a":1,"b":2}}),
        dict(extra={"name":"hi","shape":"hi","flux":1,"pos":2,"spectrum":3,"typecode":"X","log_si":False}),
        dict(extra={"A":"a'b","B":'a"b',"C":'a\nb',"D":"a&b<c>","E":"a\\b"}),
        dict(extra={"C":np.float64(1.2),"D":np.int64(1)}),
        dict(errors={"i":None,"ra_rad":.1,"emaj_s":.1,"ra":0.,"dec":0.,"Q":2.}),
        dict(spi=(.2,),extra={"rm":.3}),
        dict(spi=(0.,0.),freq0=33.,extra={"rm":6.},errors={"spi":.1,"spi2":.2,"rm":.3}),
        dict(extra={"X": {"Z":"z","A":0}, "Z": [True,"hi",.5,None]}),
        dict(extra={"x":b"ok"}), dict(extra={"x":set()}),dict(extra={"rm":1.}),
        dict(spi=(1.,),freq0=1.,errors={"spi":.2}), dict(spi=(1.,),freq0=1.,errors={"spi":0.}),
    ]):
        def check():
            text = s.dumps_html([s.Source("s",1.,-.2,3.,**kw)],freq0=8.)
            row = text.split("<TR")[1].split("</TR>")[0]
            bits = re.findall(r'<A mdltype=\S+ mdlattr="[^"]+_err".*?</A> </A>',row)
            print("row"+str(n),ascii((bits,row.partition("mdltype=Polarization")[2].partition("</TD> ")[2], "WithRM" in row)))
            return compact(s.loads_html(text).sources)
        show("back"+str(n),check)
    for name in ("A'B",'A"B',"X&Y<Z>","N\nZ","C\\D","a<&b","a&amp;b"):
        def names():
            text = s.dumps_html([s.Source(name,0.,0.,0.)])
            print("name",ascii(text.split("<TD ")[1].split("</TD>")[0]))
            return s.loads_html(text).sources[0].name
        show("back",names)


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> row0 (['<A mdltype=float mdlattr="I_err" mdlval="0.0"><A>I_err:0.0</A> </A>', '<A mdltype=float mdlattr="spi_err" mdlval="0.2"><A>spi_err:0.2</A> </A>'], '<TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=float mdlval="-1.0"><A>spi:-1.0</A> </A> <A mdltype=float mdlval="9.0"><A>freq0:9.0</A> </A> <A mdltype=float mdlattr="spi_err" mdlval="0.2"><A>spi_err:0.2</A> </A> </TD> ', False)
#> back0 [('s', 1.0, -0.2, 3.0, {'freq0': 9.0, 'spi': (-1.0,), 'errors': {'i': 0.0, 'spi': 0.2}})]
#> row1 (['<A mdltype=list mdlattr="spi_err" ><A>spi_err:</A> <A mdltype=float mdlval="0.2"><A>0:0.2</A> </A>'], '<TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=list ><A>spi:</A> <A mdltype=float mdlval="-1.0"><A>0:-1.0</A> </A> <A mdltype=float mdlval="2.0"><A>1:2.0</A> </A> </A> <A mdltype=float mdlval="9.0"><A>freq0:9.0</A> </A> <A mdltype=list mdlattr="spi_err" ><A>spi_err:</A> <A mdltype=float mdlval="0.2"><A>0:0.2</A> </A> <A mdltype=float mdlval="0.3"><A>1:0.3</A> </A> </A> </TD> ', False)
#> back1 [('s', 1.0, -0.2, 3.0, {'freq0': 9.0, 'spi': (-1.0, 2.0), 'errors': {'spi': 0.2, 'spi2': 0.3}})]
#> row2 ([], '<TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=list ><A>spi:</A> <A mdltype=float mdlval="-1.0"><A>0:-1.0</A> </A> <A mdltype=float mdlval="2.0"><A>1:2.0</A> </A> </A> <A mdltype=float mdlval="9.0"><A>freq0:9.0</A> </A> </TD> ', False)
#> back2 [('s', 1.0, -0.2, 3.0, {'freq0': 9.0, 'spi': (-1.0, 2.0)})]
#> row3 ([], '<TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=list ><A>spi:</A> <A mdltype=float mdlval="-1.0"><A>0:-1.0</A> </A> <A mdltype=float mdlval="2.0"><A>1:2.0</A> </A> </A> <A mdltype=float mdlval="9.0"><A>freq0:9.0</A> </A> </TD> ', False)
#> back3 [('s', 1.0, -0.2, 3.0, {'freq0': 9.0, 'spi': (-1.0, 2.0)})]
#> row4 (['<A mdltype=list mdlattr="spi_err" ><A>spi_err:</A> <A mdltype=float mdlval="0.2"><A>0:0.2</A> </A>'], '<TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=list ><A>spi:</A> <A mdltype=float mdlval="-1.0"><A>0:-1.0</A> </A> <A mdltype=float mdlval="2.0"><A>1:2.0</A> </A> <A mdltype=float mdlval="3.0"><A>2:3.0</A> </A> </A> <A mdltype=float mdlval="9.0"><A>freq0:9.0</A> </A> <A mdltype=list mdlattr="spi_err" ><A>spi_err:</A> <A mdltype=float mdlval="0.2"><A>0:0.2</A> </A> <A mdltype=float mdlval="0.3"><A>1:0.3</A> </A> <A mdltype=float mdlval="0.4"><A>2:0.4</A> </A> </A> </TD> ', False)
#> back4 [('s', 1.0, -0.2, 3.0, {'freq0': 9.0, 'spi': (-1.0, 2.0, 3.0), 'errors': {'spi': 0.2, 'spi2': 0.3, 'spi3': 0.4}})]
#> row5 (['<A mdltype=list mdlattr="spi_err" ><A>spi_err:</A> <A mdltype=float mdlval="0.0"><A>0:0.0</A> </A>'], '<TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=list ><A>spi:</A> <A mdltype=float mdlval="-1.0"><A>0:-1.0</A> </A> <A mdltype=float mdlval="2.0"><A>1:2.0</A> </A> </A> <A mdltype=float mdlval="9.0"><A>freq0:9.0</A> </A> <A mdltype=list mdlattr="spi_err" ><A>spi_err:</A> <A mdltype=float mdlval="0.0"><A>0:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>1:0.0</A> </A> </A> </TD> ', False)
#> back5 [('s', 1.0, -0.2, 3.0, {'freq0': 9.0, 'spi': (-1.0, 2.0), 'errors': {'spi': 0.0, 'spi2': 0.0}})]
#> row6 ([], '<TD mdltype=float mdlattr="Iapp" mdlval="1.0"><A>Iapp:1.0</A> </TD> <TD mdltype=str mdlattr="a" mdlval="\'A\'"><A>a:A</A> </TD> <TD mdltype=bool mdlattr="bar" mdlval="True"><A>bar:True</A> </TD> <TD mdltype=int mdlattr="foo" mdlval="1"><A>foo:1</A> </TD> <TD mdltype=float mdlattr="freq0" mdlval="9.0"><A>freq0:9.0</A> </TD> <TD mdltype=float mdlattr="r" mdlval="0.1"><A>r:0.1</A> </TD> <TD mdltype=str mdlattr="z" mdlval="\'Z\'"><A>z:Z</A> </TD> ', False)
#> back6 [('s', 1.0, -0.2, 3.0, {'extra': {'Iapp': 1.0, 'a': 'A', 'bar': True, 'foo': 1, 'freq0': 9.0, 'r': 0.1, 'z': 'Z'}})]
#> row7 ([], '<TD mdltype=str mdlattr="F" mdlval="\'1\'"><A>F:1</A> </TD> <TD mdltype=bool mdlattr="a" mdlval="False"><A>a:False</A> </TD> <TD mdltype=int mdlattr="b" mdlval="0"><A>b:0</A> </TD> <TD mdltype=str mdlattr="c" mdlval="\'\'"><A>c:</A> </TD> <TD mdltype=complex mdlattr="n" mdlval="1j"><A>n:1j</A> </TD> <TD mdltype=NoneType mdlattr="x" mdlval="None"><A>x:None</A> </TD> ', False)
#> back7 [('s', 1.0, -0.2, 3.0, {'extra': {'F': '1', 'a': False, 'b': 0, 'c': '', 'n': 1j, 'x': None}})]
#> row8 ([], '<TD mdltype=dict mdlattr="D" ><A>D:</A> <A mdltype=int mdlattr="a" mdlval="1"><A>a:1</A> </A> <A mdltype=int mdlattr="b" mdlval="2"><A>b:2</A> </A> </TD> <TD mdltype=list mdlattr="L" ><A>L:</A> <A mdltype=int mdlval="1"><A>0:1</A> </A> <A mdltype=int mdlval="2"><A>1:2</A> </A> </TD> <TD mdltype=tuple mdlattr="T" ><A>T:</A> <A mdltype=int mdlval="2"><A>0:2</A> </A> <A mdltype=int mdlval="3"><A>1:3</A> </A> </TD> ', False)
#> back8 [('s', 1.0, -0.2, 3.0, {'extra': {'D': {'a': 1, 'b': 2}, 'L': [1, 2], 'T': [2, 3]}})]
#> row9 ([], '<TD mdltype=int mdlattr="flux" mdlval="1"><A>flux:1</A> </TD> <TD mdltype=bool mdlattr="log_si" mdlval="False"><A>log_si:False</A> </TD> <TD mdltype=str mdlattr="name" mdlval="\'hi\'"><A>name:hi</A> </TD> <TD mdltype=int mdlattr="pos" mdlval="2"><A>pos:2</A> </TD> <TD mdltype=str mdlattr="shape" mdlval="\'hi\'"><A>shape:hi</A> </TD> <TD mdltype=int mdlattr="spectrum" mdlval="3"><A>spectrum:3</A> </TD> <TD mdltype=str mdlattr="typecode" mdlval="\'X\'"><A>typecode:X</A> </TD> ', False)
#> back9 TypeError 'cannot unpack non-iterable int object'
#> row10 ([], '<TD mdltype=str mdlattr="A" mdlval="\'a\\\'b\'"><A>A:a\'b</A> </TD> <TD mdltype=str mdlattr="B" mdlval="\'a\\"b\'"><A>B:a"b</A> </TD> <TD mdltype=str mdlattr="C" mdlval="\'a\nb\'"><A>C:a\nb</A> </TD> <TD mdltype=str mdlattr="D" mdlval="\'a&b<c>\'"><A>D:a&b<c></A> </TD> <TD mdltype=str mdlattr="E" mdlval="\'a\\b\'"><A>E:a\\b</A> </TD> ', False)
#> back10 SyntaxError 'unterminated string literal (detected at line 1) (<unknown>, line 1)'
#> row11 ([], '<TD mdltype=float mdlattr="C" mdlval="1.2"><A>C:1.2</A> </TD> <TD mdltype=int mdlattr="D" mdlval="1"><A>D:1</A> </TD> ', False)
#> back11 [('s', 1.0, -0.2, 3.0, {'extra': {'C': 1.2, 'D': 1}})]
#> row12 (['<A mdltype=float mdlattr="dec_err" mdlval="0.0"><A>dec_err:0.0</A> </A>', '<A mdltype=float mdlattr="ra_err" mdlval="0.0"><A>ra_err:0.0</A> </A>', '<A mdltype=NoneType mdlattr="I_err" mdlval="None"><A>I_err:None</A> </A>'], '', False)
#> back12 [('s', 1.0, -0.2, 3.0, {'errors': {'i': None, 'ra': 0.0, 'dec': 0.0}})]
#> row13 ([], '<TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=float mdlval="0.2"><A>spi:0.2</A> </A> <A mdltype=NoneType mdlval="None"><A>freq0:None</A> </A> </TD> ', False)
#> back13 [('s', 1.0, -0.2, 3.0, {'spi': (0.2,)})]
#> row14 (['<A mdltype=list mdlattr="spi_err" ><A>spi_err:</A> <A mdltype=float mdlval="0.1"><A>0:0.1</A> </A>'], '<TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=list ><A>spi:</A> <A mdltype=float mdlval="0.0"><A>0:0.0</A> </A> <A mdltype=float mdlval="0.0"><A>1:0.0</A> </A> </A> <A mdltype=float mdlval="33.0"><A>freq0:33.0</A> </A> <A mdltype=list mdlattr="spi_err" ><A>spi_err:</A> <A mdltype=float mdlval="0.1"><A>0:0.1</A> </A> <A mdltype=float mdlval="0.2"><A>1:0.2</A> </A> </A> </TD> ', False)
#> back14 [('s', 1.0, -0.2, 3.0, {'freq0': 33.0, 'spi': (0.0, 0.0), 'errors': {'spi': 0.1, 'spi2': 0.2}})]
#> row15 ([], '<TD mdltype=dict mdlattr="X" ><A>X:</A> <A mdltype=int mdlattr="A" mdlval="0"><A>A:0</A> </A> <A mdltype=str mdlattr="Z" mdlval="\'z\'"><A>Z:z</A> </A> </TD> <TD mdltype=list mdlattr="Z" ><A>Z:</A> <A mdltype=bool mdlval="True"><A>0:True</A> </A> <A mdltype=str mdlval="\'hi\'"><A>1:hi</A> </A> <A mdltype=float mdlval="0.5"><A>2:0.5</A> </A> <A mdltype=NoneType mdlval="None"><A>3:None</A> </A> </TD> ', False)
#> back15 [('s', 1.0, -0.2, 3.0, {'extra': {'X': {'A': 0, 'Z': 'z'}, 'Z': [True, 'hi', 0.5, None]}})]
#> row16 ([], '<TD mdltype=bytes mdlattr="x" mdlval="b\'ok\'"><A>x:b\'ok\'</A> </TD> ', False)
#> back16 ValueError 'inline value for non-atomic Tigger type bytes'
#> row17 ([], '<TD mdltype=set mdlattr="x" mdlval="set()"><A>x:set()</A> </TD> ', False)
#> back17 ValueError 'inline value for non-atomic Tigger type set'
#> row18 ([], '', False)
#> back18 [('s', 1.0, -0.2, 3.0, {})]
#> row19 (['<A mdltype=float mdlattr="spi_err" mdlval="0.2"><A>spi_err:0.2</A> </A>'], '<TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=float mdlval="1.0"><A>spi:1.0</A> </A> <A mdltype=float mdlval="1.0"><A>freq0:1.0</A> </A> <A mdltype=float mdlattr="spi_err" mdlval="0.2"><A>spi_err:0.2</A> </A> </TD> ', False)
#> back19 [('s', 1.0, -0.2, 3.0, {'freq0': 1.0, 'spi': (1.0,), 'errors': {'spi': 0.2}})]
#> row20 (['<A mdltype=float mdlattr="spi_err" mdlval="0.0"><A>spi_err:0.0</A> </A>'], '<TD mdltype=SpectralIndex mdlattr="spectrum" ><A>spectrum:</A> <A mdltype=float mdlval="1.0"><A>spi:1.0</A> </A> <A mdltype=float mdlval="1.0"><A>freq0:1.0</A> </A> <A mdltype=float mdlattr="spi_err" mdlval="0.0"><A>spi_err:0.0</A> </A> </TD> ', False)
#> back20 [('s', 1.0, -0.2, 3.0, {'freq0': 1.0, 'spi': (1.0,), 'errors': {'spi': 0.0}})]
#> name 'mdltype=str mdlval="\'A\\\'B\'"><A>name:A\'B</A> '
#> back "A'B"
#> name 'mdltype=str mdlval="\'A\\"B\'"><A>name:A"B</A> '
#> back SyntaxError 'unterminated string literal (detected at line 1) (<unknown>, line 1)'
#> name 'mdltype=str mdlval="\'X&Y<Z>\'"><A>name:X&Y<Z></A> '
#> back 'X&Y<Z>'
#> name 'mdltype=str mdlval="\'N\nZ\'"><A>name:N\nZ</A> '
#> back SyntaxError 'unterminated string literal (detected at line 1) (<unknown>, line 1)'
#> name 'mdltype=str mdlval="\'C\\D\'"><A>name:C\\D</A> '
#> back 'C\\D'
#> name 'mdltype=str mdlval="\'a<&b\'"><A>name:a<&b</A> '
#> back 'a<&b'
#> name 'mdltype=str mdlval="\'a&amp;b\'"><A>name:a&amp;b</A> '
#> back 'a&b'
