#!/usr/bin/env python3
import struct
import numpy as np
from vox_mesh import parse_vox_scene_graph

def s(v):
    b=v.encode("utf-8"); return struct.pack("<i",len(b))+b

def d(items):
    return struct.pack("<i",len(items))+b"".join(s(k)+s(v) for k,v in items.items())

def chunk(name,content,children=b""):
    return name.encode("ascii")+struct.pack("<II",len(content),len(children))+content+children

def trn(node,child,frame):
    return struct.pack("<i",node)+d({"_name":f"node-{node}"})+struct.pack("<4i",child,-1,-1,1)+d(frame)

def grp(node,children):
    return struct.pack("<i",node)+d({"_name":f"group-{node}"})+struct.pack("<i",len(children))+struct.pack("<"+"i"*len(children),*children)

def shp(node,model):
    return struct.pack("<i",node)+d({"_name":"door-L"})+struct.pack("<i",1)+struct.pack("<i",model)+d({})

def run():
    rgba=bytes([10,20,30,255])*256
    size=struct.pack("<3I",2,1,1)
    xyzi=struct.pack("<I",1)+bytes([0,0,0,1])
    matl=struct.pack("<i",1)+d({"_type":"_metal","_metal":"0.8"})
    children=(chunk("SIZE",size)+chunk("XYZI",xyzi)+chunk("RGBA",rgba)+chunk("MATL",matl)
        +chunk("nTRN",trn(1,2,{"_t":"1 2 3","_r":"4"}))
        +chunk("nGRP",grp(2,[3]))
        +chunk("nTRN",trn(3,4,{"_t":"4 5 6","_r":"17"}))
        +chunk("nSHP",shp(4,0)))
    raw=b"VOX "+struct.pack("<I",150)+chunk("MAIN",b"",children)
    result=parse_vox_scene_graph(raw)
    assert not result["errors"],result["errors"]
    assert result["scene_graph"]["roots"]==[1]
    assert result["scene_graph"]["edges"]=={1:[2],2:[3],3:[4],4:[]}
    assert result["models"][0]["size"]==[2,1,1]
    assert result["models"][0]["voxel_count"]==1
    assert result["nodes"][0]["frames"][0]["_t"]=="1 2 3"
    assert result["nodes"][2]["frames"][0]["_r"]=="17"
    assert result["materials"][0]["properties"]["_type"]=="_metal"
    assert result["nodes"][3]["models"][0]["model_id"]==0
    assert result["model_nodes"][0]["object_name"]=="node-3"
    assert result["model_nodes"][0]["transform_chain"][0]["node_id"]==3
    assert result["transform_policy"].startswith("parsed only")
    print("Raw VOX scene graph self-test passed: SIZE/XYZI, MATL, named shape, nested group and transform chain")
if __name__=="__main__": run()
