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
}
PATH_ATTRS = {"file","path","src","texture","material","script","model","brush","prefab","heightmap","sound","image","type"}
EXTS = (".xml",".vox",".lua",".png",".jpg",".jpeg",".dds",".ogg",".tga",".wav",".glb",".gltf",".tde")
CALLS = re.compile(r"\b(Load[A-Za-z0-9_]*|Create[A-Za-z0-9_]*|SpawnLayer|Spawn|StartLevel|Vox|Heightmap|GetString|Include|dofile|require)\s*\(")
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

def extract_path(value):
    """Extract a Teardown path, preserving spaces and stopping at the actual file extension."""
    v=value.strip().replace("\\","/")
    ext=r"(?:xml|vox|lua|png|jpe?g|dds|ogg|tga|wav|glb|gltf|tde)"
    m=re.search(r"((?:MOD|BUILT-IN|LEVEL)/.*?\."+ext+r"(?::[A-Za-z0-9_.-]+)?)",v,re.IGNORECASE)
    if m: return m.group(1).rstrip(",;)")
    m=re.search(r"(?:instance|brush|file|path)=([^,]+)",v,re.IGNORECASE)
    if m:
        candidate=m.group(1).strip().strip("\"'")
        if PurePosixPath(candidate).suffix.lower() in EXTS: return candidate
    if v.startswith(("../","./","/")) and PurePosixPath(v).suffix.lower() in EXTS: return v
    if v.startswith(("MOD/","BUILT-IN/","LEVEL/")): return v.rstrip(",;)")
    return None

def resolve(value,source,files):
    v=value.strip().replace("\\","/")
    if not v or v.startswith(("http://","https://","data:")): return {"status":"not_local"}
    if v.upper().startswith("BUILT-IN/"): return {"status":"builtin_unavailable"}
    candidates=[v,str(PurePosixPath(source).parent/v)]
    if v.startswith("MOD/"): candidates.append(v[4:])
    for candidate in candidates:
        candidate=norm(candidate)
        if candidate in files: return {"status":"present","resolved":files[candidate].get("path",candidate)}
    lower={k.casefold():k for k in files}
    for candidate in candidates:
        candidate=norm(candidate)
        if candidate.casefold() in lower: return {"status":"case_mismatch","resolved":files[lower[candidate.casefold()]].get("path",lower[candidate.casefold()])}
    if v.startswith("/"): return {"status":"absolute_external_unresolved"}
    if not PurePosixPath(v).suffix: return {"status":"extensionless_unresolved"}
    return {"status":"relative_unresolved" if not v.startswith("MOD/") else "missing"}

def glb_audit(data):
    result={"valid_header":False,"version":None,"declared_length":None,"json":None,"errors":[]}
    if len(data)<20 or data[:4]!=b"glTF":
        result["errors"].append("invalid GLB header"); return result
    magic,version,total=struct.unpack_from("<4sII",data,0)
    result.update(valid_header=True,version=version,declared_length=total)
    if total!=len(data): result["errors"].append("declared GLB length differs from byte length")
    pos=12; doc=None; bin_bytes=0
    while pos+8<=min(total,len(data)):
        size,kind=struct.unpack_from("<II",data,pos); pos+=8
        if pos+size>len(data): result["errors"].append("GLB chunk exceeds file bounds"); break
        chunk=data[pos:pos+size]; pos+=size
        if kind==0x4E4F534A:
            try: doc=json.loads(chunk.rstrip(b"\\x00 ").decode("utf-8"))
            except Exception as exc: result["errors"].append("JSON chunk parse failed: "+str(exc))
        elif kind==0x004E4942: bin_bytes=size
    if doc is None: return result
    result["json"]={"asset":doc.get("asset"),"scene":doc.get("scene"),"scenes":doc.get("scenes",[]),
        "nodes":[{"index":i,"name":n.get("name"),"mesh":n.get("mesh"),"children":n.get("children",[]),"translation":n.get("translation"),"rotation":n.get("rotation"),"scale":n.get("scale"),"matrix":n.get("matrix")} for i,n in enumerate(doc.get("nodes",[]))],
        "meshes":[{"index":i,"name":m.get("name"),"primitives":len(m.get("primitives",[])),"materials":[p.get("material") for p in m.get("primitives",[])]} for i,m in enumerate(doc.get("meshes",[]))],
        "accessors":[{"index":i,"type":a.get("type"),"count":a.get("count"),"min":a.get("min"),"max":a.get("max")} for i,a in enumerate(doc.get("accessors",[])) if a.get("type")=="VEC3"],
        "materials":[{"index":i,"name":m.get("name"),"alphaMode":m.get("alphaMode","OPAQUE"),"doubleSided":m.get("doubleSided",False),"pbrMetallicRoughness":m.get("pbrMetallicRoughness"),"emissiveFactor":m.get("emissiveFactor")} for i,m in enumerate(doc.get("materials",[]))],
        "textures":len(doc.get("textures",[])),"images":len(doc.get("images",[])),"node_count":len(doc.get("nodes",[])),"mesh_count":len(doc.get("meshes",[])),"primitive_count":sum(len(m.get("primitives",[])) for m in doc.get("meshes",[])),"bin_chunk_bytes":bin_bytes}
    return result

def strip_lua_comments(source):
    """Remove Lua line/long comments while preserving quoted strings and line numbers."""
    out=[]; i=0; n=len(source); state="code"; long_close=None
    while i<n:
        if state=="line_comment":
            if source[i]=="\n": out.append("\n"); state="code"
            else: out.append(" ")
            i+=1; continue
        if state in ("long_comment","long_string"):
            if source.startswith(long_close,i):
                out.extend(" " for _ in long_close); i+=len(long_close); state="code"; continue
            ch=source[i]; out.append("\n" if ch=="\n" else " "); i+=1; continue
        if state in ("single","double"):
            ch=source[i]; out.append(ch); i+=1
            if ch=="\\" and i<n:
                out.append(source[i]); i+=1
            elif (state=="single" and ch=="'") or (state=="double" and ch=='"'):
                state="code"
            continue
        if source.startswith("--",i):
            match=re.match(r"--(\[=*\[)",source[i:])
            if match:
                opener=match.group(1); equals=opener[1:-1]
                long_close="]"+equals+"]"; out.extend(" " for _ in opener)
                i+=2+len(opener); state="long_comment"; continue
            out.extend("  "); i+=2; state="line_comment"; continue
        if source[i] in ("'","\""):
            quote=source[i]; out.append(quote); i+=1
            state="single" if quote=="'" else "double"; continue
        if source[i]=="[":
            match=re.match(r"(\[=*\[)",source[i:])
            if match:
                opener=match.group(1); equals=opener[1:-1]
                long_close="]"+equals+"]"; out.extend(opener); i+=len(opener)
                state="long_string"; continue
        out.append(source[i]); i+=1
    return "".join(out)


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
    deps=[]; symbolic=[]; spawns=[]; lua_sites=[]; dynamic=[]; scene_nodes=[]
    edges=defaultdict(list)
    scene_tags={"vox","voxbox","instance","brush","spawnpoint","location","rope","joint","compound","environment","voxscript","script"}
    def raw_transform(node,mapping):
        attrs={mapping.get(k,k):v for k,v in node.attrib.items()}
        return {k:attrs[k] for k in ("pos","rot","scale") if k in attrs}
    for src,(root,mapping) in xmls.items():
        def visit(node,anc):
            attrs=dict(node.attrib)
            tag=str(node.tag)
            if tag.lower() in scene_tags:
                chain=[]
                for parent in anc:
                    p_attrs={mapping.get(k,k):v for k,v in parent.attrib.items()}
                    chain.append({"tag":str(parent.tag),"name":p_attrs.get("name"),"transform":raw_transform(parent,mapping)})
                chain.append({"tag":tag,"name":mapping.get("name","name") in attrs and attrs.get(mapping.get("name","name")) or attrs.get("name"),"transform":raw_transform(node,mapping)})
                resource={mapping.get(k,k):v for k,v in attrs.items() if mapping.get(k,k).lower() in {"file","path","instance","vox","model","script"}}
                scene_nodes.append({"source_file":src,"element":tag,"name":chain[-1]["name"],"resource_attributes":resource,
                    "local_transform_raw":chain[-1]["transform"],"ancestor_chain_raw":chain,
                    "composed_transform":None,"world_transform_status":"requires_exact_source_engine_calibration"})
            for k,v in attrs.items():
                original=mapping.get(k,k)
                if original=="object": symbolic.append({"source":src,"element":node.tag,"value":v})
                else:
                    candidate=extract_path(v) if original.lower()!="name" else None
                    if original.lower()=="name" and extract_path(v):
                        symbolic.append({"source":src,"element":node.tag,"attribute":"name","path_like_label":v})
                    if candidate:
                        selector=None
                        if ":" in candidate:
                            base,tail=candidate.rsplit(":",1)
                            if PurePosixPath(base).suffix.lower()==".vox":
                                candidate=base; selector=tail
                        status=resolve(candidate,src,aliases)
                        edge={"source":src,"element":node.tag,"attribute":original,"value":candidate,**status}
                        if selector:
                            edge["object_selector"]=selector
                            symbolic.append({"source":src,"element":node.tag,"attribute":original,"object_selector":selector,"vox_file":candidate})
                        deps.append(edge)
                        if status["status"]=="present" and status.get("resolved","").lower().endswith(".xml"): edges[src].append(status["resolved"])
            if node.tag.lower()=="spawnpoint":
                spawns.append({"source":src,"parents":[{"element":a.tag,"pos":a.attrib.get("pos"),"rot":a.attrib.get("rot"),"scale":a.attrib.get("scale")} for a in anc],"pos":attrs.get("pos"),"rot":attrs.get("rot"),"world_computed":False,"safe":None})
            for child in list(node): visit(child,anc+[node])
        visit(root,[])
    for src,text in luas.items():
        raw_lines=text.splitlines()
        code_lines=strip_lua_comments(text).splitlines()
        for ln,line in enumerate(code_lines,1):
            raw_line=raw_lines[ln-1] if ln-1<len(raw_lines) else line
            calls=[m.group(1) for m in CALLS.finditer(line)]
            if calls: lua_sites.append({"source":src,"line":ln,"calls":calls,"text":raw_line.strip()[:400]})
            for m in STRINGS.finditer(line):
                val=m.group(2); candidate=extract_path(val)
                if candidate:
                    deps.append({"source":src,"line":ln,"attribute":"lua_literal","value":candidate,**resolve(candidate,src,aliases)})
            if calls and (".." in line or "string.format" in line or "%s" in line):
                dynamic.append({"source":src,"line":ln,"calls":calls,"kind":"constructed_resource_candidate","text":raw_line.strip()[:400]})
            if "GetString" in calls:
                match=re.search(r"""GetString\s*\(\s*(['"])[^'"]+\1\s*,\s*(['"])(.*?)\2""",line)
                if match:
                    default_path=extract_path(match.group(3))
                    if default_path:
                        dynamic.append({"source":src,"line":ln,"calls":calls,
                            "kind":"configurable_default_path","default_path":default_path,
                            "text":raw_line.strip()[:400]})
            for call in ("LoadSound","LoadLoop","LoadImage","LoadTexture","Spawn"):
                if call in calls:
                    match=re.search(r"\b"+call+r"\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)",line)
                    if match:
                        dynamic.append({"source":src,"line":ln,"calls":[call],
                            "kind":"variable_resource_argument","argument":match.group(1),
                            "text":raw_line.strip()[:400]})
    root_xml=[p for p in xmls if PurePosixPath(p).name.lower()=="main.xml"]
    entries=[p for p in xmls if PurePosixPath(p).name.lower() in ("main1.xml","ffa_widestreet.xml")]
    if not entries: entries=root_xml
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
    occurrence_counts=dict(Counter(x["status"] for x in deps))
    unique_map={}
    for item in deps: unique_map[(item["value"],item["status"],item.get("resolved"))]=item
    counts=dict(Counter(x["status"] for x in unique_map.values()))
    result={"id":map_id,"title":title,"archive":{"name":path.name,"bytes":path.stat().st_size,"sha256":sha(path.read_bytes()),"files":len(inventory)},"inventory":inventory,"dependency_counts":counts,"dependency_occurrence_counts":occurrence_counts,"unique_dependency_count":len(unique_map),"dependencies":deps,"symbolic_object_names":symbolic,"root_xml_files":root_xml,"xml_entries":entries,"static_xml_reachable":sorted(reachable),"static_instance_cycles":cycles,"lua_call_sites":lua_sites,"lua_dynamic_candidates":dynamic,"spawnpoints":spawns,"scene_transform_nodes":scene_nodes,"scene_transform_count":len(scene_nodes),"world_transforms_approved":False,"limitations":["static references only; Lua was not executed","BUILT-IN resources require matching source engine","world transforms and spawn safety were not computed","archive presence does not prove scene runtime correctness","official Teardown documentation identifies .tde as encrypted .ogg audio; extension classification does not verify decryption or playback"]}
    out.mkdir(parents=True,exist_ok=True)
    (out/(map_id+".json")).write_text(json.dumps(result,ensure_ascii=False,indent=2))
    (out/(map_id+"-scene-transforms.json")).write_text(json.dumps({
        "map_id":map_id,"source_count":len(xmls),"node_count":len(scene_nodes),
        "world_transforms_approved":False,
        "policy":"Raw source transforms only. No composed transforms or spawn approval until calibrated against the exact Teardown build.",
        "nodes":scene_nodes
    },ensure_ascii=False,indent=2))
    md=["# Stage A.3 — "+title,"", "Archive bytes: "+str(result["archive"]["bytes"]), "Archive SHA-256: "+result["archive"]["sha256"],"Files: "+str(len(inventory)),"Parsed XML: "+str(sum(x.get("xml_parse")=="ok" for x in inventory)),"Lua files: "+str(len(luas)),"VOX files: "+str(sum(x["format"]=="vox" for x in inventory)),"Reachable XML: "+str(len(reachable)),"Spawnpoints: "+str(len(spawns)),"Scene transform nodes: "+str(len(scene_nodes)),"World transforms approved: no","","## Dependency statuses",""]
    md += ["- "+k+": "+str(v) for k,v in sorted(counts.items())]
    md += ["","## Limitations",""]+["- "+x for x in result["limitations"]]
    (out/(map_id+".md")).write_text("\n".join(md)+"\n")
    return result

def self_test():
    sample='<!-- <root 1bad="comment"/> --><root><item 2_Dirt="0.4" ok="yes"/></root>'
    clean,mapping=sanitize_xml(sample)
    parsed=ET.fromstring(clean)
    assert parsed.find("item") is not None
    assert len(mapping)==1 and list(mapping.values())==["2_Dirt"]
    assert extract_path("MOD/sounds/weapon_fire")=="MOD/sounds/weapon_fire"
    assert extract_path("MOD/war props/lantern.xml")=="MOD/war props/lantern.xml"
    assert extract_path("MOD/assets/industrial/components.vox:wall-brick-plain")=="MOD/assets/industrial/components.vox:wall-brick-plain"
    assert extract_path("10 0.6") is None
    child=b"PACK"+struct.pack("<II",4,0)+struct.pack("<I",1)
    vox=b"VOX "+struct.pack("<I",150)+b"MAIN"+struct.pack("<II",0,len(child))+child
    parsed_vox=vox_audit(vox)
    assert parsed_vox["valid_header"] and parsed_vox["chunk_counts"]["PACK"]==1
    sample='file = GetString("file", "MOD/Ground/heightmap_22.png", "script png") -- GetString("fake", "MOD/fake.vox")\n-- LoadSound("comment.ogg")\n--[[ Spawn("hidden.xml") ]]\nLoadImage(file)'
    clean_lua=strip_lua_comments(sample)
    assert len(list(CALLS.finditer(clean_lua.splitlines()[0])))==1
    assert "comment.ogg" not in clean_lua and "hidden.xml" not in clean_lua
    match=re.search(r"""GetString\s*\(\s*(['"])[^'"]+\1\s*,\s*(['"])(.*?)\2""",clean_lua)
    assert match and extract_path(match.group(3))=="MOD/Ground/heightmap_22.png"
    print("Stage A.3 self-test passed: XML sanitizer, path filtering, VOX chunk bounds, configurable Lua paths")


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--source-dir",default="work/source"); ap.add_argument("--output-dir",default="work/stage-a3"); ap.add_argument("--download-s3",action="store_true"); ap.add_argument("--self-test",action="store_true"); a=ap.parse_args()
    if a.self_test: self_test(); return
    src=Path(a.source_dir); out=Path(a.output_dir)
    if a.download_s3:
        import boto3
        required=["AWS_ENDPOINT_URL_S3","AWS_REGION","NEON_BUCKET","NEON_READ_ACCESS_KEY_ID","NEON_READ_SECRET_ACCESS_KEY"]
        missing=[x for x in required if not os.getenv(x)]
        if missing: raise SystemExit("Missing environment: "+", ".join(missing))
        s3=boto3.client("s3",config=Config(
            s3={"addressing_style":"path"},
            retries={"mode":"standard","total_max_attempts":1},
            connect_timeout=20,read_timeout=180,max_pool_connections=2),
            endpoint_url=os.environ["AWS_ENDPOINT_URL_S3"],
            region_name=os.environ["AWS_REGION"],
            aws_access_key_id=os.environ["NEON_READ_ACCESS_KEY_ID"],
            aws_secret_access_key=os.environ["NEON_READ_SECRET_ACCESS_KEY"])
        src.mkdir(parents=True,exist_ok=True)
        bucket=os.environ["NEON_BUCKET"]
        import hashlib, random, time
        from datetime import datetime, timezone
        from email.utils import parsedate_to_datetime
        from urllib.request import Request, urlopen
        from urllib.parse import quote
        from urllib.error import HTTPError, URLError
        pinned={
            "Factory_New_Year.zip":(61345817,"c2ed1c5d78d6ff62a6777aeeaf5931e3ca0f7ed683f499d7a31cdb310de8defb"),
            "3601800503__TDWF__Widestreet_____Warface_Voxel.zip":(160876855,"4847fd5aa44e1359596ca8804f437b78da0347d8b5a8a91d1cee5690efa996ad"),
        }
        def valid_cache(path,size,digest):
            if not path.exists() or path.stat().st_size!=size: return False
            h=hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b""): h.update(chunk)
            return h.hexdigest()==digest
        def retry_after(headers):
            value=(headers or {}).get("retry-after") or (headers or {}).get("Retry-After")
            if not value: return None
            try: return max(0,int(value))
            except (TypeError,ValueError):
                try:
                    dt=parsedate_to_datetime(value)
                    if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
                    return max(0,int((dt-datetime.now(timezone.utc)).total_seconds()))
                except Exception: return None
        def wait(attempt,server_delay=None):
            delay=min(60*(2**attempt),300)
            delay=min(600,max(delay,server_delay or 0))
            delay=int(delay*random.uniform(0.9,1.1))
            print(f"Neon backoff: {delay}s",flush=True)
            time.sleep(delay)
        endpoint=os.environ["AWS_ENDPOINT_URL_S3"].rstrip("/")
        for key,_ in MAPS.values():
            dest=src/key
            size,digest=pinned[key]
            if valid_cache(dest,size,digest):
                print("Using SHA-256 verified source archive:",key,size,"bytes")
                continue
            if dest.exists(): dest.unlink()
            print("Downloading exact source object:",key,flush=True)
            last_error=None
            throttled=False
            for attempt in range(4):
                try:
                    print(f"Authenticated S3 GET {attempt+1}/4: {key}",flush=True)
                    response=s3.get_object(Bucket=bucket,Key=key)
                    remote=int(response.get("ContentLength",-1))
                    if remote!=size:
                        response["Body"].close()
                        raise RuntimeError(f"Neon ContentLength mismatch for {key}: {remote} != {size}")
                    h=hashlib.sha256(); written=0
                    body=response["Body"]
                    try:
                        with dest.open("wb") as stream:
                            while True:
                                chunk=body.read(1024*1024)
                                if not chunk: break
                                stream.write(chunk); h.update(chunk); written+=len(chunk)
                    finally: body.close()
                    if written!=size or h.hexdigest()!=digest:
                        raise RuntimeError(f"Archive integrity mismatch for {key}: bytes={written}, sha256={h.hexdigest()}")
                    print("Verified authenticated Neon source:",key,written,"bytes",h.hexdigest(),flush=True)
                    last_error=None
                    break
                except Exception as exc:
                    last_error=exc; dest.unlink(missing_ok=True)
                    response_data=getattr(exc,"response",{}) or {}
                    error_data=response_data.get("Error",{}) if isinstance(response_data,dict) else {}
                    meta_data=response_data.get("ResponseMetadata",{}) if isinstance(response_data,dict) else {}
                    code=str(error_data.get("Code",""))
                    status=meta_data.get("HTTPStatusCode")
                    headers=meta_data.get("HTTPHeaders",{}) or {}
                    throttled=code.lower() in {"slowdown","throttling","throttlingexception","requestlimitexceeded"} or status in (429,503)
                    print(f"Neon GET failed: code={code or type(exc).__name__} http={status} throttled={throttled}",flush=True)
                    if attempt<3:
                        if throttled: wait(attempt,retry_after(headers))
                        else: time.sleep(min(10*(attempt+1),30))
            if last_error is not None:
                if throttled:
                    raise RuntimeError(f"Neon is throttling {key}; stopped after four bounded authenticated attempts and did not issue a public GET to the same endpoint.") from last_error
                public_url=endpoint+"/"+quote(bucket,safe="")+"/"+quote(key,safe="/")
                for attempt in range(2):
                    try:
                        print(f"Public-read credential fallback {attempt+1}/2: {key}",flush=True)
                        h=hashlib.sha256(); written=0
                        request=Request(public_url,headers={"User-Agent":"HERO-STRIKE-map-builder/1.3"})
                        with urlopen(request,timeout=180) as response, dest.open("wb") as stream:
                            remote=int(response.headers.get("Content-Length","-1"))
                            if remote!=size: raise RuntimeError(f"Public Content-Length mismatch: {remote} != {size}")
                            while True:
                                chunk=response.read(1024*1024)
                                if not chunk: break
                                stream.write(chunk); h.update(chunk); written+=len(chunk)
                        if written!=size or h.hexdigest()!=digest:
                            raise RuntimeError(f"Public archive integrity mismatch for {key}")
                        last_error=None
                        print("Verified public-read Neon source:",key,written,"bytes",h.hexdigest(),flush=True)
                        break
                    except (HTTPError,URLError,TimeoutError,OSError,RuntimeError) as exc:
                        last_error=exc; dest.unlink(missing_ok=True)
                        if getattr(exc,"code",None) in (429,503):
                            raise RuntimeError(f"Public Neon endpoint is throttling {key}; no more requests will be sent.") from exc
                        if attempt==0: wait(attempt,retry_after(getattr(exc,"headers",{})))
                if last_error is not None:
                    raise RuntimeError(f"Could not download and verify {key}: {type(last_error).__name__}: {last_error}") from last_error
    results=[]
    for mid,(key,title) in MAPS.items():
        p=src/key
        if not p.exists(): raise SystemExit("Missing source archive: "+str(p))
        results.append(audit(p,mid,title,out))

    out.mkdir(parents=True,exist_ok=True)
    (out/"stage-a3-index.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print(json.dumps([{"id":x["id"],"archive_bytes":x.get("archive",{}).get("bytes",x.get("archive_bytes")),"dependencies":x.get("dependency_counts",{})} for x in results],ensure_ascii=False,indent=2))
if __name__=="__main__": main()
