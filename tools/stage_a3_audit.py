#!/usr/bin/env python3
"""Read-only Stage A.3 archive audit. No conversion, publication, or source mutation."""
import argparse, hashlib, json, os, re, struct, zipfile
from botocore.config import Config
from collections import Counter, defaultdict, deque
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET

MAPS = {
 "factory-new-year": ("Factory_New_Year.zip", "Factory New Year"),
 "warface-voxel-widestreet": ("3601800503__TDWF__Widestreet_____Warface_Voxel.zip", "Warface Voxel Widestreet"),
 "zone9-standoff-2": ("zone9-standoff-2.zip", "Zone 9 Standoff 2"),
}
PATH_ATTRS = {"file","path","src","texture","material","script","model","brush","prefab","heightmap","sound","image"}
EXTS = (".xml",".vox",".lua",".png",".jpg",".jpeg",".dds",".ogg",".tga",".wav",".glb",".gltf",".tde")
CALLS = re.compile(r"\b(Load[A-Za-z0-9_]*|Create[A-Za-z0-9_]*|Spawn|Vox|Heightmap|GetString|Include|dofile|require)\s*\(")
STRINGS = re.compile(r"""(['"])([^'"\r\n]{1,400})\1""")

def sha(data): return hashlib.sha256(data).hexdigest()
def norm(p): return p.replace("\\","/").lstrip("./")

def detect(data):
    if data.startswith(b"VOX "): return "vox"
    if data.startswith(b"glTF"): return "glb"
    if data.startswith(b"\x89PNG\r\n\x1a\n"): return "png"
    if data[:3] == b"\xff\xd8\xff": return "jpeg"
    if data.startswith(b"DDS "): return "dds"
    if data.startswith(b"OggS"): return "ogg"
    if data.startswith(b"{\\rtf"): return "rtf"
    if data.startswith(b"PK\x03\x04"): return "zip"
    if data.lstrip().startswith((b"<?xml",b"<")): return "xml_or_text"
    return "unknown_data"

def sanitize_xml(text):
    """Only rewrite invalid attribute names in start tags; never touch quoted values/comments/CDATA."""
    out=[]; mapping={}; i=0; n=len(text)
    while i<n:
        if text.startswith("<!--",i):
            j=text.find("-->",i+4); j=n if j<0 else j+3; out.append(text[i:j]); i=j; continue
        if text.startswith("<![CDATA[",i):
            j=text.find("]]>",i+9); j=n if j<0 else j+3; out.append(text[i:j]); i=j; continue
        if text.startswith(("<?","<!"),i):
            j=text.find(">",i+2); j=n if j<0 else j+1; out.append(text[i:j]); i=j; continue
        if text[i]!="<" or i+1>=n or text[i+1] in "/!?":
            out.append(text[i]); i+=1; continue
        j=i+1; q=None
        while j<n:
            c=text[j]
            if q:
                if c==q: q=None
            elif c in "\"'": q=c
            elif c==">": break
            j+=1
        if j>=n: out.append(text[i:]); break
        tag=text[i:j+1]; k=1
        while k<len(tag) and not tag[k].isspace() and tag[k] not in "/>": k+=1
        rebuilt=tag[:k]; p=k
        while p<len(tag)-1:
            if not tag[p].isspace(): rebuilt+=tag[p]; p+=1; continue
            ws0=p
            while p<len(tag)-1 and tag[p].isspace(): p+=1
            ws=tag[ws0:p]
            if p>=len(tag)-1 or tag[p] in "/>": rebuilt+=ws+tag[p:]; p=len(tag)-1; break
            a=p
            while p<len(tag)-1 and not tag[p].isspace() and tag[p] not in "=/ >": p+=1
            name=tag[a:p]
            if not name: rebuilt+=ws+tag[p]; p+=1; continue
            qpos=p
            while qpos<len(tag)-1 and tag[qpos].isspace(): qpos+=1
            if qpos<len(tag)-1 and tag[qpos]=="=":
                if not re.match(r"^[A-Za-z_:][A-Za-z0-9_.:-]*$",name):
                    safe="__stagea3_"+name.encode().hex(); mapping[safe]=name; name=safe
                rebuilt+=ws+name+tag[p:qpos+1]; p=qpos+1
                while p<len(tag)-1 and tag[p].isspace(): rebuilt+=tag[p]; p+=1
                if p<len(tag)-1 and tag[p] in "\"'":
                    qt=tag[p]; s=p; p+=1
                    while p<len(tag)-1 and tag[p]!=qt: p+=1
                    if p<len(tag)-1: p+=1
                    rebuilt+=tag[s:p]
            else: rebuilt+=ws+tag[a:p]
        if not rebuilt.endswith(">"): rebuilt+=">"
        out.append(rebuilt); i=j+1
    return "".join(out),mapping

def vox_audit(data):
    r={"valid_header":data[:4]==b"VOX ","version":None,"chunks":[],"errors":[]}
    if not r["valid_header"] or len(data)<20: r["errors"].append("invalid or truncated VOX header"); return r
    r["version"]=struct.unpack_from("<I",data,4)[0]
    def walk(start,end,depth=0):
        pos=start
        while pos<end:
            if end-pos<12: raise ValueError("truncated chunk header at "+str(pos))
            cid=data[pos:pos+4].decode("ascii","replace")
            size,children=struct.unpack_from("<II",data,pos+4); c0=pos+12; c1=c0+size; c2=c1+children
            if c2>end: raise ValueError("chunk bounds exceed parent: "+cid)
            content=data[c0:c1]; row={"id":cid,"content_bytes":size,"children_bytes":children,"depth":depth}
            if cid=="SIZE" and len(content)>=12: row["dimensions"]=list(struct.unpack_from("<III",content))
            if cid=="XYZI" and len(content)>=4: row["voxel_count"]=struct.unpack_from("<I",content)[0]
            if cid=="PACK" and len(content)>=4: row["model_count"]=struct.unpack_from("<I",content)[0]
            r["chunks"].append(row)
            if children: walk(c1,c2,depth+1)
            pos=c2
        if pos!=end: raise ValueError("chunk alignment mismatch")
    try:
        if data[8:12]!=b"MAIN": raise ValueError("missing MAIN chunk")
        walk(8,len(data))
    except Exception as e: r["errors"].append(str(e))
    r["chunk_counts"]=dict(Counter(x["id"] for x in r["chunks"]))
    return r

def resolve(value,source,files):
    v=value.strip().replace("\\","/")
    if not v or v.startswith(("http://","https://","data:")): return {"status":"not_local"}
    if v.upper().startswith("BUILT-IN/"): return {"status":"builtin_unavailable"}
    candidates=[v,str(PurePosixPath(source).parent/v)]
    if v.startswith("MOD/"): candidates.append(v[4:])
    for c in candidates:
        c=norm(c)
        if c in files: return {"status":"present","resolved":files[c].get("path",c)}
    lower={k.casefold():k for k in files}
    for c in candidates:
        c=norm(c)
        if c.casefold() in lower: return {"status":"case_mismatch","resolved":files[lower[c.casefold()]].get("path",lower[c.casefold()])}
    if v.startswith("/"): return {"status":"absolute_external_unresolved"}
    if not PurePosixPath(v).suffix: return {"status":"extensionless_unresolved"}
    return {"status":"relative_unresolved" if not v.startswith("MOD/") else "missing"}

def audit(path,map_id,title,out):
    inventory=[]; files={}; xmls={}; luas={}
    with zipfile.ZipFile(path) as z:
        bad=z.testzip()
        if bad: raise RuntimeError("CRC failed: "+bad)
        for info in z.infolist():
            if info.is_dir(): continue
            name=norm(info.filename)
            if name.startswith("/") or ".." in PurePosixPath(name).parts: raise RuntimeError("unsafe ZIP path: "+name)
            data=z.read(info); fmt=detect(data)
            if name.lower().endswith(".tde"): fmt="teardown_encrypted_ogg_tde"
            rec={"path":name,"size":info.file_size,"crc32":f"{info.CRC:08x}","sha256":sha(data),"first16":data[:16].hex(),"format":fmt}
            inventory.append(rec); files[name]=rec
            if name.lower().endswith(".vox"): rec["vox_audit"]=vox_audit(data)
            if name.lower().endswith(".xml"):
                if fmt=="rtf": rec["extension_mismatch"]="rtf_not_xml"
                else:
                    try:
                        clean,mapping=sanitize_xml(data.decode("utf-8-sig"))
                        root=ET.fromstring(clean); xmls[name]=(root,mapping)
                        rec.update(xml_parse="ok",xml_root=root.tag,xml_elements=sum(1 for _ in root.iter()),sanitized_attribute_names=mapping)
                    except Exception as e: rec.update(xml_parse="failed",xml_error=str(e))
            if name.lower().endswith(".lua"): luas[name]=data.decode("utf-8-sig",errors="replace")
    aliases=dict(files)
    roots={PurePosixPath(k).parts[0] for k in files if len(PurePosixPath(k).parts)>1}
    if len(roots)==1:
        for k in list(files):
            parts=PurePosixPath(k).parts
            if len(parts)>1: aliases.setdefault("/".join(parts[1:]),files[k])
    deps=[]; symbolic=[]; spawns=[]; lua_sites=[]; dynamic=[]
    edges=defaultdict(list)
    for src,(root,mapping) in xmls.items():
        def visit(node,anc):
            attrs=dict(node.attrib)
            for k,v in attrs.items():
                original=mapping.get(k,k)
                if original=="object": symbolic.append({"source":src,"element":node.tag,"value":v})
                elif original.lower() in PATH_ATTRS or ("/" in v and PurePosixPath(v).suffix.lower() in EXTS):
                    status=resolve(v,src,aliases); edge={"source":src,"element":node.tag,"attribute":original,"value":v,**status}; deps.append(edge)
                    if status["status"]=="present" and status.get("resolved","").lower().endswith(".xml"): edges[src].append(status["resolved"])
            if node.tag.lower()=="spawnpoint":
                spawns.append({"source":src,"parents":[{"element":a.tag,"pos":a.attrib.get("pos"),"rot":a.attrib.get("rot"),"scale":a.attrib.get("scale")} for a in anc],"pos":attrs.get("pos"),"rot":attrs.get("rot"),"world_computed":False,"safe":None})
            for child in list(node): visit(child,anc+[node])
        visit(root,[])
    for src,text in luas.items():
        for ln,line in enumerate(text.splitlines(),1):
            calls=[m.group(1) for m in CALLS.finditer(line)]
            if calls: lua_sites.append({"source":src,"line":ln,"calls":calls,"text":line.strip()[:400]})
            for m in STRINGS.finditer(line):
                val=m.group(2)
                if "/" in val and (PurePosixPath(val).suffix.lower() in EXTS or val.startswith(("MOD/","BUILT-IN/"))):
                    deps.append({"source":src,"line":ln,"attribute":"lua_literal","value":val,**resolve(val,src,aliases)})
            if calls and (".." in line or "string.format" in line or "%s" in line):
                dynamic.append({"source":src,"line":ln,"calls":calls,"text":line.strip()[:400]})
    entries=[p for p in xmls if PurePosixPath(p).name.lower() in ("main1.xml","ffa_widestreet.xml","main.xml")]
    reachable=set(); todo=deque(entries)
    while todo:
        p=todo.popleft()
        if p in reachable: continue
        reachable.add(p); todo.extend(x for x in edges[p] if x not in reachable)
    cycles=[]; visiting=set(); done=set()
    def dfs(p,stack):
        if p in visiting: cycles.append(stack+[p]); return
        if p in done: return
        visiting.add(p)
        for x in edges[p]: dfs(x,stack+[p])
        visiting.remove(p); done.add(p)
    for p in entries: dfs(p,[])
    counts=dict(Counter(x["status"] for x in deps))
    result={"id":map_id,"title":title,"archive":{"name":path.name,"bytes":path.stat().st_size,"sha256":sha(path.read_bytes()),"files":len(inventory)},"inventory":inventory,"dependency_counts":counts,"dependencies":deps,"symbolic_object_names":symbolic,"xml_entries":entries,"static_xml_reachable":sorted(reachable),"static_instance_cycles":cycles,"lua_call_sites":lua_sites,"lua_dynamic_candidates":dynamic,"spawnpoints":spawns,"limitations":["static references only; Lua was not executed","BUILT-IN resources require matching source engine","world transforms and spawn safety were not computed","archive presence does not prove scene runtime correctness","official Teardown documentation identifies .tde as encrypted .ogg audio; extension classification does not verify decryption or playback"]}
    out.mkdir(parents=True,exist_ok=True)
    (out/(map_id+".json")).write_text(json.dumps(result,ensure_ascii=False,indent=2))
    md=["# Stage A.3 — "+title,"", "Archive bytes: "+str(result["archive"]["bytes"]), "Archive SHA-256: "+result["archive"]["sha256"],"Files: "+str(len(inventory)),"Parsed XML: "+str(sum(x.get("xml_parse")=="ok" for x in inventory)),"Lua files: "+str(len(luas)),"VOX files: "+str(sum(x["format"]=="vox" for x in inventory)),"Reachable XML: "+str(len(reachable)),"Spawnpoints: "+str(len(spawns)),"","## Dependency statuses",""]
    md += ["- "+k+": "+str(v) for k,v in sorted(counts.items())]
    md += ["","## Limitations",""]+["- "+x for x in result["limitations"]]
    (out/(map_id+".md")).write_text("\n".join(md)+"\n")
    return result

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--source-dir",default="work/source"); ap.add_argument("--output-dir",default="work/stage-a3"); ap.add_argument("--download-s3",action="store_true"); a=ap.parse_args()
    src=Path(a.source_dir); out=Path(a.output_dir)
    if a.download_s3:
        import boto3
        required=["AWS_ENDPOINT_URL_S3","AWS_REGION","NEON_BUCKET","NEON_READ_ACCESS_KEY_ID","NEON_READ_SECRET_ACCESS_KEY"]
        missing=[x for x in required if not os.getenv(x)]
        if missing: raise SystemExit("Missing environment: "+", ".join(missing))
        s3=boto3.client("s3",config=Config(s3={"addressing_style":"path"}),endpoint_url=os.environ["AWS_ENDPOINT_URL_S3"],region_name=os.environ["AWS_REGION"],aws_access_key_id=os.environ["NEON_READ_ACCESS_KEY_ID"],aws_secret_access_key=os.environ["NEON_READ_SECRET_ACCESS_KEY"])
        src.mkdir(parents=True,exist_ok=True)
        bucket=os.environ["NEON_BUCKET"]
        listed=s3.list_objects_v2(Bucket=bucket)
        print("Neon bucket object keys:",[x["Key"] for x in listed.get("Contents",[])])
        for key,_ in MAPS.values():
            if not (src/key).exists():
                print("Downloading source object:",key)
                s3.download_file(bucket,key,str(src/key))
    results=[]
    for mid,(key,title) in MAPS.items():
        p=src/key
        if not p.exists(): raise SystemExit("Missing source archive: "+str(p))
        if mid=="zone9-standoff-2":
            with zipfile.ZipFile(p) as z:
                if z.testzip(): raise RuntimeError("Zone9 ZIP CRC failure")
                inv=[]
                for info in z.infolist():
                    if info.is_dir(): continue
                    data=z.read(info); inv.append({"path":norm(info.filename),"size":info.file_size,"crc32":f"{info.CRC:08x}","sha256":sha(data),"format":detect(data),"first16":data[:16].hex()})
            results.append({"id":mid,"archive_bytes":p.stat().st_size,"archive_sha256":sha(p.read_bytes()),"files":inv,"transform":"unverified","spawn":"unverified"})
        else: results.append(audit(p,mid,title,out))
    out.mkdir(parents=True,exist_ok=True)
    (out/"stage-a3-index.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print(json.dumps([{"id":x["id"],"archive_bytes":x.get("archive",{}).get("bytes",x.get("archive_bytes")),"dependencies":x.get("dependency_counts",{})} for x in results],ensure_ascii=False,indent=2))
if __name__=="__main__": main()
