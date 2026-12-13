#!/usr/bin/env python3
"""Build an offline architecture reader and editable diagrams from a reviewed JSON model."""
import argparse
import heapq
import html
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
import svgkit

ROOT=Path(__file__).resolve().parents[1]
VERSION="3.0.0"
KINDS=("platform","ocr","model","embeddings","ranking","training","other")
STATES=("proposed","code","observed","unverified","example")
W,H=254,100
def require(condition,message):
    if not condition: raise ValueError(message)

def unique(pairs):
    obj={}
    for k,v in pairs:
        require(k not in obj, f"duplicate JSON key {k}")
        obj[k]=v
    return obj

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),object_pairs_hook=unique,parse_constant=lambda n:float(n))

def strings(obj,*keys):
    for k in keys:
        require(isinstance(obj.get(k),str) and obj[k].strip(),f"missing text {k} in {obj.get('id','record')}")

def number(v):
    return type(v) in (float,int) and math.isfinite(v) and v>=0

def records(items,label,allow_empty=False):
    require(isinstance(items,list) and (items or allow_empty), f"expected {label} list")
    ids={}
    for item in items:
        strings(item,"id")
        key=item["id"]
        require(re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]*',key) and key not in ids,f"bad or duplicate {label} id {key}")
        ids[key]=item
    return ids

def valid_text(x):
    if isinstance(x,str):
        require(not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]',x),"invalid XML character")
    elif isinstance(x,dict):
        for k,v in x.items(): valid_text(k); valid_text(v)
    elif isinstance(x,list):
        for a in x: valid_text(a)
    elif isinstance(x,float): require(math.isfinite(x),"nonfinite input")

def validate(m):
    valid_text(m)
    strings(m,"title","summary","version","date")
    require(m.get("accent","blue") in svgkit.ACCENTS,"invalid accent")
    nodes=records(m["nodes"],"node")
    edges=records(m["edges"],"edge",True)
    views=records(m["views"],"view")
    require(not nodes.keys() & edges.keys(),"node and edge ids must differ")
    for x in [*nodes.values(),*edges.values()]:
        strings(x,"name","detail","status")
        require(x["status"] in STATES,f"bad status on {x['id']}")
        if x["status"] in ("observed","code"): strings(x,"source")
        if x["status"]=="observed": strings(x,"asOf")
    for n in nodes.values():
        strings(n,"zone")
        require(n.get("icon","g-server") in svgkit.icon_names(),f"unknown icon on {n['id']}")
    for e in edges.values():
        strings(e,"from","to","protocol","auth")
        require(e["from"] in nodes and e["to"] in nodes and e["from"]!=e["to"], f"invalid endpoints on {e['id']}")
        require(type(e.get("both",False))==bool,"both must be boolean")
    seen=set(); linked=set()
    for view in views.values():
        strings(view,"name")
        grid=view['grid']
        require(isinstance(grid,list) and all(isinstance(row,list) for row in grid),"grid must be rows of ids")
        locs=[v for row in grid for v in row if v is not None]
        require(locs and len(locs)==len(set(locs)) and set(locs)<=nodes.keys(),f"missing, duplicate or unknown node in {view['id']}")
        seen.update(locs)
        keys=view["edges"]
        require(isinstance(keys,list) and len(keys)==len(set(keys)) and set(keys)<=edges.keys(),f"duplicate or unknown edge in {view['id']}")
        for k in keys:
            require({edges[k]['from'],edges[k]['to']}<=set(locs),f"edge {k} has an endpoint outside {view['id']}")
        linked.update(keys)
    require(seen==nodes.keys() and linked==edges.keys(),f"unmapped nodes {nodes.keys()-seen} or edges {edges.keys()-linked}")
    for s in records(m.get('scenarios',[]),'scenario',True).values():
        strings(s,'name','question','basis')
        require(s['view'] in views,"unknown scenario view")
        require(s['runs'] and isinstance(s['runs'],list),'a scenario needs runs')
        for r in s['runs']:
            strings(r,'name','answer')
            require(number(r['total']) and r['total']>0 and r['steps'],'run needs duration and steps')
            last=0
            for a in r["steps"]:
                strings(a,'tool','ask','got','edge')
                require(a['edge'] in views[s['view']]['edges'],f"unknown scenario connection {a['edge']}")
                require(number(a['t0']) and number(a['t1']) and last<=a['t0']<a['t1']<=r['total'], f"bad timestamps in {s['id']}")
                last=a['t0']
            last=[0,0,0]
            for u in r.get("use",[]):
                require(len(u)==3 and all(number(v) and v>=last[i] for i,v in enumerate(u)) and u[0]<=r['total'],"bad cumulative usage")
                last=u
    for c in records(m.get("costs",[]),"profile",True).values():
        strings(c,"name","currency","basis","exclusions")
        require(re.fullmatch('[A-Z]{3}',c["currency"]),"three-letter currency required")
        for row in records(c["lines"],"cost line").values():
            strings(row,"name","unit","basis")
            require(row['kind'] in KINDS and row['period'] in ('once','monthly'),"bad cost type or period")
            require(number(row["qty"]) and number(row["per"]) and row["per"]>0 and (row["rate"] is None or number(row["rate"])), "bad quantity, unit size or rate")
            if row["rate"] is not None:require(math.isfinite(row["qty"]/row["per"]*row["rate"]),"cost overflow")
    return m

def route(start,end,blocked,used,bounds):
    """Prefer vacant grid corridors, then minimize turns. Keep box centers impassable."""
    todo=[(0,[start],(0,0))]
    visited=set()
    while todo:
        cost,path,prev=heapq.heappop(todo)
        pt=path[-1]
        if pt==end:return path
        if (pt,prev) in visited: continue
        visited.add((pt,prev))
        for direction in ((0,1),(1,0),(0,-1),(-1,0)):
            nxt=tuple(a+b for a,b in zip(pt,direction))
            if nxt in path or any(a< -1 or a>b+1 for a,b in zip(nxt,bounds)):continue
            if nxt!=end and nxt in blocked:continue
            if frozenset((pt,nxt)) in used:continue
            score=cost+1+3*(direction!=prev)+2*(nxt in used and nxt!=end)
            heapq.heappush(todo,(score,path+[nxt],direction))
    raise ValueError("No free orthogonal route. Split this high-degree view or rearrange the grid.")

def layout(v,edges):
    grid=v['grid']
    coords={key:(2*x,2*y) for y,row in enumerate(grid) for x,key in enumerate(row) if key}
    bounds=tuple(map(max,zip(*coords.values())))
    def xy(p):return [194*(p[0]+1)+20,105*(p[1]+1)+20]
    centers={k:xy(p) for k,p in coords.items()}
    used=set(); paths={}; badges={}; midpoints=[]
    for key in v["edges"]:
        e=edges[key]
        path=route(coords[e['from']],coords[e['to']],set(coords.values()),used,bounds)
        for a,b in zip(path,path[1:]):used.add(frozenset((a,b)))
        used.update(path)
        pts=[xy(path[0])]
        for a,b,c in zip(path,path[1:],path[2:]):
            if a[0]!=c[0] and a[1]!=c[1]:pts.append(xy(b))
        pts.append(xy(path[-1]))
        for a,b in ((pts[0],pts[1]),(pts[-1],pts[-2])):
            i=int(a[0]==b[0])
            a[i]+= (H if i else W)//2*(1 if b[i]>a[i] else -1)
        paths[key]=pts
    # A number needs room on its shaft and clearance from unrelated paths.
    for key,pts in paths.items():
        candidates=[]
        for a,b in zip(pts,pts[1:]):
            length=math.dist(a,b)
            for f in (.5,.33,.67,.2,.8,.1,.9):
                p=[round(i+(j-i)*f) for i,j in zip(a,b)]
                if min(f,1-f)*length<22:continue
                if any(math.dist(p,m)<36 for m in midpoints):continue
                if any(all(min(c,d)-18<=x<=max(c,d)+18 for x,c,d in zip(p,u,w)) for k,ps in paths.items() if k!=key for u,w in zip(ps,ps[1:])):continue
                candidates.append((min(f,1-f)*length,p))
        require(candidates,f"no room for {key} label, rearrange view {v['id']}")
        badges[key]=max(candidates)[1]; midpoints.append(badges[key])
    allpts=list(centers.values())+[p for ps in paths.values() for p in ps]
    left=min(min(x-W//2 for x,y in centers.values()),min(x-16 for x,y in allpts))-18
    top=min(min(y-H//2 for x,y in centers.values()),min(y-16 for x,y in allpts))-18
    for p in allpts+midpoints:p[0]-=left;p[1]-=top
    return dict(nodes=centers,paths=paths,badges=badges,
                width=max(max(x+W//2 for x,y in centers.values()),max(x+16 for x,y in allpts))+18,
                height=max(max(y+H//2 for x,y in centers.values()),max(y+16 for x,y in allpts))+18)

def drawio(model,layouts):
    """Native uncompressed mxGraph cells. No embedded HTML or external resources."""
    root=ET.Element('mxfile',host="app.diagrams.net")
    edges={e["id"]:e for e in model["edges"]}
    nodes={n["id"]:n for n in model["nodes"]}
    nums={k:i+1 for i,k in enumerate(edges)}
    accent=svgkit.ACCENTS[model.get('accent','blue')][0]
    for view,geo in zip(model['views'],layouts):
        d=ET.SubElement(root,"diagram",id=view['id'],name=view['name'])
        g=ET.SubElement(d,'mxGraphModel',grid='1',page='1',pageWidth=str(geo['width']),pageHeight=str(geo['height']))
        r=ET.SubElement(g,"root")
        ET.SubElement(r,"mxCell",id="0");ET.SubElement(r,"mxCell",id="1",parent="0")
        for k,(x,y) in geo["nodes"].items():
            n=nodes[k]
            cell=ET.SubElement(r,"mxCell",id=k,vertex="1",parent="1",value="\n".join([n["zone"],n["name"],n.get("tech",n["status"])]),
                style=f"rounded=1;whiteSpace=wrap;html=0;fillColor=#F5F8FD;strokeColor={accent};fontColor=#192638;fontSize=14;spacing=6;")
            ET.SubElement(cell,'mxGeometry',x=str(x-W//2),y=str(y-H//2),width=str(W),height=str(H),**{'as':'geometry'})
        for k,pts in geo["paths"].items():
            e=edges[k]
            def port(name,point,key):
                x,y=geo['nodes'][key]
                return f"{name}X={(point[0]-x)/W+.5:g};{name}Y={(point[1]-y)/H+.5:g};"
            style=port('exit',pts[0],e['from'])+port('entry',pts[-1],e['to'])
            style+=f"endArrow=block;startArrow={'block' if e.get('both') else 'none'};rounded=0;html=0;strokeColor={accent};fontSize=12;labelBackgroundColor=#ffffff;"
            if e.get('deploy'):style+='dashed=1;'
            cell=ET.SubElement(r,'mxCell',id=k,edge='1',parent='1',source=e['from'],target=e['to'],value=f"{nums[k]} · {e['name']}",style=style)
            geom=ET.SubElement(cell,"mxGeometry",relative="1",**{"as":"geometry"})
            if len(pts)>2:
                arr=ET.SubElement(geom,"Array",**{"as":"points"})
                for x,y in pts[1:-1]:ET.SubElement(arr,"mxPoint",x=str(x),y=str(y))
    return ET.tostring(root,encoding='unicode')

def serialize(o):
    return json.dumps(o,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')

def render(m):
    validate(m)
    layouts=[layout(v,{e["id"]:e for e in m["edges"]}) for v in m['views']]
    xml=drawio(m,layouts)
    icons=svgkit.sprite({n.get('icon','g-server') for n in m['nodes']})
    tpl=(ROOT/'template.html').read_text()
    css=tpl.split('<style>')[1].split('</style>')[0].split("/* Page */")[0].replace(':root[data-accent="'+m.get('accent','blue')+'"]',':root')
    frag=(ROOT/'assets/reader.html').read_text()
    frag=frag.replace('/* palette */',css).replace('<!-- symbols -->',icons).replace('/* model */null',serialize(dict(data=m,layout=layouts,drawio=xml,engine=VERSION)))
    page='<!doctype html>\n<html lang="'+html.escape(m.get('lang','en'),quote=True)+'"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+html.escape(m['title'])+'</title><style>body{margin:0;background:var(--page)}</style></head><body>'+frag+'</body></html>\n'
    return {"index.html":page,"artifact.html":frag,"architecture.drawio":xml,"model.json":json.dumps(m,ensure_ascii=False,indent=2)+"\n"}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    for verb in ("build","check"):
        p=sub.add_parser(verb)
        p.add_argument("model",type=Path)
        p.add_argument("--out",required=True,type=Path)
    args=parser.parse_args()
    files=render(load(args.model))
    if args.cmd=="build":
        args.out.mkdir(parents=True,exist_ok=True)
        for name,data in files.items():
            target=args.out/name
            if target.resolve()!=args.model.resolve():target.write_bytes(data.encode())
    for name,data in files.items():
        target=args.out/name
        if target.resolve()==args.model.resolve() and name=="model.json":continue
        require(target.is_file() and target.read_bytes()==data.encode(), f"outdated or changed output {name}")
    print("Verified",len(files),"outputs at",args.out)

if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,TypeError,OSError,AttributeError,OverflowError) as err:sys.exit(f"Architecture error: {err}")
