#!/usr/bin/env python3
"""Create conservative source-to-target bone mapping candidates for HERO STRIKE."""
from __future__ import annotations
import argparse, json
from pathlib import Path

# Canonical KinemIQ humanoid bones. Leaf/face/cloth bones are deliberately not
# mapped onto unrelated target bones.
CANON = {
 "root":["root","ROOT_161","_rootJoint","GLTF_created_0_rootJoint"],
 "pelvis":["pelvis","WAIST_154","waist_joint_025","spine_156","Bone_36"],
 "spine_01":["spine_01","SPINE1_153","chest_joint_049","spine.001_143"],
 "spine_02":["spine_02","SPINE2_152","belly_joint_048","spine.002_142"],
 "spine_03":["spine_03","SPINE3_151","chest_joint_049","spine.003_141"],
 "neck_01":["neck_01","NECK_121","neck_joint_096","spine.004_94"],
 "Head":["Head","HEAD_120","head_joint_097","face_91"],
 "clavicle_l":["clavicle_l","CLAVICLE_L_145","clavicle_l_joint_050","shoulder.L_117"],
 "upperarm_l":["upperarm_l","SHOULDER_L_142","arm_l00_joint_052","upper_arm.L_116"],
 "lowerarm_l":["lowerarm_l","ELBOW_L_141","arm_l01_joint_053","forearm.L_115"],
 "hand_l":["hand_l","WRIST_L_139","hand_l_joint_054","hand.L_114"],
 "clavicle_r":["clavicle_r","CLAVICLE_R_55","clavicle_r_joint_072","shoulder.R_140"],
 "upperarm_r":["upperarm_r","SHOULDER_R_52","arm_r00_joint_074","upper_arm.R_139"],
 "lowerarm_r":["lowerarm_r","ELBOW_R_51","arm_r01_joint_075","forearm.R_138"],
 "hand_r":["hand_r","WRIST_R_49","hand_r_joint_076","hand.R_137"],
 "thigh_l":["thigh_l","THIGH_L_26","leg_l00_joint_026","thigh.L_150"],
 "calf_l":["calf_l","CLANK_L_25","leg_l01_joint_027","shin.L_149"],
 "foot_l":["foot_l","TOE1_L_17","foot_l_joint_028","foot.L_148"],
 "thigh_r":["thigh_r","THIGH_R_14","leg_r00_joint_031","thigh.R_155"],
 "calf_r":["calf_r","CLANK_R_13","leg_r01_joint_032","shin.R_154"],
 "foot_r":["foot_r","TOE1_R_5","foot_r_joint_033","foot.R_153"],
}

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--profile",type=Path,required=True)
 ap.add_argument("--output",type=Path,required=True)
 a=ap.parse_args()
 profile=json.loads(a.profile.read_text(encoding="utf-8"))
 rows=[]
 for hero in profile["characters"]:
  name=Path(hero["file"]).stem
  all_names=[]
  for skin in hero.get("skins",[]): all_names.extend(skin.get("joint_names",[]))
  available=set(all_names)
  mapping={}
  for src,aliases in CANON.items():
   hits=[x for x in aliases if x in available]
   mapping[src]={"target":hits[0] if hits else None,
                 "confidence":"high" if hits else "unresolved",
                 "candidates":hits}
  mapped=sum(v["target"] is not None for v in mapping.values())
  # Sung Jin-Woo's four separate skins use generic Bone names. Never infer
  # semantics from list order: require bind-pose/position-based analysis.
  if name=="sung-jin-woo":
   status="manual_spatial_mapping_required"
  elif mapped >= 17:
   status="candidate_map_ready_for_pose_validation"
  else:
   status="incomplete_map_requires_review"
  rows.append({"character":name,"joint_count":len(available),"mapped_core_bones":mapped,
               "core_bone_total":len(CANON),"status":status,"mapping":mapping})
 out={"schema":1,"method":"exact-name conservative aliases; no guessed positional assignments",
      "source_skeleton":"KinemIQ humanoid (66-joint animation rig)",
      "characters":rows,
      "safety_note":"Mappings are candidates only. Do not ship until rest-pose alignment, limb-side, rotation-axis and deformation tests pass."}
 a.output.parent.mkdir(parents=True,exist_ok=True)
 a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 print(json.dumps({"characters":[{"character":x["character"],"mapped":x["mapped_core_bones"],"total":x["core_bone_total"],"status":x["status"]} for x in rows]},indent=2))
 if len(rows)!=8: raise SystemExit("Expected eight character mappings")
 if any(x["status"]=="incomplete_map_requires_review" for x in rows):
  raise SystemExit("At least one character has insufficient exact-name mapping")
 print("RETARGET_MAPPING_CANDIDATES_OK")
if __name__=="__main__": main()
