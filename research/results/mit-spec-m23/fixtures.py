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
    from hashlib import sha256
    import io
    import math
    import pickle
    import numpy as np
    from snel.formats import sky as s
    from snel.formats import cli, killms
    np.set_printoptions(precision=17)
    detail = "--detail" in sys.argv
    centre = (5.14617966,-1.11198611)
    phase_ra, phase_dec = centre
    arc = math.radians(1/60)
    h = "#format: name ra_h ra_m ra_s dec_d dec_m dec_s i emaj_s emin_s pa_d freq0 spi"
    ws = "Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency='1e9', MajorAxis, MinorAxis, Orientation\n"
    # Inline sky data from the surviving tests. No tests are imported or run.
    inputs = {
        "lsm": (s.loads,
            "#format: name ra_h ra_m ra_s dec_d dec_m dec_s i i_err emaj_s emin_s pa_d "
            "freq0 spi spi_err spi2 spi2_err spi3 spi3_err spi4 spi4_err\n"
            "A0 19 39 25.03 -63 42 45.7 15.0 -4e-06 0.0 0.0 0.0 1300000000.0 -0.1 1e-5 -0.6 4e-5 -0.04 -3e-4 -0.55 -1e-3\n"
            "# a comment\n\n"
            "G1 19 37 32.09 -63 35 59.49 0.01 7e-05 12.0 4.0 54.0 1300000000.0 -3.1 0.03 0.0 9999.0 0.0 9999.0 0.0 9999.0\n"
            "Z0 00 00 0.0 -0 30 0.0 1.0 0.0 0.0 0.0 0.0 1300000000.0 0.0 9999.0 0.0 9999.0 0.0 9999.0 0.0 9999.0"),
        "default": (s.loads, "S1 1 0 0 -10 0 0 2.0 0.1 0.2 0.3 -0.7 0 0 0 0 1.4e9\n"),
        "extra": (s.loads, "#format: name ra_d dec_d i tag\nX 10.0 -20.0 1.5 calibrator\n"),
        "dfio": (s.loads, h+" spi2\n"
            "A0 19 39 25.03 -63 42 45.7 15.0 0.0 0.0 0.0 1300000000.0 -0.1 -0.6\n"
            "G1 19 37 32.09 -63 35 59.49 0.01 12.0 4.0 54.0 1300000000.0 -3.1 0.0\n"),
        "bbs": (s.loads_bbs,
            "FORMAT = Name, Type, Patch, Ra, Dec, I, ReferenceFrequency='1e9', SpectralIndex='[]', MajorAxis, MinorAxis, Orientation\n"
            " , , P1, 19:39:25.0, -63.42.45.7\n"
            "s1, GAUSSIAN, P1, 19:39:25.0, -63.42.45.7, 2.0, , [-0.7, 0.1], 36.0, 18.0, 90.0\n"),
        "bom": (s.loads, h+"\nA0 19 39 25.03 -63 42 45.7 15.0 0.0 0.0 0.0 1300000000.0 -0.1\n"
            "A1 19 39 20.00 -63 40 00.0 2.0 10.0 5.0 30.0 1300000000.0 -0.7\n"),
        "bom-bbs": (s.loads_bbs, "FORMAT = Name, Type, Ra, Dec, I, ReferenceFrequency='1.3e9', SpectralIndex='[]'\n"
            "A0, POINT, 19:39:25.03, -63.42.45.7, 15.0, 1.3e9, [-0.1]\n"),
        "locale": (s.loads_wsclean,
            "Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency='1000000000.0'\n"
            "J0408-6545\u00e9,POINT,04:08:20.0,-65.45.09.0,1.0,[],true,1000000000.0\n"),
        "flat": (s.loads_wsclean, ws+"s0,POINT,0:0:0,0.0.0,1,[],true,0,,,\n"),
        "field": (s.loads, "#format: name ra_d dec_d i\nX 1 2 3\n"),
        "calmodels": (s.loads_wsclean,s.dumps_wsclean([
            s.Source("A",5.1462,-1.11199,12.,freq0=1.3e9,spi=(-.1,-.6)),
            s.Source("B",5.1440,-1.11150,.02,freq0=1.3e9,spi=(-1.,),emaj=3e-5,emin=1e-5,pa=.4)])),
        "pol": (lambda t:s.loads_html(t).sources,s.dumps_html([s.Source("P",5.1,-1.1,1.,q=.1)])),
        "deferred": (s.loads_wsclean,s.dumps_wsclean([s.Source("A",5.1462,-1.11199,8.,freq0=1.3e9,spi=(-.5,))])),
    }
    rows = {k:f(text) for k,(f,text) in inputs.items()}
    rows["campaign"] = [s.Source("A0",phase_ra+1e-7,phase_dec-1e-5,15.,freq0=1.3e9,spi=(-.1,-.6)),
                        s.Source("P1",phase_ra+12*arc,phase_dec+3*arc,.03,freq0=1.3e9,spi=(-.9,)),
                        s.Source("G1",phase_ra-20*arc,phase_dec+8*arc,.002,freq0=1.3e9,spi=(-3.,),
                                 emaj=math.radians(6/3600),emin=math.radians(5/3600),pa=math.radians(54))]
    rows["ordinary"] = s.loads_wsclean(ws+"n,GAUSSIAN,-0:3:0,-00.30.00,1,[1,2],false,2,3,2,1\n")
    errors = [
        (s.loads,t) for t in ["#format: name ra_d dec_d\nX 1 2\n",
        "#format: name ra_d dec_d i spi\nX 1 2 3 -0.7\n",
        "#format: name ra_d dec_d i\nX 1 2\n", "#format: name name ra_d dec_d i\nX X 1 2 3\n"]
    ] + [(s.loads_wsclean,ws+t+"\n") for t in ["s0,POINT,0:0:0,0.0.0,1,[-0.7],true,0,,,",
        "s0,POINT,0:0:0,0.0.0,1,[-0.7],true,nan,,,","s0,GAUSSIAN,0:0:0,0.0.0,1,[],true,1e9,-10,5,0",
        "s0,GAUSSIAN,0:0:0,0.0.0,1,[],true,1e9,10,nan,0"]]
    errors.append((s.loads_html,'<HTML><BODY mdltype=SkyModel><TR mdltype=Source ><TD mdltype=str mdlval="unknown()"></TD></TR></BODY></HTML>'))
    for n,(f,t) in enumerate(errors):
        show("invalid"+str(n),f,t)
    for n,t in enumerate(["s0 0 0 0 0 0 0 1 -0.7 0","s0 0 0 0 0 0 0 1 -0.7 -1e9","s0 0 0 0 0 0 0 1 -3 2"]):
        cols=s.parse_format("name ra_h ra_m ra_s dec_d dec_m dec_s i "+("spi freq0" if n<2 else "emaj_s emin_s"))
        show("bad-line"+str(n),s.parse_line,t,cols)


    def table(sources):
        data = s.components(sources,centre)
        return tuple((k,v.dtype.str,v.shape,v.tobytes().hex()) for k,v in data.items())


    def digest(x):
        return sha256(ascii(x).encode("ascii")).hexdigest()


    def changes(a,b):
        if len(a)!=len(b):
            return "length"
        return ",".join(sorted({k for x,y in zip(a,b) for k in vars(x)
                                if getattr(x,k)!=getattr(y,k)})) or "-"


    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=Path(__file__).resolve().parent) as root:
        folder = Path(root)
        def pathcheck(label,text,ext,src):
            p=folder/(label+ext)
            for enc in ("utf-8","utf-8-sig"):
                p.write_bytes(text.encode(enc))
                assert table(s.load_any(p))==table(src)
            if "--tigger" in sys.argv and ext==".lsm.html":
                import Tigger
                p.write_bytes(text.encode("utf-8"))
                model=Tigger.load(str(p))
                for x in model.sources:
                    spec=x.spectrum
                    print("Tigger",label,ascii((x.name,x.pos.ra,x.pos.dec,x.flux.I,
                          getattr(x.flux,"Q",0.),getattr(x.flux,"U",0.),getattr(x.flux,"V",0.),
                          None if x.shape is None else (x.shape.ex,x.shape.ey,x.shape.pa),
                          None if spec is None else (spec.freq0,spec.spi))))
        for label,src in rows.items():
            t=table(src)
            if label in inputs:
                f,text=inputs[label]
                ext={s.loads:".lsm",s.loads_bbs:".bbs",s.loads_wsclean:".txt"}.get(f,".html")
                pathcheck(label,text,ext,src)
            records=[(label,ascii(src),t)]
            diffs=[]
            for ext,text,f in [(".lsm.html",s.dumps_html(src,freq0=1.3e9),lambda t:s.loads_html(t).sources),
                               (".lsm.txt",s.dumps_ascii(src),s.loads),(".wsclean",s.dumps_wsclean(src),s.loads_wsclean)]:
                back=f(text)
                out=table(back)
                pathcheck(label,text,ext,back)
                records.append((ext,text.encode("utf8").hex(),ascii(back),out))
                diffs.append(("=" if t==out else "!")+changes(src,back))
            print(label,len(src),digest(records),*diffs)
            if detail:
                print("records",ascii(records))
        p=folder/"df.lsm.html"
        p.write_text(s.dumps_html(rows["dfio"]),encoding="utf-8")
        q=folder/"df.wsclean"
        print("cli",cli.detect(p),cli.convert(p,q),cli.summary(q)["components"])
        cat=s.clustercat_from_sources(rows["dfio"],(5.146,-1.112))
        p=folder/"a.npy"
        s.write_clustercat(p,cat)
        buf=io.BytesIO()
        np.save(buf,cat,allow_pickle=False)
        print("cluster",p.read_bytes()==buf.getvalue(),s.read_clustercat(p).tobytes()==cat.tobytes(),sha256(p.read_bytes()).hexdigest())
        good={"Type":"HMP","Comp":{(1,2):np.arange(3.)},"RefFreq":np.float64(1e9)}
        p=folder/"m.DicoModel"
        p.write_bytes(pickle.dumps(good,protocol=4))
        d=s.load_dicomodel(p)
        print("dico",s.dicomodel_summary(d), d["Comp"][(1,2)].tobytes()==good["Comp"][(1,2)].tobytes())
        rng=np.random.default_rng(3)
        cat=np.zeros(1,s.CLUSTERCAT_DTYPE)
        for half in range(2):
            p=folder/f"h{half}.npz"
            gains=(np.eye(2)+.1*rng.standard_normal((2,1,3,1,2,2))).astype(np.complex64)
            dom=np.array([[1e9+half*2**20,1e9+(half+1)*2**20]])
            killms.write(p,killms.make_sols([0.,1.],[1.,2.],gains),["m000","m001","m002"],cat,dom,beam_times=[0.,2.])
            with np.load(p,allow_pickle=False) as z:
                print("killms",half,z.files,[(k,z[k].dtype==cat.dtype,z[k].tobytes()==cat.tobytes()) for k in z.files if "cat" in k.lower()])
            result=killms.read(p)
            print("read",type(result).__name__,result["ClusterCat"].dtype==cat.dtype,result["ClusterCat"].tobytes()==cat.tobytes(),result["SourceCatSub"].shape)


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> invalid0 ValueError 'lsm line 2: lsm format lacks the flux column i'
#> invalid1 ValueError "lsm line 2: source 'X' has a spectral index but no freq0"
#> invalid2 ValueError 'lsm line 2: lsm line has 3 fields, format needs more'
#> invalid3 ValueError "duplicate lsm column 'name'"
#> invalid4 ValueError "WSClean line 2: source 's0' has a spectral index and freq0 0.0; the reference frequency must be positive and finite"
#> invalid5 ValueError "WSClean line 2: source 's0' has a spectral index and freq0 nan; the reference frequency must be positive and finite"
#> invalid6 ValueError "WSClean line 2: source 's0' has emaj -4.8481368110953604e-05; a Gaussian axis (FWHM) must be finite and not negative"
#> invalid7 ValueError "WSClean line 2: source 's0' has emin nan; a Gaussian axis (FWHM) must be finite and not negative"
#> invalid8 ValueError 'malformed node or string on line 1: <ast.Call object at <address>>'
#> bad-line0 ValueError "lsm: source 's0' has a spectral index and freq0 0.0; the reference frequency must be positive and finite"
#> bad-line1 ValueError "lsm: source 's0' has a spectral index and freq0 -1000000000.0; the reference frequency must be positive and finite"
#> bad-line2 ValueError "lsm: source 's0' has emaj -1.454441043328608e-05; a Gaussian axis (FWHM) must be finite and not negative"
#> lsm 3 26727c853ebf824521f43f0e8d8edc61c4492c818e798bdcdf9ee682fbb97513 !errors,freq0 =errors !errors,ra
#> default 1 a6a4aa8a362aa0b12d01c61f086bf449fefceb4cc08a34b17a9952ccf7b8f03a =extra =extra =extra,q,u,v
#> extra 1 16e53b14fdb55fde53889b449c6fa97fce6a13323f9af70ded8164c1fe619dda =- =extra,freq0 =extra,freq0
#> dfio 2 96e2bfa413ac5a7d0c0dbf078f80588557b5423bea0412093cf3256e68fdd6a6 =- =- !ra
#> bbs 1 832b81f1a4bb4dd315e86570d67d43bc5ed977e6aedd9b287e324ea6c4ccda2f =- =extra !extra,ra
#> bom 2 4c3ba9d2b83f74be3f6c8a2a4c6829126eb2859b771fd3ae31dc3c098aada4f7 =- =- !dec,emaj,emin,ra
#> bom-bbs 1 b9c3cd2cd2b87121e7aec8716d678cbe572ab78e66fecc57f2eb7f3d9460769c =- =- !ra
#> locale 1 96a1467f4838802339eb42ce1e9e279cfd1a95ac8a112e36452e73a23867de10 !freq0 =- =-
#> flat 1 5a8c7b20eecac34bdb3ef10526ba1bcb5b66028ab5f2bdbdec728c446648ca44 =freq0 =- =-
#> field 1 be33308b312468210bb1b1583ed6bddb7dc69c85e45a34755a4154d0e148c887 =- =freq0 =freq0
#> calmodels 2 685cd96f32a75733b5844e58850abedc3501806edb78f3680ff2929c0c482712 =- =- =-
#> pol 1 b16072c8ddbccafc9cb3e477a3c3f08d77aaf261f735717aabca8064b1dd06c1 =- =freq0 !dec,freq0,q,ra
#> deferred 1 e2f8e3e56ffee84df87b36dce98f6ce0018e446f1d30e75650b61891b8b3e81a =- =- =-
#> campaign 3 69866168fec7b5de0cd93a2250864a23b9f0424a520083f49c97f71949f5a861 =- =- !dec,ra
#> ordinary 1 98ee46a453d6f26f8e0ca4cb44da1c60d3b83611a379943ea705b208c476b7e5 !log_si !log_si !ra
#> cli tigger-html {'from': 'tigger-html', 'to': 'wsclean', 'sources': 2} 2
#> cluster True True 4d056c3c8fa3bfd10ffe13dfed969519d4abfb266a7185073917a87ebe958fac
#> dico {'type': 'HMP', 'ref_freq': 1000000000.0, 'model_shape': [], 'components': 1, 'keys': ['Comp', 'RefFreq', 'Type']} True
#> killms 0 ['MSName', 'MSNameTime0', 'Sols', 'StationNames', 'SkyModel', 'ClusterCat', 'SourceCatSub', 'ModelName', 'FreqDomains', 'BeamTimes'] [('ClusterCat', True, True), ('SourceCatSub', True, False)]
#> read dict True True (0,)
#> killms 1 ['MSName', 'MSNameTime0', 'Sols', 'StationNames', 'SkyModel', 'ClusterCat', 'SourceCatSub', 'ModelName', 'FreqDomains', 'BeamTimes'] [('ClusterCat', True, True), ('SourceCatSub', True, False)]
#> read dict True True (0,)
