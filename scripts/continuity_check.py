#!/usr/bin/env python3
import os, re, json, argparse

def load_min_yaml(path):
    data = {}
    stack = [data]; ind = [0]
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            m = re.match(r'^(\s*)([^:\n]+):\s*(.*)$', raw.rstrip("\n"))
            if not m: 
                continue
            i, k, v = len(m.group(1)), m.group(2).strip(), m.group(3)
            while ind and i < ind[-1]:
                stack.pop(); ind.pop()
            if v == "" or v == "|":
                node = {} if v == "" else "MULTILINE"
                stack[-1][k] = node
                if v == "":
                    stack.append(node); ind.append(i+2)
            else:
                stack[-1][k] = v.strip()
    return data

def read_text_from_file(path):
    txt = ""
    if path.endswith(".md") or path.endswith(".txt"):
        try: txt = open(path, "r", encoding="utf-8", errors="ignore").read()
        except: txt = ""
    elif path.endswith(".yaml") or path.endswith(".yml"):
        y = load_min_yaml(path)
        # prefer description/content fields
        for k in ["content", "description", "body", "text"]:
            if k in y and isinstance(y[k], str):
                txt = y[k]
                break
        if not txt:
            try: txt = open(path, "r", encoding="utf-8", errors="ignore").read()
            except: pass
    return txt

def collect_canonical(canonical_root):
    names = {"characters": set(), "locations": set(), "magic": set(), "events": set(), "scenes": set(), "misc": set()}
    files = []
    for root, _, fs in os.walk(canonical_root):
        for f in fs:
            if f.endswith(".yaml"):
                p = os.path.join(root, f); files.append(p)
                y = load_min_yaml(p)
                cat = y.get("category","misc").strip()
                nm = y.get("name", f).strip()
                if cat in names:
                    names[cat].add(nm)
                else:
                    names["misc"].add(nm)
    return names

def continuity_checks(expanded_root, canon_names):
    issues = []
    files = []
    for root, _, fs in os.walk(expanded_root):
        for f in fs:
            if f.endswith((".md",".txt",".yaml",".yml")):
                files.append(os.path.join(root, f))
    if not files:
        return {"summary":{"files_scanned":0,"issues_total":0,"high":0,"medium":0,"low":0,"checks_run":["name_presence","magic_cost_reference","location_climate_contradiction","novella_ref_consistency"]},"issues":[]}
    # climate contradictions (simple keyword pairs)
    contradictions = [("desert","rainforest"),("arctic","tropical"),("permafrost","monsoon"),("scorching","blizzard")]
    magic_names = {m.lower() for m in canon_names.get("magic",set())}
    character_names = canon_names.get("characters", set())
    highs=meds=lows=0
    for fp in files:
        txt = read_text_from_file(fp)
        lo = txt.lower()
        # name presence: if file seems tied to a character (filename contains a canonical name), ensure name in text
        basename = os.path.basename(fp).lower()
        for cname in character_names:
            c_lo = cname.lower()
            if c_lo in basename and c_lo not in lo:
                issues.append({"file": fp, "check":"name_presence", "severity":"medium", "message": f"Character name '{cname}' appears in filename but not in content."})
                meds += 1
                break
        # magic cost reference: if any known magic is mentioned, require 'cost' or equivalent
        if any(m in lo for m in magic_names):
            if not re.search(r'\b(cost|price|tithe|wound|exhaust(ion|ed)|sacrifice|debt)s?\b', lo):
                issues.append({"file": fp, "check":"magic_cost_reference","severity":"high","message":"Magic referenced without nearby cost/price/sacrifice terms."})
                highs += 1
        # climate contradictions
        for a,b in contradictions:
            if a in lo and b in lo:
                issues.append({"file": fp,"check":"location_climate_contradiction","severity":"medium","message":f"Potential climate contradiction: '{a}' and '{b}' both present."})
                meds += 1
                break
        # novella ref consistency: if mentions 'novella-' IDs, ensure at least one other matching ref exists
        novellas = re.findall(r'novella[-\s]?(\d+(?:\.\d+)*)', lo)
        if len(set(novellas))==1 and len(novellas)>=1:
            issues.append({"file": fp,"check":"novella_ref_consistency","severity":"low","message":"Mentions a single novella ID only; cross-references may be missing."})
            lows += 1
    return {"summary":{"files_scanned":len(files),"issues_total":len(issues),"high":highs,"medium":meds,"low":lows,"checks_run":["name_presence","magic_cost_reference","location_climate_contradiction","novella_ref_consistency"]},"issues":issues}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--canonical", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    canon_names = collect_canonical(args.canonical)
    report = continuity_checks(args.input, canon_names)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(json.dumps({"ok": True, "summary": report["summary"]}, indent=2))

if __name__ == "__main__":
    main()
