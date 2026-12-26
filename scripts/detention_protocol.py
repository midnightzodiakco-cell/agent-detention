#!/usr/bin/env python3
"""Detention/remediation state machine for all governed agents.

The engine is deterministic and intentionally separate from any model. Agents and
wrappers call it before and after work; the model cannot alter the counter logic.
"""
from __future__ import annotations
import argparse, json, os, tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

THRESHOLD = 3
PRACTICE_QUOTA = 50
PROOF_QUOTA = 5
BLOCKED = ("DETENTION", "ESCALATED")
DEFAULT_STATE = {
    "schema_version": 1,
    "agents": {},
    "events": [],
    "monthly": {},
    "lessons": [],
}

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

def state_path() -> Path:
    configured = os.environ.get("CYPHER_DETENTION_STATE")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".hermes/agent-detention/state.json"

def load(path: Path) -> dict[str, Any]:
    if not path.exists():
        return json.loads(json.dumps(DEFAULT_STATE))
    data = json.loads(path.read_text())
    if data.get("schema_version") != 1:
        raise ValueError("unsupported detention state schema")
    data.setdefault("lessons", [])
    migrate_active_detentions(data)
    return data

def migrate_active_detentions(data: dict[str, Any]) -> int:
    """Apply the current practice quota without changing completed repetitions."""
    changed = 0
    for a in data.get("agents", {}).values():
        for d in a.get("detentions", []):
            if d.get("status") == "ACTIVE" and d.get("practice_quota") != PRACTICE_QUOTA:
                d["practice_quota"] = PRACTICE_QUOTA
                changed += 1
    return changed

def save(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".detention-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def agent(data: dict[str, Any], name: str) -> dict[str, Any]:
    return data.setdefault("agents", {}).setdefault(name, {"state":"NORMAL", "capacities":{}, "detentions":[], "practice":[]})

def key(requirement: str, capacity: str) -> str:
    return f"{capacity}::{requirement}"

def record_failure(path: Path, name: str, capacity: str, requirement: str, expected: str, observed: str, evidence: str = "", eligible: bool = True) -> dict[str, Any]:
    data = load(path); a = agent(data, name); k = key(requirement, capacity)
    c = a["capacities"].setdefault(k, {"capacity":capacity,"requirement":requirement,"consecutive":0,"history":[]})
    event = {"timestamp":now(),"type":"failure","agent":name,"capacity":capacity,"requirement":requirement,"expected":expected,"observed":observed,"evidence":evidence,"eligible":eligible}
    if eligible:
        c["consecutive"] += 1
    # An ineligible failure (outage, unclear request) neither adds nor erases a strike.
    event["consecutive"] = c["consecutive"]
    c["history"].append(event); data["events"].append(event)
    triggered = eligible and c["consecutive"] >= THRESHOLD and a["state"] not in BLOCKED
    if triggered:
        detention = {"id": f"DET-{len(a['detentions'])+1:04d}", "opened":now(), "capacity":capacity,"requirement":requirement,"failures":c["history"][-THRESHOLD:],"status":"ACTIVE","investigation":None,"practice_quota":PRACTICE_QUOTA,"practice_passes":0}
        prior = [d for d in a["detentions"] if d["capacity"] == capacity and d["requirement"] == requirement]
        detention["occurrence"] = len(prior) + 1
        detention["repeat_flag"] = bool(prior)
        # Two detentions already failed to fix this, so a third is not offered.
        if len(prior) >= 2: detention["status"] = "ESCALATED"
        a["detentions"].append(detention); a["active_detention"] = detention["id"]
        a["state"] = "ESCALATED" if detention["status"] == "ESCALATED" else "DETENTION"
        data["events"].append({"timestamp":now(),"type":"detention_escalated" if a["state"]=="ESCALATED" else "detention_opened","agent":name,"detention_id":detention["id"],"occurrence":detention["occurrence"]})
    save(path, data)
    return {"agent":name,"state":a["state"],"capacity":capacity,"consecutive":c["consecutive"],"detention_triggered":triggered,"escalated":a["state"]=="ESCALATED","active_detention":a.get("active_detention")}

def record_success(path: Path, name: str, capacity: str, requirement: str, evidence: str = "") -> dict[str, Any]:
    data = load(path); a = agent(data, name); k = key(requirement, capacity)
    c = a["capacities"].setdefault(k, {"capacity":capacity,"requirement":requirement,"consecutive":0,"history":[]})
    c["consecutive"] = 0
    event = {"timestamp":now(),"type":"success","agent":name,"capacity":capacity,"requirement":requirement,"evidence":evidence}
    c["history"].append(event); data["events"].append(event); save(path,data)
    return {"agent":name,"state":a["state"],"capacity":capacity,"consecutive":0,"reset":True}

def investigate(path: Path, name: str, detention_id: str, assignment: str, failed_response: str, accurate_response: str, exact_failure: str, how_failed: str, why_failed: str, causes: str, prevention: str, behavior_classification: str) -> dict[str, Any]:
    data=load(path); a=agent(data,name); d=next((x for x in a["detentions"] if x["id"]==detention_id),None)
    if not d or d.get("status") != "ACTIVE": raise ValueError("active detention not found")
    fields={"assignment":assignment,"failed_response":failed_response,"accurate_response":accurate_response,"exact_failure":exact_failure,"how_failed":how_failed,"why_failed":why_failed,"causes":causes,"prevention":prevention,"behavior_classification":behavior_classification}
    if any(not str(v).strip() for v in fields.values()): raise ValueError("all investigation fields are required")
    d["investigation"]={"timestamp":now(),**fields}; data["events"].append({"timestamp":now(),"type":"investigation","agent":name,"detention_id":detention_id,**fields}); save(path,data)
    return d

def rules_for(data: dict[str, Any], name: str) -> list[dict[str, Any]]:
    return [l for l in data["lessons"] if l["agent"] == name and l["status"] != "SUPERSEDED"]

def status(path: Path, name: str) -> dict[str, Any]:
    """Return agent state plus every saved rule the agent must read before working."""
    data = load(path)
    return {**agent(data, name), "read_before_work": rules_for(data, name)}

def find(a: dict[str, Any], detention_id: str) -> dict[str, Any]:
    d = next((x for x in a["detentions"] if x["id"] == detention_id), None)
    if not d: raise ValueError("detention not found")
    return d

def norm(text: str) -> str:
    return " ".join(text.lower().split())

def require_checker(name: str, checked_by: str) -> None:
    if not checked_by.strip() or norm(checked_by) == norm(name):
        raise ValueError("must be checked by a different agent, a person or an automated test")

def missing(data: dict[str, Any], d: dict[str, Any]) -> list[str]:
    out = []
    if not d.get("investigation"): out.append("investigation")
    if d.get("competency") != "PASS": out.append("practice")
    if not d.get("lesson_id"): out.append("lesson")
    if len(d.get("proofs", [])) < PROOF_QUOTA: out.append("proof")
    return out

def discharge(data: dict[str, Any], a: dict[str, Any], name: str, d: dict[str, Any]) -> None:
    d["status"]="RELEASED"; d["released"]=now(); a["state"]="NORMAL"; a.pop("active_detention",None)
    c = a["capacities"].get(key(d["requirement"], d["capacity"]))
    if c: c["consecutive"] = 0  # A released agent starts with a clean strike count.
    data["events"].append({"timestamp":now(),"type":"detention_released","agent":name,"detention_id":d["id"]})

def auto_release(data: dict[str, Any], a: dict[str, Any], name: str, d: dict[str, Any]) -> None:
    if d["status"] == "ACTIVE" and not missing(data, d): discharge(data, a, name, d)

def practice(path: Path, name: str, detention_id: str, result: str, evidence: str = "") -> dict[str, Any]:
    data=load(path); a=agent(data,name); d=find(a,detention_id)
    if d["status"] != "ACTIVE": raise ValueError("detention is not active")
    if not d.get("investigation"): raise ValueError("investigation must pass before practice")
    if result == "PASS":
        if not evidence.strip(): raise ValueError("a passing practice unit needs evidence")
        if any(p["result"]=="PASS" and norm(p["evidence"])==norm(evidence) for p in d.get("practice",[])):
            raise ValueError("this practice unit was already used; practice on a different example")
    item={"timestamp":now(),"result":result,"evidence":evidence}; d.setdefault("practice",[]).append(item); a["practice"].append({"detention_id":detention_id,**item})
    if result == "PASS": d["practice_passes"] = d.get("practice_passes",0) + 1
    else: d["practice_passes"] = 0; d.pop("competency",None)
    if d["practice_passes"] >= d["practice_quota"]: d["competency"]="PASS"
    data["events"].append({"timestamp":now(),"type":"practice","agent":name,"detention_id":detention_id,**item})
    auto_release(data,a,name,d); save(path,data)
    return d

def lesson(path: Path, name: str, detention_id: str, mistake: str, rule: str) -> dict[str, Any]:
    """Save what went wrong and the rule that prevents it. Calling again replaces the rule."""
    data=load(path); a=agent(data,name); d=find(a,detention_id)
    if not mistake.strip() or not rule.strip(): raise ValueError("a lesson needs both the mistake and the rule")
    if not d.get("investigation"): raise ValueError("investigate before writing the lesson")
    same=[l for l in data["lessons"] if l["agent"]==name and l["capacity"]==d["capacity"] and l["requirement"]==d["requirement"]]
    if any(norm(l["rule"])==norm(rule) for l in same): raise ValueError("this rule already failed to prevent the mistake; write a different one")
    for l in same: l["status"]="SUPERSEDED"
    item={"id":f"LES-{len(data['lessons'])+1:04d}","agent":name,"detention_id":detention_id,"capacity":d["capacity"],"requirement":d["requirement"],"mistake":mistake,"rule":rule,"created":now(),"status":"ACTIVE","retests":[]}
    data["lessons"].append(item); d["lesson_id"]=item["id"]
    data["events"].append({"timestamp":now(),"type":"lesson_saved","agent":name,"detention_id":detention_id,"lesson_id":item["id"]})
    auto_release(data,a,name,d); save(path,data)
    return item

def prove(path: Path, name: str, detention_id: str, result: str, case: str, checked_by: str) -> dict[str, Any]:
    """Final exam: new examples, graded by someone other than the agent."""
    data=load(path); a=agent(data,name); d=find(a,detention_id)
    if d["status"] != "ACTIVE": raise ValueError("detention is not active")
    if d.get("competency") != "PASS" or not d.get("lesson_id"): raise ValueError("finish practice and save the lesson before the proof")
    require_checker(name, checked_by)
    if not case.strip(): raise ValueError("a proof needs a case")
    used=[p["evidence"] for p in d.get("practice",[])]+[p["case"] for p in d.get("proof_history",[])]
    if norm(case) in map(norm,used): raise ValueError("proof must use an example the agent has not seen")
    item={"timestamp":now(),"result":result,"case":case,"checked_by":checked_by}
    d.setdefault("proof_history",[]).append(item)
    if result == "PASS": d.setdefault("proofs",[]).append(item)
    else: d["proofs"]=[]
    data["events"].append({"timestamp":now(),"type":"proof","agent":name,"detention_id":detention_id,**item})
    auto_release(data,a,name,d); save(path,data)
    return d

def release(path: Path, name: str, detention_id: str) -> dict[str, Any]:
    """Safe to repeat. Release normally happens by itself once nothing is missing."""
    data=load(path); a=agent(data,name); d=find(a,detention_id)
    if d["status"] == "ESCALATED": raise ValueError("escalated: use resolve after a deep diagnosis")
    if d["status"] == "ACTIVE":
        left=missing(data,d)
        if left: raise ValueError("release still requires: " + ", ".join(left))
        discharge(data,a,name,d); save(path,data)
    return {"agent":name,"state":a["state"],"released":detention_id}

def resolve(path: Path, name: str, detention_id: str, diagnosis: str, fix: str, approved_by: str) -> dict[str, Any]:
    """Close an escalation once the underlying system problem has been fixed."""
    data=load(path); a=agent(data,name); d=find(a,detention_id)
    if d["status"] != "ESCALATED": raise ValueError("detention is not escalated")
    if not diagnosis.strip() or not fix.strip(): raise ValueError("a deep diagnosis and a fix are required")
    require_checker(name, approved_by)
    d["resolution"]={"timestamp":now(),"diagnosis":diagnosis,"fix":fix,"approved_by":approved_by}
    discharge(data,a,name,d); save(path,data)
    return {"agent":name,"state":a["state"],"resolved":detention_id}

def retest(path: Path, name: str, lesson_id: str, result: str, case: str, checked_by: str) -> dict[str, Any]:
    """Training-day check that a saved rule still works."""
    data=load(path); l=next((x for x in data["lessons"] if x["id"]==lesson_id and x["agent"]==name),None)
    if not l or l["status"]=="SUPERSEDED": raise ValueError("current lesson not found")
    require_checker(name, checked_by)
    if not case.strip(): raise ValueError("a retest needs a case")
    if any(norm(t["case"])==norm(case) for t in l["retests"]): raise ValueError("retest with a new example")
    l["retests"].append({"timestamp":now(),"result":result,"case":case,"checked_by":checked_by})
    l["status"]="ACTIVE" if result=="PASS" else "NEEDS_REWRITE"
    data["events"].append({"timestamp":now(),"type":"retest","agent":name,"lesson_id":lesson_id,"result":result}); save(path,data)
    return l

def monthly(path: Path, name: str, period: str, choice: str | None = None) -> dict[str, Any]:
    data=load(path); a=agent(data,name); assigned=[d["capacity"] for d in a["detentions"] if d.get("opened","")[:7]==period or d.get("status") in ("ACTIVE","ESCALATED")]
    plan={"agent":name,"period":period,"mode":"ASSIGNED" if assigned else "FREE_CHOICE","subjects":sorted(set(assigned)) if assigned else ([choice] if choice else [])}
    plan["retest"]=[{"lesson_id":l["id"],"rule":l["rule"]} for l in rules_for(data,name) if l["capacity"] in assigned]
    data["monthly"][f"{name}:{period}"]=plan; save(path,data); return plan

def migrate_policy(path: Path) -> dict[str, Any]:
    data = load(path)
    changed = migrate_active_detentions(data)
    save(path, data)
    active = sum(1 for a in data.get("agents", {}).values() for d in a.get("detentions", []) if d.get("status") == "ACTIVE")
    return {"practice_quota": PRACTICE_QUOTA, "active_detentions_updated": changed, "active_detentions": active}

def main() -> None:
    p=argparse.ArgumentParser(); p.add_argument("--state",default=str(state_path())); sub=p.add_subparsers(dest="cmd",required=True)
    f=sub.add_parser("failure"); f.add_argument("agent"); f.add_argument("capacity"); f.add_argument("requirement"); f.add_argument("expected"); f.add_argument("observed"); f.add_argument("--evidence",default=""); f.add_argument("--ineligible",action="store_true")
    s=sub.add_parser("success"); s.add_argument("agent"); s.add_argument("capacity"); s.add_argument("requirement"); s.add_argument("--evidence",default="")
    st=sub.add_parser("status"); st.add_argument("agent")
    inv=sub.add_parser("investigate"); inv.add_argument("agent"); inv.add_argument("detention_id"); inv.add_argument("assignment"); inv.add_argument("failed_response"); inv.add_argument("accurate_response"); inv.add_argument("exact_failure"); inv.add_argument("how_failed"); inv.add_argument("why_failed"); inv.add_argument("causes"); inv.add_argument("prevention"); inv.add_argument("behavior_classification")
    pr=sub.add_parser("practice"); pr.add_argument("agent"); pr.add_argument("detention_id"); pr.add_argument("result",choices=["PASS","FAIL"]); pr.add_argument("--evidence",default="")
    r=sub.add_parser("release"); r.add_argument("agent"); r.add_argument("detention_id")
    le=sub.add_parser("lesson"); le.add_argument("agent"); le.add_argument("detention_id"); le.add_argument("mistake"); le.add_argument("rule")
    pv=sub.add_parser("prove"); pv.add_argument("agent"); pv.add_argument("detention_id"); pv.add_argument("result",choices=["PASS","FAIL"]); pv.add_argument("--case",required=True); pv.add_argument("--checked-by",required=True)
    rt=sub.add_parser("retest"); rt.add_argument("agent"); rt.add_argument("lesson_id"); rt.add_argument("result",choices=["PASS","FAIL"]); rt.add_argument("--case",required=True); rt.add_argument("--checked-by",required=True)
    rs=sub.add_parser("resolve"); rs.add_argument("agent"); rs.add_argument("detention_id"); rs.add_argument("diagnosis"); rs.add_argument("fix"); rs.add_argument("--approved-by",required=True)
    m=sub.add_parser("monthly"); m.add_argument("agent"); m.add_argument("period"); m.add_argument("--choice")
    mp=sub.add_parser("migrate-policy")
    a=p.parse_args(); path=Path(a.state)
    if a.cmd=="failure": out=record_failure(path,a.agent,a.capacity,a.requirement,a.expected,a.observed,a.evidence,not a.ineligible)
    elif a.cmd=="success": out=record_success(path,a.agent,a.capacity,a.requirement,a.evidence)
    elif a.cmd=="status": out=status(path,a.agent)
    elif a.cmd=="investigate": out=investigate(path,a.agent,a.detention_id,a.assignment,a.failed_response,a.accurate_response,a.exact_failure,a.how_failed,a.why_failed,a.causes,a.prevention,a.behavior_classification)
    elif a.cmd=="practice": out=practice(path,a.agent,a.detention_id,a.result,a.evidence)
    elif a.cmd=="release": out=release(path,a.agent,a.detention_id)
    elif a.cmd=="lesson": out=lesson(path,a.agent,a.detention_id,a.mistake,a.rule)
    elif a.cmd=="prove": out=prove(path,a.agent,a.detention_id,a.result,a.case,a.checked_by)
    elif a.cmd=="retest": out=retest(path,a.agent,a.lesson_id,a.result,a.case,a.checked_by)
    elif a.cmd=="resolve": out=resolve(path,a.agent,a.detention_id,a.diagnosis,a.fix,a.approved_by)
    elif a.cmd=="monthly": out=monthly(path,a.agent,a.period,a.choice)
    else: out=migrate_policy(path)
    print(json.dumps(out,indent=2,sort_keys=True))

if __name__ == "__main__": main()
