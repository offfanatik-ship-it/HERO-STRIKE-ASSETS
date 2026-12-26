#!/usr/bin/env python3
import struct
from vox_mesh import parse_vox_metadata

def s(value):
    raw=value.encode("utf-8")
    return struct.pack("<i",len(raw))+raw

def d(items):
    return struct.pack("<i",len(items))+b"".join(s(k)+s(v) for k,v in items.items())

def chunk(name,content,children=b""):
    return name.encode("ascii")+struct.pack("<II",len(content),len(children))+content+children

def run():
    rgba=bytes([10,20,30,255])*256
    matl=struct.pack("<i",1)+d({"_type":"_metal","_metal":"0.8","_rough":"0.2"})
    shape=struct.pack("<i",7)+d({"_name":"door-L"})+struct.pack("<i",1)+struct.pack("<i",0)+d({})
    children=chunk("RGBA",rgba)+chunk("MATL",matl)+chunk("nSHP",shape)
    main=chunk("MAIN",b"",children)
    raw=b"VOX "+struct.pack("<I",150)+main
    result=parse_vox_metadata(raw)
    assert result["chunk_counts"]["MATL"]==1
    assert result["materials"][0]["properties"]["_type"]=="_metal"
    assert result["nodes"][0]["name"]=="door-L"
    assert len(result["palette_rgba"])==256
    print("VOX metadata self-test passed: RGBA palette, MATL dictionary, named nSHP object")
if __name__=="__main__": run()
