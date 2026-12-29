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
    import math
    import numpy as np
    from snel.formats import sky as s
    rng = np.random.default_rng(29623)


    def compare(label, actual, tests):
        b = np.asarray(actual,dtype="<f8").tobytes()
        matches = [k for k,v in tests.items() if b == np.asarray(v,dtype="<f8").tobytes()]
        print(label,len(actual),matches)
        if label in ("pa-degree","arcsec"):
            print("counts",{k:int(np.sum(np.array(v)!=actual)) for k,v in tests.items()})


    def trios():
        return [(int(rng.integers(1,24)), int(rng.integers(1,60)),round(rng.uniform(0.,60.),8))
                for _ in range(80)]


    hs,ds = trios(),trios()
    def coord_candidates(triples,scale):
        R = math.radians
        tests = {}
        for a,b,c in triples:
            for k,d in {"left":a+b/60+c/3600, "right":a+(b/60+c/3600), "nested":a+(b+c/60)/60,
                        "total":(a*3600+b*60+c)/3600, "minutes":(a*60+b+c/60)/60}.items():
                for j,v in {"rad":R(d*scale), "factor":d*R(scale), "radfirst":R(d)*scale,
                            "pi": d*math.pi/(180/scale), "half": d/(180/scale)*math.pi}.items():
                    tests.setdefault(k+"."+j,[]).append(v)
            for tag,first in (("whole",(a*3600+b*60+c)*scale),("frac", (a*3600+b*60)*scale+c*scale)):
                for j,v in {"r":R(first)/3600,"pi":first*math.pi/648000,"d":first/3600*(math.pi/180),
                            "fac":first*(math.pi/648000), "pm":first/648000*math.pi}.items():
                    tests.setdefault(tag+"."+j,[]).append(v)
            for i,d in enumerate([a*scale+b*scale/60+c*scale/3600,(a+b/60)*scale+c*scale/3600,
                                  (a*60+b+c/60)*scale/60,a*scale+(b*60+c)*scale/3600]):
                tests.setdefault("scaled"+str(i),[]).append(R(d))
            for j,x in enumerate([(a+b/60+c/3600)*scale,(a*3600+b*60+c)*scale/3600, (a*3600+b*60+c)/(3600/scale)]):
                for op,z in enumerate((x*math.pi/180,x/180*math.pi,x/(180/math.pi))):
                    tests.setdefault(f"X{j}-{op}",[]).append(z)
            t = a*3600+b*60+c
            z=180/scale
            for i,y in enumerate([a/z+b/(z*60)+c/(z*3600), a/z+(b+c/60)/(z*60),
                                  a/z+(b/(z*60)+c/(z*3600)), (a*60+b+c/60)/(z*60),
                                  a/z+(b*60+c)/(z*3600), a/z+(b/60+c/3600)/z,
                                  (a+b/60)/z+c/(z*3600), (a+(b*60+c)/3600)/z,
                                  ((a*60+b)*60+c)/60/60/z, (a*60+b+c/60)/60/z]):
                tests.setdefault("parts"+str(i),[]).append(y*math.pi)
            for i,y in enumerate([(a*math.pi/z+b*math.pi/(z*60))+c*math.pi/(z*3600),
                                  math.pi*a/z+math.pi*(b+c/60)/(z*60),
                                  float((np.longdouble(a)+np.longdouble(b)/60+np.longdouble(c)/3600)*math.pi/z),
                                  float((np.longdouble(a)+np.longdouble(b)/60+np.longdouble(c)/3600)*np.arccos(np.longdouble(-1))/z),
                                  (a*3600+b*60+c)/3600/z*math.pi,
                                  math.pi/z*(a+(b*60+c)/3600),
                                  (a+b/60+c/3600)*math.pi/z]):
                tests.setdefault("test"+str(i),[]).append(y)
            for k,v in {"sec":t*R(scale/3600),"seconds":R(t*scale/3600),"time":R(t/(3600/scale)),
                        "sum":R(a*scale)+R(b*scale/60)+R(c*scale/3600),"ratio":t*math.pi/(648000/scale),
                        "mul":t/(648000/scale)*math.pi,"sep":R(a*scale)+b*R(scale/60)+c*R(scale/3600)}.items():
                tests.setdefault(k,[]).append(v)
        return tests


    ascii_data = "#format: name ra_h ra_m ra_s dec_d dec_m dec_s i emaj_s emin_m pa_d\n"
    cat = "Format = Name, Type, Ra, Dec, I, MajorAxis, MinorAxis, Orientation\n"
    for h,d in zip(hs,ds):
        ascii_data += "x "+" ".join(map(str,(*h,*d,1,h[2],d[2],h[2])))+"\n"
        cat += "x,GAUSSIAN,"+":".join(map(str,h))+","+".".join(map(str,d))+f",1,{h[2]},{d[2]},{h[2]}\n"
    for f,t in ((s.loads,ascii_data),(s.loads_wsclean,cat),(s.loads_bbs,cat)):
        rows = f(t)
        print(f.__name__, hs[0], ds[0], rows[0].ra, rows[0].dec)
        for axis, seq, fact in [("ra",hs,15),("dec",ds,1)]:
            mismatches = sorted((sum(getattr(r,axis)!=b for r,b in zip(rows,v)),k) for k,v in coord_candidates(seq,fact).items())
            print(axis,mismatches[:6])
        compare("ra", [r.ra for r in rows],coord_candidates(hs,15))
        compare("dec", [r.dec for r in rows],coord_candidates(ds,1))
        for attr,xs,k in (("emaj",hs,3600),("emin",ds,60 if f==s.loads else 3600),("pa",hs,1)):
            x = np.array([c for a,b,c in xs])
            compare(attr, [getattr(r,attr) for r in rows],
                    {"unit":x*math.radians(1/k),"divide":np.radians(x/k),"last":np.radians(x)/k,
                     "dividepi":x/(k*180/math.pi),"unit2":x*(math.pi/(k*180))})
    ra = rng.uniform(-7.,7.,900)
    dec = rng.uniform(-1.5,1.5,900)
    ra0,dec0=.321,-.765
    l,m = s.direction_cosines(ra,dec,ra0,dec0)
    u,v,w = np.cos(dec),np.sin(dec),np.cos(ra-ra0)
    a,b = math.cos(dec0),math.sin(dec0)
    compare("l",l,{"d":u*np.sin(ra-ra0)})
    compare("m",m,{"first":v*a-u*b*w,"last":v*a-u*(b*w),"mid":v*a-u*w*b})
    p = [s.Source("n",float(r),float(d),1.,emaj=float(abs(d)),emin=1.,pa=float(d)) for r,d in zip(ra,dec)]
    data = [r.split(",") for r in s.dumps_wsclean(p).splitlines()[1:]]
    x = abs(dec)
    compare("pa-degree",[float(r[-1]) for r in data],{"python":[math.degrees(float(t)) for t in dec],"deg":np.degrees(dec),"step":dec*180/math.pi,"divide":dec/(math.pi/180),"first":dec/math.pi*180})
    print("shape",data[0],x[0],math.degrees(x[0])*3600,x[0]/math.radians(1/3600))
    for i,r in enumerate(data):
        if float(r[-3])!=math.degrees(x[i])*3600:
            print("first",i,r,repr(x[i].item()),math.degrees(x[i])*3600, x[i].item()/math.radians(1/3600))
            break
    for i,r in enumerate(data):
        if float(r[-3])!=x[i].item()/math.radians(1/3600):
            print("unitmiss",i,r,repr(x[i].item()),math.degrees(x[i])*3600, x[i].item()/math.radians(1/3600))
            break
    compare("arcsec", [float(row[-3]) for row in data],
            {"python":[math.degrees(float(t))*3600 for t in x],"deg":np.degrees(x)*3600,"unit":x/math.radians(1/3600),"byrad":x*(180*3600/math.pi),"rad":np.degrees(x*3600),"muldeg":x*180/math.pi*3600,"rdeg":x*(180/math.pi)*3600,
             "x":x*180*3600/math.pi,"y":x*3600*180/math.pi, "z":x*3600/math.pi*180,
             "df":x/(math.pi/648000),"mf":x/(math.pi/180/3600),"m1":x*(180*3600)/math.pi,"m2":x*180/math.pi*60*60, "m3":x/math.pi*(180*3600), "m4":x/(math.pi/180)*60*60,"m5":np.degrees(x)*60*60,"m6":x*3600*180/math.pi,"step":x*180/math.pi*3600,"ratio":x*648000/math.pi,
             "degrees":x/(math.pi/180)*3600,"degscale":x*((180/math.pi)*3600), "inv":x/math.pi*180*3600,
             "frac":x/math.pi*648000,"other":x*3600/(math.pi/180)})
    for k,factor,angles,n in ((2,15,ra,10),(3,1,abs(dec),9)):
        samples = [(r[k].lstrip("+-").split(":" if k==2 else ".",2)) for r in data]
        print("text",samples[:3])
        candidates = {}
        for i,r in enumerate(angles):
            r = float(r)
            # Vary angular unit, wrap point and where the seconds are rounded.
            for label,t in [("rad",r%(2*math.pi)),("raw",r)]:
                for key,y in {"deg":math.degrees(t)/factor,"h":t*(180/factor)/math.pi,
                              "direct":t*((180/factor)/math.pi),"pi":t/math.pi*(180/factor),
                              "unit":t/math.radians(factor)}.items():
                    for op,z in {"seconds":(y*3600)%60,"minutes":(y*60%1)*60,
                                 "split":(y%1*60%1)*60, "rest":(y%1*3600)%60}.items():
                        candidates.setdefault((label,key,op),[]).append(f"{z:0{n+3}.{n}f}")
        diff = sorted((sum(i!=r[2] for i,r in zip(out,samples)),k) for k,out in candidates.items())
        print("sec",k,[d for d in diff if d[0]==0][:10] or diff[:5])
    x = rng.uniform(.2,4.,80)
    for log in (True,False):
        p = s.Source("X",1.,2.,3.,freq0=1.,spi=(.3,.5,-.7,.9),log_si=log)
        z = np.log(x) if log else x-1
        terms = p.spi
        tests = {"power":sum(c*z**(i if log else i+1) for i,c in enumerate(terms)),
                 "horner":np.polynomial.polynomial.polyval(z,terms if log else (0.,*terms)),
                 "i-first":sum((c*z**(i if log else i+1) for i,c in enumerate(terms)),0. if log else p.i)}
        compare("flux"+str(log),p.flux(x),{k:(p.i*x**v if log else v if k=="i-first" else p.i+v) for k,v in tests.items()})
        if log:
            e = np.log(x)
            poly = .3+.5*e-.7*e**2+.9*e**3
            bymul = .3+.5*e-.7*e*e+.9*e*e*e
            withpow = .3+.5*e-.7*(e*e)+.9*(e*e*e)
            horner = .3+e*(.5+e*(-.7+e*.9))
            tests = {}
            for j,b in enumerate((poly,bymul,withpow,horner)):
                tests["power"+str(j)] = 3*np.power(x,b)
                tests["exp"+str(j)] = 3*np.exp(e*b)
            tests["log-series"] = 3*np.exp(.3*e+.5*e**2-.7*e**3+.9*e**4)
            compare("exponents",p.flux(x),tests)
            print("close",[(k,np.sum(v!=p.flux(x)).item()) for k,v in tests.items()])
            for n in range(1,5):
                p.spi=terms[:n]
                b=sum(c*z**i for i,c in enumerate(p.spi))
                print("short",n, (p.flux(x)!=3*x**b).sum(), (p.flux(x)!=3*np.exp(b*e)).sum())
    for t in (1.,-1.,-0.,0.,1e-15, math.pi*2-1e-15, math.pi/12-1e-15,math.radians(12)-1e-15):
        print("edge",t,s.dumps_wsclean([s.Source("",t,t,1,spi=(1,2))]).splitlines()[1])
    for axis,ix,scale in (("pa",-1,1),("maj",-3,3600)):
        x=dec if scale==1 else abs(dec)
        out=np.array([float(r[ix]) for r in data])
        nominal=np.degrees(x)*scale
        miss=out!=nominal
        for key,y in [("nominal",nominal),("out",out)]:
            print(axis,key,np.sum(np.radians(y/scale)!=x),np.sum((np.radians(y/scale)!=x)&miss))
        print("shift",np.unique((out-nominal)/np.spacing(nominal),return_counts=True))
        print("first3",list(zip(x[miss][:3],nominal[miss][:3],out[miss][:3])))
        for sign in [-1,1]:
            v=np.nextafter(nominal,sign*np.inf)
            print(sign, np.sum((v==out)&miss),np.sum((np.radians(v/scale)==x)&~miss&(np.radians(nominal/scale)!=x)))
        for d in (1,2,3):
            choices = [nominal]
            lo=hi=nominal
            for _ in range(d):
                lo=np.nextafter(lo,-np.inf)
                hi=np.nextafter(hi,np.inf)
                choices.extend((lo,hi))
            matches=[np.radians(y/scale)==x for y in choices]
            compare(axis+"-nearest-"+str(d),out,{"down-first":np.select(matches,choices,nominal),
                                                "up-first":np.select(matches[::-1],choices[::-1],nominal)})
    for x in ("A B", "A,B", "#X","a\nb", "é"):
        show("wsname"+ascii(x),s.dumps_wsclean,[s.Source(x,0.,0.,1.)])
    for t in (1.,2.,.1,10.,20.,-2.):
        src=s.Source("x",0.,0.,t,q=.01,freq0=3.,spi=(.2,-.5,.9,-1.))
        v=rng.uniform(.1,5.,80)
        z=np.log(v/3.)
        compare("spectral-"+str(t),src.flux(v),
                {"ln-exp":t*np.exp(sum(b*z**(i+1) for i,b in enumerate(src.spi)))})
    print("summary-test")
    for vals in [[1e16]+[1.]*100+[-1e16],rng.standard_normal(50).tolist()]:
        v=s.summary([s.Source("x",0.,0.,i) for i in vals])
        print(v["total_flux_jy_at_freq0"],"numpy",float(np.sum(vals)),"python",sum(vals))


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> loads (1, 56, 10.51642107) (8, 55, 37.2471521) 0.5069102588000123 0.15580577092536552
#> ra [(0, 'left.rad'), (11, 'X0-2'), (20, 'right.rad'), (21, 'nested.rad'), (26, 'scaled1'), (26, 'scaled3')]
#> dec [(0, 'left.factor'), (0, 'left.rad'), (0, 'left.radfirst'), (0, 'scaled0'), (0, 'scaled1'), (6, 'X0-2')]
#> ra 80 ['left.rad']
#> dec 80 ['left.rad', 'left.factor', 'left.radfirst', 'scaled0', 'scaled1']
#> emaj 80 ['unit', 'unit2']
#> emin 80 ['unit', 'unit2']
#> pa 80 ['unit', 'divide', 'last', 'unit2']
#> loads_wsclean (1, 56, 10.51642107) (8, 55, 37.2471521) 0.5069102588000122 0.15580577092536552
#> ra [(0, 'parts0'), (19, 'parts1'), (19, 'parts2'), (19, 'parts4'), (19, 'parts5'), (21, 'parts6')]
#> dec [(0, 'parts0'), (16, 'parts1'), (16, 'parts2'), (16, 'parts5'), (17, 'parts4'), (22, 'parts3')]
#> ra 80 ['parts0']
#> dec 80 ['parts0']
#> emaj 80 ['divide']
#> emin 80 ['divide']
#> pa 80 ['unit', 'divide', 'last', 'unit2']
#> loads_bbs (1, 56, 10.51642107) (8, 55, 37.2471521) 0.5069102588000123 0.15580577092536552
#> ra [(0, 'left.rad'), (11, 'X0-2'), (20, 'right.rad'), (21, 'nested.rad'), (26, 'scaled1'), (26, 'scaled3')]
#> dec [(0, 'left.factor'), (0, 'left.rad'), (0, 'left.radfirst'), (0, 'scaled0'), (0, 'scaled1'), (6, 'X0-2')]
#> ra 80 ['left.rad']
#> dec 80 ['left.rad', 'left.factor', 'left.radfirst', 'scaled0', 'scaled1']
#> emaj 80 ['divide']
#> emin 80 ['divide']
#> pa 80 ['unit', 'divide', 'last', 'unit2']
#> l 900 ['d']
#> m 900 ['first']
#> pa-degree 900 []
#> counts {'python': 46, 'deg': 46, 'step': 228, 'divide': 52, 'first': 253}
#> shape ['n', 'GAUSSIAN', '12:53:33.2402029392', '-65.49.45.065058851', '1.0', '[]', 'true', '0.0', '236985.06505885068', '206264.80624709636', '-65.82918473856964'] 1.1489360175916428 236985.06505885068 236985.06505885068
#> first 12 ['n', 'GAUSSIAN', '16:57:27.9110374029', '+60.02.00.058344642', '1.0', '[]', 'true', '0.0', '216120.05834464225', '206264.80624709636', '60.0333495401784'] 1.047779610476737 216120.05834464222 216120.05834464225
#> unitmiss 9 ['n', 'GAUSSIAN', '13:04:41.4636851962', '+28.11.15.747809745', '1.0', '[]', 'true', '0.0', '101475.74780974537', '206264.80624709636', '28.18770772492927'] 0.49196830838985584 101475.74780974537 101475.74780974536
#> arcsec 900 []
#> counts {'python': 45, 'deg': 45, 'unit': 224, 'byrad': 236, 'rad': 282, 'muldeg': 201, 'rdeg': 45, 'x': 374, 'y': 362, 'z': 374, 'df': 224, 'mf': 224, 'm1': 321, 'm2': 349, 'm3': 329, 'm4': 258, 'm5': 240, 'm6': 362, 'step': 201, 'ratio': 321, 'degrees': 60, 'degscale': 236, 'inv': 234, 'frac': 329, 'other': 287}
#> text [['12', '53', '33.2402029392'], ['23', '39', '57.9804496676'], ['10', '53', '13.0350423214']]
#> sec 2 [(0, ('rad', 'h', 'rest')), (0, ('rad', 'h', 'split'))]
#> text [['65', '49', '45.065058851'], ['56', '21', '00.491631940'], ['09', '29', '43.336609243']]
#> sec 3 [(0, ('rad', 'h', 'rest')), (0, ('rad', 'h', 'split')), (0, ('raw', 'h', 'rest')), (0, ('raw', 'h', 'split'))]
#> fluxTrue 80 []
#> exponents 80 ['log-series']
#> close [('power0', 31), ('exp0', 26), ('power1', 33), ('exp1', 26), ('power2', 33), ('exp2', 25), ('power3', 27), ('exp3', 23), ('log-series', 0)]
#> short 1 7 0
#> short 2 19 9
#> short 3 24 23
#> short 4 31 26
#> fluxFalse 80 ['power']
#> edge 1.0 ,POINT,03:49:10.9870831398,+57.17.44.806247096,1.0,[1.0,2.0],true,0.0,,,
#> edge -1.0 ,POINT,20:10:49.0129168602,-57.17.44.806247096,1.0,[1.0,2.0],true,0.0,,,
#> edge -0.0 ,POINT,00:00:00.0000000000,-00.00.00.000000000,1.0,[1.0,2.0],true,0.0,,,
#> edge 0.0 ,POINT,00:00:00.0000000000,+00.00.00.000000000,1.0,[1.0,2.0],true,0.0,,,
#> edge 1e-15 ,POINT,00:00:00.0000000000,+00.00.00.000000000,1.0,[1.0,2.0],true,0.0,,,
#> edge 6.283185307179585 ,POINT,00:00:00.0000000000,+360.00.00.000000000,1.0,[1.0,2.0],true,0.0,,,
#> edge 0.2617993877991484 ,POINT,01:00:00.0000000000,+15.00.00.000000000,1.0,[1.0,2.0],true,0.0,,,
#> edge 0.20943951023931856 ,POINT,00:48:00.0000000000,+12.00.00.000000000,1.0,[1.0,2.0],true,0.0,,,
#> pa nominal 122 46
#> pa out 76 0
#> shift (array([-1.,  0.]), array([ 46, 854]))
#> first3 [(np.float64(0.3394087285054055), np.float64(19.446687673261334), np.float64(19.44668767326133)), (np.float64(-0.7886416947910432), np.float64(-45.18584065957118), np.float64(-45.18584065957117)), (np.float64(-0.6628359716751898), np.float64(-37.97770368644136), np.float64(-37.97770368644135))]
#> -1 21 0
#> 1 25 0
#> pa-nearest-1 900 ['down-first']
#> pa-nearest-2 900 ['down-first']
#> pa-nearest-3 900 ['down-first']
#> maj nominal 194 45
#> maj out 149 0
#> shift (array([-2., -1.,  0.,  1.]), array([  4,  39, 855,   2]))
#> first3 [(np.float64(1.047779610476737), np.float64(216120.05834464222), np.float64(216120.05834464225)), (np.float64(0.3394087285054055), np.float64(70008.0756237408), np.float64(70008.07562374079)), (np.float64(1.019799934975817), np.float64(210348.83599858836), np.float64(210348.83599858833))]
#> -1 39 0
#> 1 2 0
#> maj-nearest-1 900 []
#> maj-nearest-2 900 ['down-first']
#> maj-nearest-3 900 ['down-first']
#> wsname'A B' 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\nA B,POINT,00:00:00.0000000000,+00.00.00.000000000,1.0,[],true,0.0,,,\n'
#> wsname'A,B' ValueError "source name 'A,B' contains a comma"
#> wsname'#X' 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\n#X,POINT,00:00:00.0000000000,+00.00.00.000000000,1.0,[],true,0.0,,,\n'
#> wsname'a\nb' 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\na\nb,POINT,00:00:00.0000000000,+00.00.00.000000000,1.0,[],true,0.0,,,\n'
#> wsname'\xe9' 'Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation\n\xe9,POINT,00:00:00.0000000000,+00.00.00.000000000,1.0,[],true,0.0,,,\n'
#> spectral-1.0 80 ['ln-exp']
#> spectral-2.0 80 ['ln-exp']
#> spectral-0.1 80 ['ln-exp']
#> spectral-10.0 80 ['ln-exp']
#> spectral-20.0 80 ['ln-exp']
#> spectral--2.0 80 ['ln-exp']
#> summary-test
#> 84.0 numpy 84.0 python 100.0
#> -10.880274228731686 numpy -10.880274228731686 python -10.880274228731688
