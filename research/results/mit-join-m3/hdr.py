import sys, os, json
from casacore import tables as T
out = {}
for root in sys.argv[1:]:
    for dp, dn, fn in os.walk(root):
        if 'table.dat' in fn:
            try:
                t = T.table(dp, ack=False); i = t.info(); kw = t.getkeywords(); cols = t.colnames()
                cd = {c: t.getcoldesc(c) for c in cols}
                out.setdefault(os.path.relpath(dp, root), {})[root.rsplit('/', 2)[-2]] = {"info": i, "cols": cols, "comments": {c: cd[c].get('comment', '') for c in cols}, "kw": sorted(kw)}
                t.close()
            except Exception as e: out.setdefault(os.path.relpath(dp, root), {})[root] = str(e)[:80]
json.dump(out, open('/mnt/d/rang/tmp/joinm3/hdr.json', 'w'), default=str)
print(len(out))
