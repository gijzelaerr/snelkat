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


    def tag(t,content="",k="",v=None):
        return ('<b mdltype="'+t+'"'+(' mdlattr="'+k+'"' if k else '')+
                (' mdlval="'+v+'"' if v is not None else '')+'>'+content+'</b>')


    def num(v,k=""):
        return tag("float","",k,str(v))


    def model(content):
        return tag("SkyModel",content)


    def src(content):
        return tag("Source",content)


    def result(t):
        m = s.loads_html(t)
        return compact(m.sources),m.freq0,m.ra0,m.dec0,m.name,m.attributes


    name = tag("str",v="'abc'")
    pos = tag("Position",num(1)+num(2))
    flux = tag("Polarization",num(3)+num(4)+num(5)+num(6))
    base = name+pos+flux
    std = model(src(base))
    for n,t in enumerate(["","<html>Hi</html>",model(""), src(base), std, std+std, std.lower(),
                          std.replace("mdltype","MDLTYPE"),tag("Unknown",std), model(tag("list",src(base))),
                          model(tag("Unknown",src(base))),std[:-4],std[:-8],"<x>"+std+"</x>",std.replace("</b>","</p>"),
                          std.replace("mdlval","value"), std.replace("mdlval=\"1\"","mdlval=\"'1.2'\""),
                          std.replace("'abc'","'a &amp; &quot; b'"),std.replace("'abc'","abc"),
                          std.replace("'abc'","12"),std.replace("float","weird"),std.replace("float","int"),
                          model(num(3)),model(tag("Source")),model(src(name)),model(src(name+flux+pos)),
                          model(src(name+pos)),model(src(pos+flux)),model(src(base+num(7))),model(src(base)+src(name+pos)),
                          model(tag("Source",base,"S")),tag("SkyModel",src(base),"model"),std.replace("mdltype","type")]):
        show("root"+str(n),result,t)
    for n,t in enumerate([tag("Flux",num(7)), tag("Polarization",num(3)),tag("PolarizationWithRM","".join(num(i) for i in range(1,7))),
                          tag("Intensity",num(7)),tag("Polarization",num(3,"I")+num(5,"Q")),num(4),
                          tag("Polarization",num(1)+num(2)),tag("Foo",num(1)+num(2)+num(3)),
                          tag("Polarization",num(2)+num(3,"I_err")+num(.2,"X_err")),tag("Polarization")]):
        show("flux"+str(n),result,model(src(name+pos+t)))
    for n,t in enumerate([tag("Position",num(1)),tag("Position",num(1,"ra")+num(2,"dec")),
                          tag("Foo",num(1)+num(2)),tag("Position",num(1)+num(2)+num(3)+num(.2,"ra_err")+num(7,"other_err")),
                          tag("Position",num(1)+num(2),"pos"),tag("Position",num(1)+num(2)+num(3,"ra"))]):
        show("pos"+str(n),result,model(src(name+t+flux)))
    shape = num(2)+num(1)+num(.4)
    si = num(-.7)+num(44)
    for n,t in enumerate([tag("Gaussian",shape),tag("Gaussian",shape,"shape"),tag("Gaussian",shape,"other"),
                          tag("FITSImage",shape,"shape"),tag("Gaussian",num(2),"shape"),
                          tag("Gaussian",num(-3)+num(2)+num(0)+num(7,"ex_err"),"shape"),
                          tag("SpectralIndex",si),tag("SpectralIndex",si,"spectrum"),tag("SpectralIndex",num(1),"spectrum"),
                          tag("SpectralIndex",num(0)+num(0),"spectrum"),tag("SpectralIndex",tag("list",num(1)+num(0))+num(-1)+num(.2,"spi_err"),"spectrum"),
                          tag("SpectralIndex",tag("tuple",num(1)+num(0))+num(4),"spectrum"),
                          tag("Unknown",si,"spectrum"),num(3,"shape"),num(5,"spectrum"),num(8,"freq0"),
                          num(4,"tag")+num(5,"tag")+num(1,"ra")+num(2,"spi")+num(3,"rm"),
                          tag("str",k="cluster",v="'C'")+tag("bool",k="enabled",v="False"),
                          tag("list",num(1)+num(2),"xs")+tag("dict",num(2,"a"),"meta")+tag("Foo",num(3),"obj"),
                          tag("NoneType",k="n",v="None")+num(0,"zero"),tag("Gaussian",num(1,"ex")+num(2,"ey")+num(3,"pa"),"shape"),
                          tag("SpectralIndex",num(2,"spi")+num(3,"freq0"),"spectrum")]):
        show("opt"+str(n),result,model(src(base+t)+num(100,"freq0")))
    for n,t in enumerate([num(1,"freq0")+num(2,"ra0")+num(3,"dec0")+tag("str",k="name",v="'abc'"),
                          num(2,"extra")+tag("list",num(1)+num(2),"list")+tag("dict",num(7,"a"),"dict"),
                          tag("dict",num(7,"a"),"plotstyles")+num(1,"x")+tag("Foo",num(3),"obj"),
                          tag("str",k="freq0",v="'100'")+num(3,"name"),num(5,"freq0")+num(6,"freq0"),
                          tag("list",src(base),"sources"),tag("str",k="bad",v="unknown()"),
                          tag("str",k="bad",v="1+2"),tag("str",k="bad",v="nan"),tag("float",k="bad",v="1e3"),
                          tag("str",k="bad",v=""), tag("str","text","other"), tag("Foo","", "weird","'x'")]):
        show("meta"+str(n),result,model(src(base)+t))
    for t,v in [("int","'2'"), ("float","2"),("bool","'False'"),("bool","false"),("NoneType","1"),
                ("long","1"),("bytes","b'x'"),("unicode","'a'"),("complex","1j"),("list","[1,2]"),
                ("tuple","(1,2)"),("dict","{}"),("str","[1,2]"),("np.float64","2")]:
        show("atom"+t,result,model(tag(t,k="x",v=v)))
    for n,t in enumerate([model(src(base))+model(""),model("")+std,tag("Other")+std,
                          model(src(tag("Position",num(2)+num(3),"pos")+tag("Flux",num(4),"flux"))),
                          model(src(base+tag("SpectralIndex","","spectrum"))),
                          model(src(base+tag("Gaussian",num(1)+num(2),"shape"))),
                          model(src(base+tag("NoneType",k="shape",v="None")+tag("NoneType",k="spectrum",v="None"))),
                          model(src(base+tag("SpectralIndex",si+tag("list",num(1)+num(2),"spi_err")+num(6,"freq0_err"),"spectrum"))),
                          model(src(name+pos+tag("Polarization",flux.replace("Polarization","xxx")+num(5)))),
                          model(src(name+pos+tag("Flux",num(1)+num(2)+num(3)+num(4)+num(5)+num(6)+num(8,"rm_err")))),
                          model(src(name+pos+tag("PolarizationWithRM",num(1)+num(2)+num(3)+num(4)+num(0)+num(6)+num(8,"rm_err")))),
                          model(src(name+pos+tag("Polarization",num(1)+num(2,"rm")+num(3,"freq0")+num(6,"i_err")))),
                          model(src(base+tag("Gaussian",shape+num(7,"ey_err")+num(8,"pa_err"),"shape")+num(1,"r")+num(2,"Iapp")+num(3,"typecode")+num(4,"spi_err"))),
                          model(tag("dict",num(1)+num(2,"x"),"d")+tag("tuple",num(1)+num(2,"x"),"t")),
                          model(tag("str",v="'z'")+src(base)),std.replace('mdlval="1"></b>','mdlval="1"/>'),
                          std.replace('mdlval="1"></b>','mdlval="1">'),std.replace('mdlval="1"></b>','mdlval="1"><b>hi</b></b>'),
                          model(src(base+tag("SpectralIndex",tag("str",v="'2.5'")+tag("str",v="'123'"),"spectrum"))),
                          model(src(name+pos+tag("Polarization",num(1)+num(2)+num(3)+num(4)+num(5)+num(6)))),
                          model(tag("list",num(1)+num(2,"y"),"v")),tag("Unknown",v="1")+std,
                          model(src(base+tag("str",k="name",v="'z'")+tag("str",k="log_si",v="'foo'"))),
                          model(src(base+tag("SpectralIndex",num(.2)+num(8)+num(.7,"spi_err")+num(.4,"spi2_err"),"spectrum"))),
                          model(src(name+pos+tag("PolarizationWithRM",num(1)+num(2)+num(3)+num(4)+num(5)+num(6)+num(8,"rm_err")))),
                          model(src(base+tag("NoneType",k="shape",v="None"))),
                          model(src(base+tag("SpectralIndex",num(1)+num(2)+num(3),"spectrum")))]):
        show("more"+str(n),result,t)
    for n,(ty,v) in enumerate([("float","nan"),("float","inf"),("float","-inf"),("float","'3.0'"),
                                ("float","None"),("int","2.2"),("complex","3"),("complex","'1j'"),
                                ("NoneType","unknown"),("int","nan"),("float","1+2"),("str","None"),
                                ("bool","0"),("float","True"),("float","1e-3"),("float","np.float64(1.0)")]):
        show("literal"+str(n),result,model(tag(ty,k="v",v=v)))
    for n,t in enumerate([model(src(name+pos+tag("Polarization",tag("str",v="'1.25'")+tag("str",v="'2.5'")+tag("str",k="I_err",v="'3'")))),
                          model(src(name+pos+tag("Polarization",num(1)+tag("NoneType",k="Q",v="None")))),
                          model(src(name+pos+tag("PolarizationWithRM",num(1)+num(2)+num(3)+num(4)+num(5)+num(6))+num(7,"rm"))),
                          model(src(base+tag("SpectralIndex",tag("list","")+num(41),"spectrum"))),
                          model(src(base+tag("SpectralIndex",tag("NoneType",v="None")+num(41),"spectrum"))),
                          model(src(base+tag("SpectralIndex",si+tag("NoneType",k="spi_err",v="None"),"spectrum"))),
                          model(src(base+tag("SpectralIndex",si+tag("str",k="spi_err",v="'3'"),"spectrum"))),
                          model(src(base+tag("SpectralIndex",si+num(3,"spi_err"),"spectrum"))),
                          model(src(name+pos+tag("Flux",num(1)+num(2,"Q_err")+num(3,"U_err")+num(4,"V_err")+num(5,"rm")))),
                          model(src(base+tag("Gaussian",shape+num(1,"emaj_err")+num(2,"ex_err")+num(3,"pa_err"),"shape"))),
                          model(src(base+tag("Gaussian",shape,"shape")+tag("SpectralIndex",si,"spectrum")+num(1,"selected")+num(2,"plotstyle"))),
                          model(num(2,"pbexp")+num(3,"plotstyles")+num(4,"beam")+num(5,"field_centre")+num(6,"tags")),
                          model(src(base)+num(1,"freq0"))+tag("x",v="5"),
                          model(tag("Source",base,"source")),tag("Foo","", "a")+std, model(tag("source",base)),
                          model(tag("Source",base).replace("<b ","<span ").replace("</b>","</span>")),
                          std.replace("<b ","<span ").replace("</b>","</div>"), 
                          model(src(base+tag("SpectralIndex",tag("list",num(.1)+num(.2))+num(12)+num(.3,"spi_err"),"spectrum"))),
                          model(src(name+pos+tag("PolarizationWithRM",num(1)+num(2)+num(3)+num(4)+num(5)+num(6)+num(7,"rm")))),
                          model(src(base+tag("str",k="spectrum",v="None"))),
                          model(src(base+tag("str",k="shape",v="None"))),
                          model(src(base+tag("str",k="x",v="'x'"))),
                          model(src(base+tag("str",k="x",v="'x'"))).replace("mdlattr","mdlattr2"),
                          model(tag("dict",num(3,"z")+num(1,"z"),"D"))]):
        show("detail"+str(n), result,t)
    keys = ["pbexp","plotstyles","plotstyle","beam","sources","groups","tags","primary_beam","name","field_centre","ra0","dec0","freq0","lsm","current_source","filename","images","img_size","newstar","B1950","Iapp","r","cluster","shape_type","typecode","selected","_private"]
    show("keys",result,model(src(base+"".join(num(1,k) for k in keys))+"".join(num(1,k) for k in keys)))
    for n,t in enumerate([model(src(base+tag("SpectralIndex",num(1)+num(0),"spectrum"))),
                          model(src(base+tag("SpectralIndex",tag("list",num(1))+tag("NoneType",v="None"),"spectrum"))),
                          model(src(name+tag("Position",num(1)+num(2)+num(4,"ra_err")+num(5,"dec_err"))+flux)),
                          model(src(name+pos+tag("PolarizationWithRM",num(1)+num(2)+num(3)+num(4)+num(5)+num(6)))),
                          model(src(name+pos+tag("PolarizationWithRM",num(1)+num(2)+num(3)+num(4)+num(5)+num(6))+tag("SpectralIndex",si,"spectrum"))),
                          model(tag("list",src(base))+src(base)),model(tag("tuple",src(base))+src(base)),
                          model(tag("str",k="a",v="'x'")+tag("str",k="a",v="'y'")),
                          tag("str",v="'foo'")+std,
                          model(tag("float",k="k",v="2").replace('mdlattr','MDLATTR')),
                          model(tag("str",v="'foo'")+tag("Source",base,"ignored")),
                          model(src(name+pos+tag("PolarizationWithRM",num(1)+num(2)+num(3)+num(4)+num(5)+num(6)+num(7,"freq0")))),
                          model(tag("str",v="'foo'").replace("mdlval","mdlval")+"<HR>"+src(base)),
                          std.replace('mdlval="1"','mdlval="1" mdlattr=""'), model(tag("str",k="k",v="'&amp;lt;'"))]):
        show("last"+str(n), result,t)


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> root0 ValueError 'no Tigger SkyModel in the file'
#> root1 ValueError 'no Tigger SkyModel in the file'
#> root2 ([], None, None, None, None, {})
#> root3 ValueError 'no Tigger SkyModel in the file'
#> root4 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> root5 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> root6 ValueError 'no Tigger SkyModel in the file'
#> root7 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> root8 ValueError 'no Tigger SkyModel in the file'
#> root9 ([], None, None, None, None, {})
#> root10 ([], None, None, None, None, {})
#> root11 ValueError 'no Tigger SkyModel in the file'
#> root12 ValueError 'no Tigger SkyModel in the file'
#> root13 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> root14 KeyError "'pos'"
#> root15 TypeError "float() argument must be a string or a real number, not 'tuple'"
#> root16 ([('abc', 1.2, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> root17 ([('a & " b', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> root18 ValueError 'malformed node or string on line 1: <ast.Name object at <address>>'
#> root19 ([(12, 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> root20 ValueError 'inline value for non-atomic Tigger type weird'
#> root21 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> root22 ([], None, None, None, None, {})
#> root23 KeyError "'pos'"
#> root24 KeyError "'pos'"
#> root25 ([('abc', 3.0, 4.0, 1.0, {'q': 2.0})], None, None, None, None, {})
#> root26 KeyError "'flux'"
#> root27 KeyError "'flux'"
#> root28 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> root29 KeyError "'flux'"
#> root30 ([], None, None, None, None, {'S': ('Source', ['abc', ('Position', [1.0, 2.0], {}), ('Polarization', [3.0, 4.0, 5.0, 6.0], {})], {})})
#> root31 ValueError 'no Tigger SkyModel in the file'
#> root32 ValueError 'no Tigger SkyModel in the file'
#> flux0 ([('abc', 1.0, 2.0, 7.0, {})], None, None, None, None, {})
#> flux1 ([('abc', 1.0, 2.0, 3.0, {})], None, None, None, None, {})
#> flux2 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0, 'v': 4.0, 'extra': {'rm': 5.0}})], None, None, None, None, {})
#> flux3 ([('abc', 1.0, 2.0, 7.0, {})], None, None, None, None, {})
#> flux4 ([('abc', 1.0, 2.0, 3.0, {'q': 5.0})], None, None, None, None, {})
#> flux5 TypeError "'float' object is not subscriptable"
#> flux6 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0})], None, None, None, None, {})
#> flux7 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0})], None, None, None, None, {})
#> flux8 ([('abc', 1.0, 2.0, 2.0, {'errors': {'i': 3.0}})], None, None, None, None, {})
#> flux9 KeyError "'I'"
#> pos0 KeyError "'dec'"
#> pos1 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> pos2 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> pos3 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'errors': {'ra': 0.2}})], None, None, None, None, {})
#> pos4 KeyError "'flux'"
#> pos5 ([('abc', 3.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> opt0 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], 100.0, None, None, None, {})
#> opt1 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'emaj': 2.0, 'emin': 1.0, 'pa': 0.4})], 100.0, None, None, None, {})
#> opt2 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'extra': {'other': ('Gaussian', [2.0, 1.0, 0.4], {})}})], 100.0, None, None, None, {})
#> opt3 ValueError 'unsupported Tigger shape FITSImage'
#> opt4 KeyError "'ey'"
#> opt5 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'emaj': -3.0, 'emin': 2.0, 'errors': {'emaj': 7.0}})], 100.0, None, None, None, {})
#> opt6 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], 100.0, None, None, None, {})
#> opt7 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 44.0, 'spi': (-0.7,)})], 100.0, None, None, None, {})
#> opt8 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'spi': (1.0,)})], 100.0, None, None, None, {})
#> opt9 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 0.0, 'spi': (0.0,)})], 100.0, None, None, None, {})
#> opt10 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': -1.0, 'spi': (1.0, 0.0), 'errors': {'spi': 0.2}})], 100.0, None, None, None, {})
#> opt11 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 4.0, 'spi': (1.0, 0.0)})], 100.0, None, None, None, {})
#> opt12 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 44.0, 'spi': (-0.7,)})], 100.0, None, None, None, {})
#> opt13 TypeError "'float' object is not subscriptable"
#> opt14 TypeError 'cannot unpack non-iterable float object'
#> opt15 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'extra': {'freq0': 8.0}})], 100.0, None, None, None, {})
#> opt16 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'extra': {'tag': 5.0, 'ra': 1.0, 'spi': 2.0, 'rm': 3.0}})], 100.0, None, None, None, {})
#> opt17 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'extra': {'cluster': 'C', 'enabled': False}})], 100.0, None, None, None, {})
#> opt18 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'extra': {'xs': [1.0, 2.0], 'meta': {'a': 2.0}, 'obj': ('Foo', [3.0], {})}})], 100.0, None, None, None, {})
#> opt19 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'extra': {'n': None, 'zero': 0.0}})], 100.0, None, None, None, {})
#> opt20 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'emaj': 1.0, 'emin': 2.0, 'pa': 3.0})], 100.0, None, None, None, {})
#> opt21 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 3.0, 'spi': (2.0,)})], 100.0, None, None, None, {})
#> meta0 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], 1.0, 2.0, 3.0, 'abc', {})
#> meta1 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {'extra': 2.0, 'list': [1.0, 2.0], 'dict': {'a': 7.0}})
#> meta2 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {'x': 1.0, 'obj': ('Foo', [3.0], {})})
#> meta3 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], '100', None, None, 3.0, {})
#> meta4 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], 6.0, None, None, None, {})
#> meta5 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {'sources': [('Source', ['abc', ('Position', [1.0, 2.0], {}), ('Polarization', [3.0, 4.0, 5.0, 6.0], {})], {})]})
#> meta6 ValueError 'malformed node or string on line 1: <ast.Call object at <address>>'
#> meta7 ValueError 'malformed node or string on line 1: <ast.BinOp object at <address>>'
#> meta8 ValueError 'malformed node or string on line 1: <ast.Name object at <address>>'
#> meta9 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {'bad': 1000.0})
#> meta10 SyntaxError 'invalid syntax (<unknown>, line 0)'
#> meta11 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {'other': ('str', [], {})})
#> meta12 ValueError 'inline value for non-atomic Tigger type Foo'
#> atomint ([], None, None, None, None, {'x': '2'})
#> atomfloat ([], None, None, None, None, {'x': 2.0})
#> atombool ([], None, None, None, None, {'x': 'False'})
#> atombool ValueError 'malformed node or string on line 1: <ast.Name object at <address>>'
#> atomNoneType ([], None, None, None, None, {'x': None})
#> atomlong ValueError 'inline value for non-atomic Tigger type long'
#> atombytes ValueError 'inline value for non-atomic Tigger type bytes'
#> atomunicode ValueError 'inline value for non-atomic Tigger type unicode'
#> atomcomplex ([], None, None, None, None, {'x': 1j})
#> atomlist ValueError 'inline value for non-atomic Tigger type list'
#> atomtuple ValueError 'inline value for non-atomic Tigger type tuple'
#> atomdict ValueError 'inline value for non-atomic Tigger type dict'
#> atomstr ([], None, None, None, None, {'x': [1, 2]})
#> atomnp.float64 ValueError 'inline value for non-atomic Tigger type np.float64'
#> more0 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> more1 ([], None, None, None, None, {})
#> more2 ValueError 'no Tigger SkyModel in the file'
#> more3 KeyError "'name'"
#> more4 KeyError "'spi'"
#> more5 KeyError "'pa'"
#> more6 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> more7 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 44.0, 'spi': (-0.7,), 'errors': {'spi': 1.0, 'spi2': 2.0}})], None, None, None, None, {})
#> more8 TypeError "float() argument must be a string or a real number, not 'tuple'"
#> more9 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0, 'v': 4.0})], None, None, None, None, {})
#> more10 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0, 'v': 4.0, 'extra': {'rm': 0.0}})], None, None, None, None, {})
#> more11 ([('abc', 1.0, 2.0, 1.0, {'extra': {'rm': 2.0}})], None, None, None, None, {})
#> more12 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'emaj': 2.0, 'emin': 1.0, 'pa': 0.4, 'errors': {'emin': 7.0, 'pa': 8.0}, 'extra': {'r': 1.0, 'Iapp': 2.0, 'typecode': 3.0, 'spi_err': 4.0}})], None, None, None, None, {})
#> more13 ([], None, None, None, None, {'d': {'x': 2.0}, 't': [1.0]})
#> more14 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> more15 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> more16 ValueError 'no Tigger SkyModel in the file'
#> more17 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> more18 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 123.0, 'spi': (2.5,)})], None, None, None, None, {})
#> more19 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0, 'v': 4.0})], None, None, None, None, {})
#> more20 ([], None, None, None, None, {'v': [1.0]})
#> more21 ValueError 'inline value for non-atomic Tigger type Unknown'
#> more22 ([('z', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'extra': {'log_si': 'foo'}})], None, None, None, None, {})
#> more23 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 8.0, 'spi': (0.2,), 'errors': {'spi': 0.7}})], None, None, None, None, {})
#> more24 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0, 'v': 4.0, 'extra': {'rm': 5.0}})], None, None, None, None, {})
#> more25 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> more26 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 2.0, 'spi': (1.0,)})], None, None, None, None, {})
#> literal0 ValueError 'malformed node or string on line 1: <ast.Name object at <address>>'
#> literal1 ValueError 'malformed node or string on line 1: <ast.Name object at <address>>'
#> literal2 ValueError 'malformed node or string on line 1: <ast.Name object at <address>>'
#> literal3 ([], None, None, None, None, {'v': 3.0})
#> literal4 TypeError "float() argument must be a string or a real number, not 'NoneType'"
#> literal5 ([], None, None, None, None, {'v': 2.2})
#> literal6 ([], None, None, None, None, {'v': 3})
#> literal7 ([], None, None, None, None, {'v': '1j'})
#> literal8 ([], None, None, None, None, {'v': None})
#> literal9 ValueError 'malformed node or string on line 1: <ast.Name object at <address>>'
#> literal10 ValueError 'malformed node or string on line 1: <ast.BinOp object at <address>>'
#> literal11 ([], None, None, None, None, {'v': None})
#> literal12 ([], None, None, None, None, {'v': 0})
#> literal13 ([], None, None, None, None, {'v': 1.0})
#> literal14 ([], None, None, None, None, {'v': 0.001})
#> literal15 ValueError 'malformed node or string on line 1: <ast.Call object at <address>>'
#> detail0 ([('abc', 1.0, 2.0, 1.25, {'q': 2.5, 'errors': {'i': '3'}})], None, None, None, None, {})
#> detail1 TypeError "float() argument must be a string or a real number, not 'NoneType'"
#> detail2 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0, 'v': 4.0, 'extra': {'rm': 5.0}})], None, None, None, None, {})
#> detail3 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 41.0})], None, None, None, None, {})
#> detail4 TypeError "float() argument must be a string or a real number, not 'NoneType'"
#> detail5 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 44.0, 'spi': (-0.7,), 'errors': {'spi': None}})], None, None, None, None, {})
#> detail6 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 44.0, 'spi': (-0.7,), 'errors': {'spi': '3'}})], None, None, None, None, {})
#> detail7 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 44.0, 'spi': (-0.7,), 'errors': {'spi': 3.0}})], None, None, None, None, {})
#> detail8 ([('abc', 1.0, 2.0, 1.0, {'errors': {'q': 2.0, 'u': 3.0, 'v': 4.0}, 'extra': {'rm': 5.0}})], None, None, None, None, {})
#> detail9 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'emaj': 2.0, 'emin': 1.0, 'pa': 0.4, 'errors': {'emaj': 2.0, 'pa': 3.0}})], None, None, None, None, {})
#> detail10 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 44.0, 'spi': (-0.7,), 'emaj': 2.0, 'emin': 1.0, 'pa': 0.4, 'extra': {'selected': 1.0, 'plotstyle': 2.0}})], None, None, None, None, {})
#> detail11 ([], None, None, None, None, {'beam': 4.0, 'field_centre': 5.0, 'tags': 6.0})
#> detail12 ValueError 'inline value for non-atomic Tigger type x'
#> detail13 ([], None, None, None, None, {'source': ('Source', ['abc', ('Position', [1.0, 2.0], {}), ('Polarization', [3.0, 4.0, 5.0, 6.0], {})], {})})
#> detail14 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> detail15 ([], None, None, None, None, {})
#> detail16 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> detail17 KeyError "'pos'"
#> detail18 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 12.0, 'spi': (0.1, 0.2), 'errors': {'spi': 0.3}})], None, None, None, None, {})
#> detail19 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0, 'v': 4.0, 'extra': {'rm': 7.0}})], None, None, None, None, {})
#> detail20 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> detail21 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> detail22 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'extra': {'x': 'x'}})], None, None, None, None, {})
#> detail23 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> detail24 ([], None, None, None, None, {'D': {'z': 1.0}})
#> keys ([(1.0, 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'extra': {'pbexp': 1.0, 'plotstyles': 1.0, 'plotstyle': 1.0, 'beam': 1.0, 'sources': 1.0, 'groups': 1.0, 'tags': 1.0, 'primary_beam': 1.0, 'field_centre': 1.0, 'ra0': 1.0, 'dec0': 1.0, 'freq0': 1.0, 'lsm': 1.0, 'current_source': 1.0, 'filename': 1.0, 'images': 1.0, 'img_size': 1.0, 'newstar': 1.0, 'B1950': 1.0, 'Iapp': 1.0, 'r': 1.0, 'cluster': 1.0, 'shape_type': 1.0, 'typecode': 1.0, 'selected': 1.0, '_private': 1.0}})], 1.0, 1.0, 1.0, 1.0, {'plotstyle': 1.0, 'beam': 1.0, 'sources': 1.0, 'groups': 1.0, 'tags': 1.0, 'primary_beam': 1.0, 'field_centre': 1.0, 'lsm': 1.0, 'current_source': 1.0, 'filename': 1.0, 'images': 1.0, 'img_size': 1.0, 'newstar': 1.0, 'B1950': 1.0, 'Iapp': 1.0, 'r': 1.0, 'cluster': 1.0, 'shape_type': 1.0, 'typecode': 1.0, 'selected': 1.0, '_private': 1.0})
#> last0 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'freq0': 0.0, 'spi': (1.0,)})], None, None, None, None, {})
#> last1 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'spi': (1.0,)})], None, None, None, None, {})
#> last2 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0, 'errors': {'ra': 4.0, 'dec': 5.0}})], None, None, None, None, {})
#> last3 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0, 'v': 4.0, 'extra': {'rm': 5.0}})], None, None, None, None, {})
#> last4 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0, 'v': 4.0, 'freq0': 44.0, 'spi': (-0.7,), 'extra': {'rm': 5.0}})], None, None, None, None, {})
#> last5 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> last6 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> last7 ([], None, None, None, None, {'a': 'y'})
#> last8 ValueError 'no Tigger SkyModel in the file'
#> last9 ([], None, None, None, None, {'k': 2.0})
#> last10 ([], None, None, None, None, {'ignored': ('Source', ['abc', ('Position', [1.0, 2.0], {}), ('Polarization', [3.0, 4.0, 5.0, 6.0], {})], {})})
#> last11 ([('abc', 1.0, 2.0, 1.0, {'q': 2.0, 'u': 3.0, 'v': 4.0, 'extra': {'rm': 5.0}})], None, None, None, None, {})
#> last12 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> last13 ([('abc', 1.0, 2.0, 3.0, {'q': 4.0, 'u': 5.0, 'v': 6.0})], None, None, None, None, {})
#> last14 ([], None, None, None, None, {'k': '&lt;'})
