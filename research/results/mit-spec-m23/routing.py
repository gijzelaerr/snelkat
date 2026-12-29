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

    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=Path(__file__).resolve().parent) as root:
        folder = Path(root)
        a = s.Source("é",0.,0.,1.,freq0=7.,spi=(.2,))
        html = s.dumps_html([a])
        asc = s.dumps_ascii([a])
        ws = s.dumps_wsclean([a])
        bbs = "FORMAT = Name, Type, Ra, Dec, I\nx,POINT,1:2:3,4.5.6,1\n"
        other = "# (Name, Type, Ra, Dec, I) = format\nx,POINT,1:2:3,4.5.6,1\n"
        print("readers",{k:v.__name__ for k,v in s.READERS.items()})
        def load(p):
            return compact(s.load_any(str(p)))
        for ext in (".lsm.html",".HTML",".htm",".wsclean",".wsclean.txt","-sources.txt",".lsm",".lsm.txt",".txt",".skymodel",".bbs",".sky",".cat",".npy",".DicoModel",""):
            p = folder / ("a"+ext)
            show("absent"+ext, s.kind_of,p)
            result=[]
            for i,src in enumerate((html,asc,ws,bbs,other,"")):
                p.write_text(src,encoding="utf-8")
                try:
                    result.append(s.kind_of(p))
                except ValueError:
                    result.append("?")
            print("suffix",ext,result)
            p.write_text("orig",encoding="utf-8")
            show("save"+ext,lambda:(s.save_any([a],p), p.read_bytes()[:24], s.kind_of(p)))
        for n,src in enumerate((html,asc,ws,bbs,other,"", "foo", "Format = ", "Format = Name","FORMAT=Name, Type, Ra, Dec, I, SpectralIndex",
                                "Format = Name, LogarithmicSI", "Format = Name, Patch","format=whatever",
                                "#FORMAT: name ra_d dec_d i", "  # comment\n"+ws,"\n\n"+ws, " "+ws, "FORMAT = Name, Type, Ra, Dec, I",
                                "# foo\n"+other, "  <html>", "<body mdltype=SkyModel>", "<HTML>","(Name,Type)=format",
                                "#foo\n"+bbs, "format = foo,logarithmicsi", "#\n"*100+ws,"<x>", "<!DOCTYPE html>\n"+html,
                                "# (Name, Ra)=Format", "Format = Ra, Dec, MajorAxis", "\ufeff"+ws)):
            p=folder/"a.txt"
            p.write_text(src,encoding="utf-8")
            show("sniff"+str(n),s.kind_of,p)
            if n < 7:
                show("load"+str(n),load,p)
        for n,(ext,src,loader) in enumerate([(".html",html,s.load_html),(".txt",asc,s.load),(".wsclean",ws,s.load_wsclean),(".skymodel",bbs,s.load_bbs),(".txt",ws,s.load_wsclean),(".bbs",other,s.load_bbs)]):
            p = folder / ("bom"+ext)
            p.write_text(src,encoding="utf-8-sig")
            show("bom"+str(n),lambda:(s.kind_of(p), load(p), type(loader(str(p))).__name__))
        p=folder/"a.txt"
        for k in ["tigger-html","tigger-ascii","bbs","wsclean","html","ascii","bad",None]:
            p.write_text(ws,encoding="utf-8")
            show("explicit"+str(k),lambda:(s.save_any([a],str(p),k),p.read_bytes()[:24],s.kind_of(p)))
        for key in ["kind","format","fmt"]:
            show(key,s.save_any,[a],p,**{key:"tigger-ascii"})
        show("load-kw",s.load,p,default_freq0=5)
        for key in ("pad","pad_spi","pad_spectra","pad_spectral_index","pad_terms"):
            show(key,s.dumps_wsclean,[a],**{key:False})
        p.write_bytes(b"\xff")
        show("decode",s.kind_of,p)
        show("bad",s.load_any,p)
        show("none",s.save_any,[a],folder/"new"/"t.lsm.html")
        show("kind-dir",s.kind_of,folder)
        p=folder/"plain.txt"
        for n,x in enumerate(["Format","format1","format ", "FormatBut", "format : foo", "FORMAT\t= Name", " "*5000+"Format = Name","foo\nFormat = x","Format=X", "  #foo\nFormat = x","Format  = x","Format = x"]):
            p.write_text(x,encoding="utf-8")
            print("start",n,s.kind_of(p))
        p=folder/"plain.sky"
        p.write_text(bbs,encoding="utf-8")
        show("sky",load,p)
        for e in [".lsm.html",".lsm.txt",".wsclean",".txt"]:
            p=folder/("saved"+e)
            def bytes_written():
                y = s.save_any([a],p)
                data = p.read_bytes()
                return type(y).__name__, y==p, data.count(b"\r\n"), data.count(b"\n"), b"\xc3\xa9" in data, data.decode("utf8").replace("\r\n","\n")=={".lsm.html":html,".wsclean":ws}.get(e,asc)
            show("bytes"+e,bytes_written)
        p=folder/"other.ext"
        show("override",lambda:s.save_any([a],p,kind="wsclean")==p)
        p=folder/"asc.lsm"
        p.write_text("#format: name ra_d dec_d i spi\nX 1 2 3 1",encoding="utf8")
        show("default",lambda:compact(s.load(p,default_freq0=5.)))
        p=folder/"m.html"
        for n,ff in enumerate([[],[None],[0],[7],[0,7],[7,8],[9,None],[None,9],[0,1,2]]):
            rows=[s.Source("x",1.,.2,3.,freq0=f) for f in ff]
            def html_default():
                s.save_any(rows,p)
                text=p.read_bytes().decode("utf-8")
                m=s.loads_html(text)
                return m.freq0,m.ra0,m.dec0,m.name,text==s.dumps_html(rows,freq0=m.freq0)
            show("saved"+str(n),html_default)
        p=folder/"saved.lsm.html"
        print("diff",[x for x in p.read_text(encoding="utf8").splitlines() if x not in html.splitlines()])
        for ext in [".lsm.txt",".sky",".wsclean","_sources.txt",".html",".TIGGER",".ascii",".bbs.txt",".model",".csv",".lsm.ascii",".list"]:
            p=folder/("more"+ext)
            p.write_text(ws,encoding="utf8")
            show("extension"+ext,s.kind_of,p)


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> readers {'.lsm.html': '<lambda>', '.html': '<lambda>', '.skymodel': 'load_bbs', '.bbs': 'load_bbs', '.wsclean': 'load_wsclean'}
#> absent.lsm.html 'tigger-html'
#> suffix .lsm.html ['tigger-html', 'tigger-html', 'tigger-html', 'tigger-html', 'tigger-html', 'tigger-html']
#> save.lsm.html (WindowsPath('<dir>/a.lsm.html'), b'<HTML><BODY mdltype=SkyM', 'tigger-html')
#> absent.HTML 'tigger-html'
#> suffix .HTML ['tigger-html', 'tigger-html', 'tigger-html', 'tigger-html', 'tigger-html', 'tigger-html']
#> save.HTML (WindowsPath('<dir>/a.HTML'), b'<HTML><BODY mdltype=SkyM', 'tigger-html')
#> absent.htm ValueError 'unknown sky-model format for <dir>\\a.htm'
#> suffix .htm ['?', '?', '?', '?', '?', '?']
#> save.htm ValueError 'unknown sky-model format for <dir>\\a.htm'
#> absent.wsclean 'wsclean'
#> suffix .wsclean ['wsclean', 'wsclean', 'wsclean', 'wsclean', 'wsclean', 'wsclean']
#> save.wsclean (WindowsPath('<dir>/a.wsclean'), b'Format = Name, Type, Ra,', 'wsclean')
#> absent.wsclean.txt 'tigger-ascii'
#> suffix .wsclean.txt ['tigger-ascii', 'tigger-ascii', 'wsclean', 'wsclean', 'tigger-ascii', 'tigger-ascii']
#> save.wsclean.txt (WindowsPath('<dir>/a.wsclean.txt'), b'#format: name ra_rad dec', 'tigger-ascii')
#> absent-sources.txt 'tigger-ascii'
#> suffix -sources.txt ['tigger-ascii', 'tigger-ascii', 'wsclean', 'wsclean', 'tigger-ascii', 'tigger-ascii']
#> save-sources.txt (WindowsPath('<dir>/a-sources.txt'), b'#format: name ra_rad dec', 'tigger-ascii')
#> absent.lsm 'tigger-ascii'
#> suffix .lsm ['tigger-ascii', 'tigger-ascii', 'tigger-ascii', 'tigger-ascii', 'tigger-ascii', 'tigger-ascii']
#> save.lsm (WindowsPath('<dir>/a.lsm'), b'#format: name ra_rad dec', 'tigger-ascii')
#> absent.lsm.txt 'tigger-ascii'
#> suffix .lsm.txt ['tigger-ascii', 'tigger-ascii', 'tigger-ascii', 'tigger-ascii', 'tigger-ascii', 'tigger-ascii']
#> save.lsm.txt (WindowsPath('<dir>/a.lsm.txt'), b'#format: name ra_rad dec', 'tigger-ascii')
#> absent.txt 'tigger-ascii'
#> suffix .txt ['tigger-ascii', 'tigger-ascii', 'wsclean', 'wsclean', 'tigger-ascii', 'tigger-ascii']
#> save.txt (WindowsPath('<dir>/a.txt'), b'#format: name ra_rad dec', 'tigger-ascii')
#> absent.skymodel 'bbs'
#> suffix .skymodel ['bbs', 'bbs', 'bbs', 'bbs', 'bbs', 'bbs']
#> save.skymodel ValueError 'bbs is read only'
#> absent.bbs 'bbs'
#> suffix .bbs ['bbs', 'bbs', 'bbs', 'bbs', 'bbs', 'bbs']
#> save.bbs ValueError 'bbs is read only'
#> absent.sky 'bbs'
#> suffix .sky ['bbs', 'bbs', 'bbs', 'bbs', 'bbs', 'bbs']
#> save.sky ValueError 'bbs is read only'
#> absent.cat ValueError 'unknown sky-model format for <dir>\\a.cat'
#> suffix .cat ['?', '?', '?', '?', '?', '?']
#> save.cat ValueError 'unknown sky-model format for <dir>\\a.cat'
#> absent.npy ValueError 'unknown sky-model format for <dir>\\a.npy'
#> suffix .npy ['?', '?', '?', '?', '?', '?']
#> save.npy ValueError 'unknown sky-model format for <dir>\\a.npy'
#> absent.DicoModel ValueError 'unknown sky-model format for <dir>\\a.DicoModel'
#> suffix .DicoModel ['?', '?', '?', '?', '?', '?']
#> save.DicoModel ValueError 'unknown sky-model format for <dir>\\a.DicoModel'
#> absent ValueError 'unknown sky-model format for <dir>\\a'
#> suffix  ['?', '?', '?', '?', '?', '?']
#> save ValueError 'unknown sky-model format for <dir>\\a'
#> sniff0 'tigger-ascii'
#> load0 ValueError 'lsm line 1: lsm line has 2 fields, format needs more'
#> sniff1 'tigger-ascii'
#> load1 [('\xe9', 0.0, 0.0, 1.0, {'freq0': 7.0, 'spi': (0.2,)})]
#> sniff2 'wsclean'
#> load2 [('\xe9', 0.0, 0.0, 1.0, {'freq0': 7.0, 'spi': (0.2,)})]
#> sniff3 'wsclean'
#> load3 [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {})]
#> sniff4 'tigger-ascii'
#> load4 ValueError 'lsm line 2: lsm line has 1 fields, format needs more'
#> sniff5 'tigger-ascii'
#> load5 []
#> sniff6 'tigger-ascii'
#> load6 ValueError 'lsm line 1: lsm line has 1 fields, format needs more'
#> sniff7 'wsclean'
#> sniff8 'wsclean'
#> sniff9 'wsclean'
#> sniff10 'wsclean'
#> sniff11 'wsclean'
#> sniff12 'wsclean'
#> sniff13 'tigger-ascii'
#> sniff14 'tigger-ascii'
#> sniff15 'wsclean'
#> sniff16 'wsclean'
#> sniff17 'wsclean'
#> sniff18 'tigger-ascii'
#> sniff19 'tigger-ascii'
#> sniff20 'tigger-ascii'
#> sniff21 'tigger-ascii'
#> sniff22 'tigger-ascii'
#> sniff23 'tigger-ascii'
#> sniff24 'wsclean'
#> sniff25 'tigger-ascii'
#> sniff26 'tigger-ascii'
#> sniff27 'tigger-ascii'
#> sniff28 'tigger-ascii'
#> sniff29 'wsclean'
#> sniff30 'wsclean'
#> bom0 ('tigger-html', [('\xe9', 0.0, 0.0, 1.0, {'freq0': 7.0, 'spi': (0.2,)})], 'Model')
#> bom1 ('tigger-ascii', [('\xe9', 0.0, 0.0, 1.0, {'freq0': 7.0, 'spi': (0.2,)})], 'list')
#> bom2 ('wsclean', [('\xe9', 0.0, 0.0, 1.0, {'freq0': 7.0, 'spi': (0.2,)})], 'list')
#> bom3 ('bbs', [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {})], 'list')
#> bom4 ('wsclean', [('\xe9', 0.0, 0.0, 1.0, {'freq0': 7.0, 'spi': (0.2,)})], 'list')
#> bom5 ('bbs', [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {})], 'list')
#> explicittigger-html (WindowsPath('<dir>/a.txt'), b'<HTML><BODY mdltype=SkyM', 'tigger-ascii')
#> explicittigger-ascii (WindowsPath('<dir>/a.txt'), b'#format: name ra_rad dec', 'tigger-ascii')
#> explicitbbs ValueError 'bbs is read only'
#> explicitwsclean (WindowsPath('<dir>/a.txt'), b'Format = Name, Type, Ra,', 'wsclean')
#> explicithtml ValueError 'html is read only'
#> explicitascii ValueError 'ascii is read only'
#> explicitbad ValueError 'bad is read only'
#> explicitNone (WindowsPath('<dir>/a.txt'), b'Format = Name, Type, Ra,', 'wsclean')
#> kind WindowsPath('<dir>/a.txt')
#> format TypeError "save_any() got an unexpected keyword argument 'format'"
#> fmt TypeError "save_any() got an unexpected keyword argument 'fmt'"
#> load-kw [Source(name='\xe9', ra=0.0, dec=0.0, i=1.0, q=0.0, u=0.0, v=0.0, freq0=7.0, spi=(0.2,), emaj=0.0, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True)]
#> pad TypeError "dumps_wsclean() got an unexpected keyword argument 'pad'"
#> pad_spi TypeError "dumps_wsclean() got an unexpected keyword argument 'pad_spi'"
#> pad_spectra 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\n\xe9,POINT,00:00:00.0000000000,+00.00.00.000000000,1.0,[0.2],true,7.0,,,\n'
#> pad_spectral_index TypeError "dumps_wsclean() got an unexpected keyword argument 'pad_spectral_index'"
#> pad_terms TypeError "dumps_wsclean() got an unexpected keyword argument 'pad_terms'"
#> decode UnicodeDecodeError "'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"
#> bad UnicodeDecodeError "'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"
#> none FileNotFoundError "[Errno 2] No such file or directory: '<dir>\\\\new\\\\t.lsm.html'"
#> kind-dir ValueError 'unknown sky-model format for <dir>'
#> start 0 wsclean
#> start 1 wsclean
#> start 2 wsclean
#> start 3 wsclean
#> start 4 wsclean
#> start 5 wsclean
#> start 6 wsclean
#> start 7 tigger-ascii
#> start 8 wsclean
#> start 9 tigger-ascii
#> start 10 wsclean
#> start 11 wsclean
#> sky [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {})]
#> bytes.lsm.html ('WindowsPath', True, 0, 13, True, False)
#> bytes.lsm.txt ('WindowsPath', True, 0, 2, True, True)
#> bytes.wsclean ('WindowsPath', True, 0, 2, True, True)
#> bytes.txt ('WindowsPath', True, 0, 2, True, True)
#> override True
#> default [('X', 0.017453292519943295, 0.03490658503988659, 3.0, {'freq0': 5.0, 'spi': (1.0,)})]
#> saved0 (None, None, None, None, True)
#> saved1 (None, None, None, None, True)
#> saved2 (None, None, None, None, True)
#> saved3 (7, None, None, None, True)
#> saved4 (7, None, None, None, True)
#> saved5 (7, None, None, None, True)
#> saved6 (9, None, None, None, True)
#> saved7 (9, None, None, None, True)
#> saved8 (1, None, None, None, True)
#> diff ['<P><A mdltype=float mdlattr="freq0" mdlval="7.0"><A>Reference frequency, Hz: 7.0</A> </A> </P>']
#> extension.lsm.txt 'tigger-ascii'
#> extension.sky 'bbs'
#> extension.wsclean 'wsclean'
#> extension_sources.txt 'wsclean'
#> extension.html 'tigger-html'
#> extension.TIGGER ValueError 'unknown sky-model format for <dir>\\more.TIGGER'
#> extension.ascii ValueError 'unknown sky-model format for <dir>\\more.ascii'
#> extension.bbs.txt 'wsclean'
#> extension.model ValueError 'unknown sky-model format for <dir>\\more.model'
#> extension.csv ValueError 'unknown sky-model format for <dir>\\more.csv'
#> extension.lsm.ascii ValueError 'unknown sky-model format for <dir>\\more.lsm.ascii'
#> extension.list ValueError 'unknown sky-model format for <dir>\\more.list'
