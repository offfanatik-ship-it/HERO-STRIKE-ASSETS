#!/usr/bin/env python3
"""Structural preflight for humanoid animation retarget maps; not a visual deformation test."""
from __future__ import annotations
import argparse, json, math
from pathlib import Path

PARENTS = {
 "pelvis":"root", "spine_01":"pelvis", "spine_02":"spine_01",
 "spine_03":"spine_02", "neck_01":"spine_03", "Head":"neck_01",
 "clavicle_l":"spine_03", "upperarm_l":"clavicle_l",
 "lowerarm_l":"upperarm_l", "hand_l":"lowerarm_l",
 "clavicle_r":"spine_03", "upperarm_r":"clavicle_r",
 "lowerarm_r":"upperarm_r", "hand_r":"lowerarm_r",
 "thigh_l":"pelvis", "calf_l":"thigh_l", "foot_l":"calf_l",
 "thigh_r":"pelvis", "calf_r":"thigh_r", "foot_r":"calf_r",
}
def finite_vec(v):
 return isinstance(v,list) and all(isinstance(x,(int,float)) and math.isfinite(x) for x in v)
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--profile",type=Path,required=True)
 ap.add_argument("--mapping",type=Path,required=True)
 ap.add_argument("--output",type=Path,required=True)
 a=ap.parse_args()
 profile=json.loads(a.profile.read_text(encoding="utf-8"))
 mapping=json.loads(a.mapping.read_text(encoding="utf-8"))
 prof={Path(c["file"]).stem:c for c in profile.get("characters",[])}
 rows=[]
 for hero in mapping.get("characters",[]):
  name=hero["character"]; p=prof.get(name)
  errors=[]; warnings=[]
  if not p:
   rows.append({"character":name,"status":"blocked","errors":["missing rig profile"]}); continue
  nodes={n["name"]:n for s in p.get("skins",[]) for n in s.get("joint_nodes",[])}
  index_to_name={n["index"]:n["name"] for s in p.get("skins",[]) for n in s.get("joint_nodes",[])}
  parent={n["name"]:index_to_name.get(n.get("parent_index")) for s in p.get("skins",[]) for n in s.get("joint_nodes",[])}
  used={}
  mapped=hero.get("mapping",{})
  for src,entry in mapped.items():
   target=entry.get("target")
   if target is None: continue
   if target not in nodes:
    errors.append(f"{src}: target '{target}' not in skin joint hierarchy")
    continue
   used.setdefault(target,[]).append(src)
   rec=nodes[target]
   for field,size in (("translation",3),("rotation",4),("scale",3)):
    v=rec.get(field)
    if not finite_vec(v) or len(v)!=size:
     errors.append(f"{target}: invalid {field}")
    elif field=="scale" and any(abs(x)<1e-8 for x in v):
     errors.append(f"{target}: zero scale component")
  for target,sources in used.items():
   if len(sources)>1: errors.append(f"duplicate target {target}: {sources}")
  # Check that mapped limb joints retain their expected ancestor order.
  for child,par in PARENTS.items():
   ct=mapped.get(child,{}).get("target"); pt=mapped.get(par,{}).get("target")
   if not ct or not pt or ct not in parent or pt not in parent: continue
   cur=parent.get(ct); found=False; seen=set()
   while cur and cur not in seen:
    if cur==pt: found=True; break
    seen.add(cur); cur=parent.get(cur)
   if not found: errors.append(f"hierarchy mismatch: {par} ({pt}) is not an ancestor of {child} ({ct})")
  unresolved=[k for k,v in mapped.items() if not v.get("target")]
  if unresolved: warnings.append("unresolved core bones: "+", ".join(unresolved))
  if name=="sung-jin-woo" and len(unresolved)>0:
   status="manual_spatial_mapping_required"
  elif errors: status="structural_validation_failed"
  elif unresolved: status="partial_map_requires_pose_review"
  else: status="structurally_valid_candidate_requires_visual_pose_test"
  rows.append({"character":name,"mapped_core_bones":len(mapped)-len(unresolved),
               "core_bone_total":len(mapped),"unresolved":unresolved,
               "status":status,"errors":errors,"warnings":warnings})
 out={"schema":1,"purpose":"Structural retarget-map preflight; does not certify visual deformation",
      "source_skeleton":mapping.get("source_skeleton"),"characters":rows,
      "summary":{"characters":len(rows),"structural_errors":sum(len(x.get("errors",[])) for x in rows),
                 "manual_spatial_mapping":[x["character"] for x in rows if x["status"]=="manual_spatial_mapping_required"],
                 "ready_for_visual_pose_test":[x["character"] for x in rows if x["status"]=="structurally_valid_candidate_requires_visual_pose_test"]}}
 a.output.parent.mkdir(parents=True,exist_ok=True)
 a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(out["summary"],ensure_ascii=False,indent=2))
 for row in rows:
  print(row["character"],row["status"],"mapped",row.get("mapped_core_bones"),"/",row.get("core_bone_total"))
 if len(rows)!=8: raise SystemExit("Expected exactly eight character validation rows")
 if out["summary"]["structural_errors"]: raise SystemExit("Retarget map has structural validation errors")
 print("RETARGET_MAP_STRUCTURAL_PREFLIGHT_OK")
if __name__=="__main__": main()
