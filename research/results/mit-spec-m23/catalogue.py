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


    fmt = "Name, Type, Ra, Dec, I"
    h = "Format = " + fmt
    row = "a,POINT,1:2:3,-4.05.06.7,8"
    ws = s.WSCLEAN_FORMAT


    def check(label,text):
        def run(f):
            try:
                return compact(f(text))
            except BaseException as e:
                return type(e).__name__+" "+str(e)
        w,b = run(s.loads_wsclean), run(s.loads_bbs)
        print(label, ascii(w), "=" if b == w else "B "+ascii(b))


    for n,header in enumerate(["",row,h,"FORMAT="+fmt,"format = "+fmt.lower()," # "+h,
                              "# ("+fmt+") = format","("+fmt+") = format", "#hello\n\n"+h,
                              "Name,Type,Ra,Dec,I", "Format = Name,Type,Ra,Dec,I='3'", "Format: "+fmt,
                              "\ufeff"+h, "Format = Name,Type,RA,DEC,i", " Format = Name , Type ,Ra, Dec,I",
                              h+", I",h+", Unknown", h+"\n# hi",h+"\n"+h, "Format= "+fmt+" # end"]):
        check("h"+str(n),header+"\n"+row)
    check("empty","")
    check("only",h)
    check("recipe","# (Name,Type,Ra,Dec,I, ReferenceFrequency='55.468e6', SpectralIndex) = format\n"
                   "3 C196, POINT, 08:13:36.062300, +48.13.02.24900, 153.0, , [-0.56, -0.05212]")
    for n,r in enumerate(["",",,,,",",,patch,1:0:0,2.0.0","a,,1:2:3,4.5.6,7",
                          ",POINT,1:2:3,4.5.6,7","a,point,1:2:3,4.5.6,7",row.replace("POINT","TEST"),
                          row.replace("POINT","SHAPELET"),row.replace("POINT","GAUSSIAN"),
                          row[:-1], row[:-2],row+",42",row+" # comment", "  # x\n"+row,
                          row+"\n"+row,row.replace("a,","a b,"),row.replace("a,",'"a,b",'),row.replace("8","nan"),
                          "X,POINT,,,1","bogus",row.replace("a,","'name',")]):
        check("r"+str(n),h+"\n"+r)
    for n,(f,r) in enumerate([("Name,Ra,Dec,I","a,1:2:3,4.5.6,7"), ("Ra,Dec,I","1:2:3,4.5.6,7"),
                              ("Name,Type,Ra,Dec",row[:-2]),("Name,Type,I","a,POINT,1"),
                              ("I,Dec,Ra,Type,Name","2,1.2.3,4:5:6,POINT,z"),
                              (fmt+", Q,U,V,Patch,RotationMeasure,Stuff",row+",-2,3,4,P1,99,foo"),
                              (fmt+", Patch",row+",P1"), (fmt+", Patch",row.replace("a,","P1:a,")+",P1"),
                              ("Name,Type,Patch,Ra,Dec,I",",,P,1:0:0,2.0.0\nA,POINT,P,1:0:0,2.0.0,3"),
                              (fmt+",MajorAxis,MinorAxis,Orientation",row+",2,3,90"),
                              (fmt+",MajorAxis,MinorAxis,Orientation",row.replace("POINT","gaussian")+",2,3,90"),
                              (fmt+",MajorAxis,MinorAxis,Orientation",row.replace("POINT","GAUSSIAN")+",2,,"),
                              (fmt+",SpectralIndex,ReferenceFrequency='1e9'",row+",[-0.7,0.25,0.0],"),
                              (fmt+",SpectralIndex,ReferenceFrequency='1e9'",row+",[-0.7,0.25]"),
                              (fmt+",SpectralIndex='[-1.2,0.2]',ReferenceFrequency='1e9'",row+",,"),
                              (fmt+",SpectralIndex,ReferenceFrequency=500",row+",[2],"),
                              (fmt+',SpectralIndex,ReferenceFrequency="500"',row+",[2],"),
                              (fmt+",SpectralIndex,ReferenceFrequency",row+",[2],"),
                              (fmt+",SpectralIndex",row+",[2]"),(fmt+",SpectralIndex",row+",[0,0]"),
                              (fmt+",SpectralIndex:0,ReferenceFrequency",row+",2,500"),
                              (fmt+",ReferenceFrequency",row+",0"),(fmt+",Q,U,V",row+",,1,"),
                              (fmt+",MajorAxis,MinorAxis,Orientation",row+",-3,abc,5"),
                              (fmt+",ReferenceFrequency='123'",row),
                              (fmt+",ReferenceFrequency = '123'",row+","),
                              (fmt+",Patch='alpha'",row+",")]):
        check("col"+str(n),"Format = "+f+"\n"+r)
    for n,(a,b) in enumerate([("12","-20"),("12.25","-20.5"),("12:30","-20.30"),
                              ("12:30:00","-20:30:00"),("12.30.0","-20.30.00"),("12h30m1s","-20d30m5s"),
                              ("-01:30:00","-00.30.00"),("25:61:60","95.90.91.01"),
                              ("+01:02:03.4","+2.3.4"),("1:2:3.456789","-4.05.06.12345"),("0","0.0.0"),
                              ("0:0:0","0"),("1:2:3","4.5"),("1:2:3","4:5:6.7"),("1:2:3","4d5m6s")]):
        check("ang"+str(n),h+"\na,POINT,"+a+","+b+",3")
    for n,rest in enumerate(["[1,2,0],true,100", "[1,2,0],false,100", "[],false,0", "[0,0],true,0",
                             "[1],,10","[1],TRUE,10","[2],T,10","[2],1,10","[2],yes,10","[2],bogus,10",
                             "2,true,10","[-.5 .1],true,10","[1,,2],true,10","[1,2,true,10",
                             "[nan,inf],true,10","[1],false,0","[1],true,nan",",,","[1,2,3,4,5,6,7,8,9,10],true,12",
                             "[1],true,5,-10,2,0","[],true,5,2,nan,0","[],true,5,1,2,nan","[1, 0.1],False,5,2,3,90"]):
        check("spec"+str(n),(ws.rsplit(",",3)[0] if n < 19 else ws)+"\n"+row.replace("POINT","GAUSSIAN")+","+rest)
    for n,(f,r) in enumerate([
        ("SpectralIndex:0,SpectralIndex:1,SpectralIndex:2","1,2,3"),
        ("SpectralIndex:1,SpectralIndex:3","2,4"), ("SpectralIndex:0,SpectralIndex:2","1,3"),
        ("SpectralIndex:0,SpectralIndex:1,SpectralIndex","1,2,[-5]"),
        ("SpectralIndex:0,SpectralIndex:1,SpectralIndex","1,2,[]"),
        ("SpectralIndex:0,SpectralIndex:1,SpectralIndexDegree","1,2,0"),
        ("SpectralIndex:0,SpectralIndex:1,SpectralIndex:2",",3,0"),("SpectralIndex:0,SpectralIndex:1","0,2"),
        ("SpectralIndex='[-1.2]',ReferenceFrequency='100' ",","),("SpectralIndex='[2,3]',ReferenceFrequency='5'",","),
        ("SpectralIndex:9,SpectralIndex:10","2,3"), ("LogarithmicSI","0"),("LogarithmicSI","no"), ("LogarithmicSI","F"),
        ("I='5'", ""),("Patch", ""),("ReferenceFrequency","-2"),("ReferenceFrequency='100'","0"),
        ("ReferenceFrequency=100","13"),("extra='hello'",""),("MajorAxis,MinorAxis","-2,-3"),
        ("SpectralIndex,ReferenceFrequency","[  ],100"),
        ("SpectralIndex,ReferenceFrequency","[2,],100"),
        ("Patch,Name","X,Z"),
        ("SpectralIndex:0,SpectralIndex:1,SpectralIndex:2,SpectralIndex:3,SpectralIndex:4,SpectralIndex:5,SpectralIndex:6,SpectralIndex:7,SpectralIndex:8,SpectralIndex:9,SpectralIndex:10","1,2,3,4,5,6,7,8,9,10,11"),
    ]):
        check("opt"+str(n),h+","+f+"\n"+row+","+r)
    for n,x in enumerate(["#foo","#format = "+fmt, "#"+h,"#("+fmt+")=FORMAT", "("+fmt+") = FORMAT",
                          fmt+"=format", "format="+fmt, "format "+fmt, "FormatX = "+fmt,"#foo\n"+h+"\n\n#foo\nx",
                          "foo\n"+h, "# comment\n# ("+fmt+") = format", "FORMAT = ("+fmt+")",
                          "format="+fmt.replace(","," "), "format="+fmt.replace(","," ")+"\na POINT 1:2:3 -4.5.6 2"]):
        check("head"+str(n),x+"\n"+row)
    check("hash","#hello")
    check("short","# hi\n\n"+h+"\n# row\n\nx")
    for ty in ("G","GAUSS","gaussian2","shapelet","disk","1"):
        check(ty,h+",MajorAxis\n"+row.replace("POINT",ty)+",3")
    for n,(head,body) in enumerate([
        ("Name,Type,Ra,Dec,I,Patch","S,POINT,13,20,1,p"),
        ("Name,Type,Ra,Dec,I,patch","S,POINT,13,20,1,p"),
        ("Name,Type,Ra,Dec,I,Patch","P,POINT,1:2:3,4.5.6,1,P"),
        ("Name,Type,Ra,Dec,I,ReferenceFrequency,LogarithmicSI","x,POINT,1:2:3,4.5.6,1,0,False"),
        ("Name,Type,Ra,Dec,I,Orientation,MajorAxis,MinorAxis","x,Gaussian,1:2:3,4.5.6,1,72,,"),
        ("Name,Type,Ra,Dec,I,Orientation,MajorAxis,MinorAxis","x,Gaussian,1:2:3,4.5.6,1,72,30,50"),
        ("Name,Type,Ra,Dec,I,MajorAxis","x,GAUSSIAN,1:2:3,4.5.6,1,10"),
        ("Name,Type,Ra,Dec,I,Orientation","x,GAUSSIAN,1:2:3,4.5.6,1,72"),
        ("Name, Type, Ra, Dec, I, Q, U, V, SpectralIndex, ReferenceFrequency, LogarithmicSI",
         " x , POINT , 1:2:3 , +4.5.6 , 2 , .1 , .2 , .3 , [ -2 , -3 ] , 120 , TRUE "),
        ("Name,Type,Ra,Dec,I,ReferenceFrequency='1e3',SpectralIndex='[-.5]'","x,POINT,1:2:3,4.5.6,2,,"),
        ("Name,Type,Ra,Dec,I,ReferenceFrequency='100',SpectralIndex='[1,2]'","x,POINT,1:2:3,4.5.6,2,,"),
        ("Name,Type,Ra,Dec,I,ReferenceFrequency='100',SpectralIndex","x,POINT,1:2:3,4.5.6,2,,[.1,.2]"),
        ("Name,Type,Ra,Dec,I,Extra","x,POINT,1:2:3,4.5.6,2,[a,b]"),
        ("Name,Type,Ra,Dec,I,ReferenceFrequency='100',SpectralIndex","x,POINT,1:2:3,4.5.6,2,,[]"),
        ("Name,Type,Ra,Dec,I,Extra='hello'","x,POINT,1:2:3,4.5.6,2,"),
        ("Name,Type,Ra,Dec,I,ReferenceFrequency='1e3',SpectralIndex:0='-1.0',SpectralIndex:1='0.2'","x,POINT,1:2:3,4.5.6,2,,,"),
        ("Name,Type,Ra,Dec,I,ReferenceFrequency='1e3',SpectralIndex:0='-1.0',SpectralIndex:1='0.2'","x,POINT,1:2:3,4.5.6,2"),
        ("Name,Type,Ra,Dec,I,Patch","x,POINT,1:2:3,4.5.6,2,foo bar"),
        ("Name,Type,Ra,Dec,I","x,POINT,12:00:00,-45,1"),
        ("Name,Type,Ra,Dec,I","x,POINT,12.1.2,45:00:00,1"),
        ("Name,Type,Ra,Dec,I","x,POINT,-12:30:00,-45:30:00,1"),
        ("Name,Type,Ra,Dec,I","x,POINT,180deg,0deg,1"),
        ("Name,Type,Ra,Dec,I,MajorAxis,ReferenceFrequency,SpectralIndex","x,GAUSSIAN,1:2:3,4.5.6,1,-1,0,[2]"),
        ("Name,Type,Ra,Dec,I","x,POINT,1:2:3,4.5.6,1\n#comment\nbad"),
        ("Name,Type,Ra,Dec,I"," #foo\nx,POINT,1:2:3,4.5.6,1\n\nx,POINT,1:2:3,4.5.6,1"),
        ("Name,Type,Ra,Dec,I,ReferenceFrequency","x,POINT,1:2:3,4.5.6,1,-1"),
        ("Name,Type,Ra,Dec,I,RefFreq,SpectralIndex","x,POINT,1:2:3,4.5.6,1,2,[3]"),
        ("Name,Type,Ra,Dec,I,PolarizationAngle,PolarizedFraction,RotationMeasure","x,POINT,1:2:3,4.5.6,1,10,.5,8")]):
        check("extra"+str(n),"Format = "+head+"\n"+body)
    for n,x in enumerate(["#", "#comment\n#", "Format", "format=", "#(Name,Ra,Dec,I)=format\nx,1,2,3",
                          "  # (Name,Ra,Dec,I) = format\nx,1,2,3","# (Name,Ra,Dec,I) = format # text\nx,1,2,3",
                          "# (Name,Ra,Dec,I) = format\n#comment\nx,1,2,3", "bad\n# (Name,Ra,Dec,I) = format\nx,1,2,3"]):
        check("bare"+str(n),x)
    for n,t in enumerate(["Format\nx", "format = \nx", "Format=Name,Ra,Dec,I\nx,1:2:3,4.5.6,4",
                          "Format=Name,Ra,Dec,I,ReferenceFrequency='99',SpectralIndex\nX,0:0:0,0.0.0,2,,[0,,0]",
                          "Format=Name,Ra,Dec,I\nX,1:2:3,4.5.6,1,\n", "FORMAT=Name,Ra,Dec,I\nX,1:2:3,4.5.6,1\n,",
                          "Format=Name,Ra,Dec,I,ReferenceFrequency='4',SpectralIndex\nx,1:2:3,4.5.6,1,0,[0,0]",
                          "Format=Name,Ra,Dec,I,ReferenceFrequency='4',SpectralIndex\nx,1:2:3,4.5.6,1,0,[1,2]"]):
        check("end"+str(n),t)


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> h0 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> h1 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> h2 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> h3 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> h4 "KeyError 'Ra'" B []
#> h5 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> h6 'ValueError not a WSClean source list (no Format line)' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> h7 'ValueError not a WSClean source list (no Format line)' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> h8 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> h9 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> h10 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> h11 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> h12 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> h13 "KeyError 'Ra'" =
#> h14 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> h15 'ValueError WSClean line 2 has 5 fields, expected 6' B [('a', 0.27074420021562035, -0.07130009363973613, 0.0, {})]
#> h16 'ValueError WSClean line 2 has 5 fields, expected 6' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> h17 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> h18 'ValueError not enough values to unpack (expected 3, got 1)' B "ValueError could not convert string to float: 'Ra'"
#> h19 "KeyError 'I'" B [('a', 0.27074420021562035, -0.07130009363973613, 0.0, {})]
#> empty 'ValueError empty WSClean source list' B []
#> only [] =
#> recipe 'ValueError not a WSClean source list (no Format line)' B [('3 C196', 2.1537408275448526, 0.8415504911296207, 153.0, {'freq0': 55468000.0, 'spi': (-0.56, -0.05212)})]
#> r0 [] =
#> r1 'ValueError not enough values to unpack (expected 3, got 1)' B []
#> r2 'ValueError not enough values to unpack (expected 3, got 1)' B []
#> r3 [('a', 0.27074420021562035, 0.07129669994396837, 7.0, {})] =
#> r4 [('', 0.27074420021562035, 0.07129669994396837, 7.0, {})] B []
#> r5 [('a', 0.27074420021562035, 0.07129669994396837, 7.0, {})] =
#> r6 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> r7 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> r8 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> r9 "ValueError could not convert string to float: ''" B [('a', 0.27074420021562035, -0.07130009363973613, 0.0, {})]
#> r10 'ValueError WSClean line 2 has 4 fields, expected 5' B [('a', 0.27074420021562035, -0.07130009363973613, 0.0, {})]
#> r11 'ValueError WSClean line 2 has 6 fields, expected 5' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> r12 "ValueError could not convert string to float: '8 # comment'" =
#> r13 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> r14 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {}), ('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {}), ('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> r15 [('a b', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a b', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> r16 'ValueError WSClean line 2 has 6 fields, expected 5' B "ValueError could not convert string to float: 'POINT'"
#> r17 [('a', 0.27074420021562035, -0.07130009363973612, nan, {})] B [('a', 0.27074420021562035, -0.07130009363973613, nan, {})]
#> r18 'ValueError not enough values to unpack (expected 3, got 1)' B "ValueError could not convert string to float: ''"
#> r19 'ValueError WSClean line 2 has 1 fields, expected 5' B "ValueError could not convert string to float: ''"
#> r20 [("'name'", 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [("'name'", 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> col0 [('a', 0.27074420021562035, 0.07129669994396837, 7.0, {})] =
#> col1 [('', 0.27074420021562035, 0.07129669994396837, 7.0, {})] B []
#> col2 "KeyError 'I'" B [('a', 0.27074420021562035, -0.07130009363973613, 0.0, {})]
#> col3 "KeyError 'Ra'" =
#> col4 [('z', 1.0694504991595253, 0.018049613347708025, 2.0, {})] B [('z', 1.0694504991595255, 0.018049613347708025, 2.0, {})]
#> col5 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'Q': '-2', 'U': '3', 'V': '4', 'Patch': 'P1', 'RotationMeasure': '99', 'Stuff': 'foo'}})] B [('P1:a', 0.27074420021562035, -0.07130009363973613, 8.0, {'q': -2.0, 'u': 3.0, 'v': 4.0, 'extra': {'Patch': 'P1'}})]
#> col6 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'Patch': 'P1'}})] B [('P1:a', 0.27074420021562035, -0.07130009363973613, 8.0, {'extra': {'Patch': 'P1'}})]
#> col7 [('P1:a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'Patch': 'P1'}})] B [('P1:P1:a', 0.27074420021562035, -0.07130009363973613, 8.0, {'extra': {'Patch': 'P1'}})]
#> col8 'ValueError WSClean line 2 has 5 fields, expected 6' B [('P:A', 0.2617993877991494, 0.03490658503988659, 3.0, {'extra': {'Patch': 'P'}})]
#> col9 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> col10 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'emaj': 9.69627362219072e-06, 'emin': 1.454441043328608e-05, 'pa': 1.5707963267948966})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'emaj': 9.69627362219072e-06, 'emin': 1.454441043328608e-05, 'pa': 1.5707963267948966})]
#> col11 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'emaj': 9.69627362219072e-06})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'emaj': 9.69627362219072e-06})]
#> col12 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 1000000000.0, 'spi': (-0.7, 0.25)})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 1000000000.0, 'spi': (-0.7, 0.25)})]
#> col13 'ValueError WSClean line 2 has 6 fields, expected 7' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 1000000000.0, 'spi': (-0.7, 0.25)})]
#> col14 'ValueError WSClean line 2 has 7 fields, expected 8' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 1000000000.0})]
#> col15 "ValueError WSClean line 2: source 'a' has a spectral index and freq0 None; the reference frequency must be positive and finite" B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (2.0,)})]
#> col16 "ValueError WSClean line 2: source 'a' has a spectral index and freq0 None; the reference frequency must be positive and finite" B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (2.0,)})]
#> col17 "ValueError WSClean line 2: source 'a' has a spectral index and freq0 None; the reference frequency must be positive and finite" B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (2.0,)})]
#> col18 "ValueError WSClean line 2: source 'a' has a spectral index and freq0 None; the reference frequency must be positive and finite" B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (2.0,)})]
#> col19 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> col20 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 500.0, 'extra': {'SpectralIndex:0': '2'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 500.0, 'spi': (2.0,)})]
#> col21 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 0.0})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> col22 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'U': '1'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'u': 1.0})]
#> col23 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> col24 'ValueError WSClean line 2 has 5 fields, expected 6' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 123.0})]
#> col25 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 123.0})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 123.0})]
#> col26 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'Patch': 'alpha'}})] B [('alpha:a', 0.27074420021562035, -0.07130009363973613, 8.0, {'extra': {'Patch': 'alpha'}})]
#> ang0 'ValueError not enough values to unpack (expected 3, got 1)' B [('a', 0.20943951023931956, -0.3490658503988659, 3.0, {})]
#> ang1 'ValueError not enough values to unpack (expected 3, got 1)' B [('a', 0.21380283336930536, -0.35779249665883756, 3.0, {})]
#> ang2 'ValueError not enough values to unpack (expected 3, got 2)' =
#> ang3 'ValueError not enough values to unpack (expected 3, got 1)' B [('a', 3.2724923474893677, -0.35779249665883756, 3.0, {})]
#> ang4 'ValueError not enough values to unpack (expected 3, got 1)' B [('a', 0.2181661564992912, -0.35779249665883756, 3.0, {})]
#> ang5 'ValueError not enough values to unpack (expected 3, got 1)' B "ValueError could not convert string to float: '12h30m1s'"
#> ang6 [('a', -0.39269908169872414, -0.008726646259971648, 3.0, {})] =
#> ang7 [('a', 6.815510729037857, 1.6846839571057057, 3.0, {})] B [('a', 6.8155107290378565, 1.6846839571057057, 3.0, {})]
#> ang8 [('a', 0.27077328903648695, 0.03579864221312814, 3.0, {})] =
#> ang9 [('a', 0.2707774188491074, -0.0712972984464577, 3.0, {})] B [('a', 0.27077741884910744, -0.07129729844645769, 3.0, {})]
#> ang10 'ValueError not enough values to unpack (expected 3, got 1)' B [('a', 0.0, 0.0, 3.0, {})]
#> ang11 'ValueError not enough values to unpack (expected 3, got 1)' B [('a', 0.0, 0.0, 3.0, {})]
#> ang12 'ValueError not enough values to unpack (expected 3, got 2)' B [('a', 0.27074420021562035, 0.07853981633974483, 3.0, {})]
#> ang13 'ValueError not enough values to unpack (expected 3, got 2)' B [('a', 0.27074420021562035, 0.07130009363973613, 3.0, {})]
#> ang14 'ValueError not enough values to unpack (expected 3, got 1)' B "ValueError could not convert string to float: '4d5m6s'"
#> spec0 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 100.0, 'spi': (1.0, 2.0)})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 100.0, 'spi': (1.0, 2.0)})]
#> spec1 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 100.0, 'spi': (1.0, 2.0), 'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 100.0, 'spi': (1.0, 2.0), 'log_si': False})]
#> spec2 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 0.0, 'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'log_si': False})]
#> spec3 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 0.0})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> spec4 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 10.0, 'spi': (1.0,), 'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 10.0, 'spi': (1.0,)})]
#> spec5 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 10.0, 'spi': (1.0,)})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 10.0, 'spi': (1.0,)})]
#> spec6 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 10.0, 'spi': (2.0,), 'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 10.0, 'spi': (2.0,)})]
#> spec7 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 10.0, 'spi': (2.0,), 'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 10.0, 'spi': (2.0,)})]
#> spec8 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 10.0, 'spi': (2.0,), 'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 10.0, 'spi': (2.0,)})]
#> spec9 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 10.0, 'spi': (2.0,), 'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 10.0, 'spi': (2.0,)})]
#> spec10 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 10.0, 'spi': (2.0,)})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 10.0, 'spi': (2.0,)})]
#> spec11 "ValueError could not convert string to float: '-.5 .1'" =
#> spec12 "ValueError could not convert string to float: ''" =
#> spec13 'ValueError WSClean line 2 has 9 fields, expected 8' B "ValueError could not convert string to float: 'true'"
#> spec14 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 10.0, 'spi': (nan, inf)})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 10.0, 'spi': (nan, inf)})]
#> spec15 "ValueError WSClean line 2: source 'a' has a spectral index and freq0 0.0; the reference frequency must be positive and finite" B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (1.0,), 'log_si': False})]
#> spec16 "ValueError WSClean line 2: source 'a' has a spectral index and freq0 nan; the reference frequency must be positive and finite" B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': nan, 'spi': (1.0,)})]
#> spec17 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> spec18 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 12.0, 'spi': (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0)})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 12.0, 'spi': (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0)})]
#> spec19 "ValueError WSClean line 2: source 'a' has emaj -4.8481368110953604e-05; a Gaussian axis (FWHM) must be finite and not negative" B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 5.0, 'spi': (1.0,), 'emaj': -4.8481368110953604e-05, 'emin': 9.69627362219072e-06})]
#> spec20 "ValueError WSClean line 2: source 'a' has emin nan; a Gaussian axis (FWHM) must be finite and not negative" B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 5.0, 'emaj': 9.69627362219072e-06, 'emin': nan})]
#> spec21 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 5.0, 'emaj': 4.84813681109536e-06, 'emin': 9.69627362219072e-06, 'pa': nan})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 5.0, 'emaj': 4.84813681109536e-06, 'emin': 9.69627362219072e-06, 'pa': nan})]
#> spec22 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 5.0, 'spi': (1.0, 0.1), 'emaj': 9.69627362219072e-06, 'emin': 1.454441043328608e-05, 'pa': 1.5707963267948966, 'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 5.0, 'spi': (1.0, 0.1), 'emaj': 9.69627362219072e-06, 'emin': 1.454441043328608e-05, 'pa': 1.5707963267948966, 'log_si': False})]
#> opt0 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'SpectralIndex:0': '1', 'SpectralIndex:1': '2', 'SpectralIndex:2': '3'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (1.0, 2.0, 3.0)})]
#> opt1 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'SpectralIndex:1': '2', 'SpectralIndex:3': '4'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (2.0, 4.0)})]
#> opt2 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'SpectralIndex:0': '1', 'SpectralIndex:2': '3'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (1.0, 3.0)})]
#> opt3 "ValueError WSClean line 2: source 'a' has a spectral index and freq0 None; the reference frequency must be positive and finite" B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (-5.0,)})]
#> opt4 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'SpectralIndex:0': '1', 'SpectralIndex:1': '2'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (1.0, 2.0)})]
#> opt5 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'SpectralIndex:0': '1', 'SpectralIndex:1': '2', 'SpectralIndexDegree': '0'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (1.0, 2.0)})]
#> opt6 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'SpectralIndex:1': '3', 'SpectralIndex:2': '0'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (3.0,)})]
#> opt7 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'SpectralIndex:0': '0', 'SpectralIndex:1': '2'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (0.0, 2.0)})]
#> opt8 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 100.0, 'spi': (-1.2,)})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 100.0, 'spi': (-1.2,)})]
#> opt9 'ValueError WSClean line 2 has 7 fields, expected 8' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 5.0})]
#> opt10 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'SpectralIndex:9': '2', 'SpectralIndex:10': '3'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (2.0, 3.0)})]
#> opt11 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> opt12 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> opt13 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'log_si': False})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> opt14 [('a', 0.27074420021562035, -0.07130009363973612, 5.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 5.0, {})]
#> opt15 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> opt16 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': -2.0})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': -2.0})]
#> opt17 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 0.0})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> opt18 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'ReferenceFrequency=100': '13'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> opt19 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'extra': 'hello'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> opt20 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> opt21 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'freq0': 100.0})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'freq0': 100.0})]
#> opt22 "ValueError could not convert string to float: ''" =
#> opt23 [('Z', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'Patch': 'X'}})] B [('X:Z', 0.27074420021562035, -0.07130009363973613, 8.0, {'extra': {'Patch': 'X'}})]
#> opt24 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {'extra': {'SpectralIndex:0': '1', 'SpectralIndex:1': '2', 'SpectralIndex:2': '3', 'SpectralIndex:3': '4', 'SpectralIndex:4': '5', 'SpectralIndex:5': '6', 'SpectralIndex:6': '7', 'SpectralIndex:7': '8', 'SpectralIndex:8': '9', 'SpectralIndex:9': '10', 'SpectralIndex:10': '11'}})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {'spi': (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0)})]
#> head0 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> head1 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> head2 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> head3 'ValueError not a WSClean source list (no Format line)' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> head4 'ValueError not a WSClean source list (no Format line)' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> head5 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> head6 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> head7 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> head8 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> head9 'ValueError WSClean line 2 has 1 fields, expected 5' B "ValueError could not convert string to float: ''"
#> head10 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> head11 'ValueError not a WSClean source list (no Format line)' B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> head12 "KeyError 'I'" B []
#> head13 'ValueError WSClean line 2 has 5 fields, expected 1' B []
#> head14 "KeyError 'Ra'" B []
#> hash 'ValueError empty WSClean source list' B []
#> short 'ValueError WSClean line 2 has 1 fields, expected 5' B "ValueError could not convert string to float: ''"
#> G [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> GAUSS [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> gaussian2 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> shapelet [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> disk [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> 1 [('a', 0.27074420021562035, -0.07130009363973612, 8.0, {})] B [('a', 0.27074420021562035, -0.07130009363973613, 8.0, {})]
#> extra0 'ValueError not enough values to unpack (expected 3, got 1)' B [('p:S', 0.22689280275926285, 0.3490658503988659, 1.0, {'extra': {'Patch': 'p'}})]
#> extra1 'ValueError not enough values to unpack (expected 3, got 1)' B [('S', 0.22689280275926285, 0.3490658503988659, 1.0, {})]
#> extra2 [('P', 0.27074420021562035, 0.07129669994396837, 1.0, {'extra': {'Patch': 'P'}})] B [('P:P', 0.27074420021562035, 0.07129669994396837, 1.0, {'extra': {'Patch': 'P'}})]
#> extra3 [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'freq0': 0.0, 'log_si': False})] B [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'log_si': False})]
#> extra4 [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'pa': 1.2566370614359172})] =
#> extra5 [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'emaj': 0.0001454441043328608, 'emin': 0.00024240684055476798, 'pa': 1.2566370614359172})] =
#> extra6 [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'emaj': 4.8481368110953604e-05})] =
#> extra7 [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'pa': 1.2566370614359172})] =
#> extra8 [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'freq0': 120.0, 'spi': (-2.0, -3.0), 'extra': {'Q': '.1', 'U': '.2', 'V': '.3'}})] B [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'q': 0.1, 'u': 0.2, 'v': 0.3, 'freq0': 120.0, 'spi': (-2.0, -3.0)})]
#> extra9 [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'freq0': 1000.0, 'spi': (-0.5,)})] =
#> extra10 'ValueError WSClean line 2 has 7 fields, expected 8' B [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'freq0': 100.0})]
#> extra11 [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'freq0': 100.0, 'spi': (0.1, 0.2)})] =
#> extra12 [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'extra': {'Extra': '[a,b]'}})] B [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {})]
#> extra13 [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'freq0': 100.0})] =
#> extra14 [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'extra': {'Extra': 'hello'}})] B [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {})]
#> extra15 [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'freq0': 1000.0, 'extra': {'SpectralIndex:0': '-1.0', 'SpectralIndex:1': '0.2'}})] B [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'freq0': 1000.0, 'spi': (-1.0, 0.2)})]
#> extra16 'ValueError WSClean line 2 has 5 fields, expected 8' B [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'freq0': 1000.0, 'spi': (-1.0, 0.2)})]
#> extra17 [('x', 0.27074420021562035, 0.07129669994396837, 2.0, {'extra': {'Patch': 'foo bar'}})] B [('foo bar:x', 0.27074420021562035, 0.07129669994396837, 2.0, {'extra': {'Patch': 'foo bar'}})]
#> extra18 'ValueError not enough values to unpack (expected 3, got 1)' B [('x', 3.141592653589793, -0.7853981633974483, 1.0, {})]
#> extra19 'ValueError not enough values to unpack (expected 3, got 1)' B [('x', 0.20974009472160748, 0.7853981633974483, 1.0, {})]
#> extra20 'ValueError not enough values to unpack (expected 3, got 1)' B [('x', -3.2724923474893677, -0.7941248096574199, 1.0, {})]
#> extra21 'ValueError not enough values to unpack (expected 3, got 1)' B "ValueError could not convert string to float: '180deg'"
#> extra22 "ValueError WSClean line 2: source 'x' has a spectral index and freq0 0.0; the reference frequency must be positive and finite" B [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'spi': (2.0,), 'emaj': -4.84813681109536e-06})]
#> extra23 'ValueError WSClean line 3 has 1 fields, expected 5' B "ValueError could not convert string to float: ''"
#> extra24 [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {}), ('x', 0.27074420021562035, 0.07129669994396837, 1.0, {})] =
#> extra25 [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'freq0': -1.0})] =
#> extra26 "ValueError WSClean line 2: source 'x' has a spectral index and freq0 None; the reference frequency must be positive and finite" B [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'spi': (3.0,)})]
#> extra27 [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'extra': {'PolarizationAngle': '10', 'PolarizedFraction': '.5', 'RotationMeasure': '8'}})] B [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {})]
#> bare0 'ValueError empty WSClean source list' B []
#> bare1 'ValueError empty WSClean source list' B []
#> bare2 [] B 'ValueError BBS sky model lacks a format line'
#> bare3 [] B 'ValueError BBS sky model lacks a format line'
#> bare4 'ValueError not a WSClean source list (no Format line)' B [('x', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> bare5 'ValueError not a WSClean source list (no Format line)' B [('x', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> bare6 'ValueError not a WSClean source list (no Format line)' B [('x', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> bare7 'ValueError not a WSClean source list (no Format line)' B [('x', 0.017453292519943295, 0.03490658503988659, 3.0, {})]
#> bare8 'ValueError not a WSClean source list (no Format line)' B 'ValueError BBS sky model lacks a format line'
#> end0 "KeyError 'Ra'" B 'ValueError BBS sky model lacks a format line'
#> end1 "KeyError 'Ra'" B 'ValueError BBS sky model lacks a format line'
#> end2 [('x', 0.27074420021562035, 0.07129669994396837, 4.0, {})] =
#> end3 "ValueError could not convert string to float: ''" =
#> end4 'ValueError WSClean line 2 has 5 fields, expected 4' B [('X', 0.27074420021562035, 0.07129669994396837, 1.0, {})]
#> end5 'ValueError WSClean line 3 has 2 fields, expected 4' B [('X', 0.27074420021562035, 0.07129669994396837, 1.0, {})]
#> end6 [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'freq0': 0.0})] B [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {})]
#> end7 "ValueError WSClean line 2: source 'x' has a spectral index and freq0 0.0; the reference frequency must be positive and finite" B [('x', 0.27074420021562035, 0.07129669994396837, 1.0, {'spi': (1.0, 2.0)})]
