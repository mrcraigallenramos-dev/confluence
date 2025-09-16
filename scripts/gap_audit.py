#!/usr/bin/env python3
import os, re, json, argparse

def load_rules(path):
    with open(path, "r", encoding="utf-8") as f:
        # File has JSON content for compatibility
        return json.load(f)

def load_min_yaml(path):
    data = {}
    stack = [data]
    indents = [0]
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            line = raw.rstrip("\n")
            if not line.strip():
                continue
            m = re.match(r'^(\s*)([^:\n]+):\s*(.*)$', line)
            if not m:
                continue
            indent = len(m.group(1))
            key = m.group(2).strip()
            val = m.group(3)
            while indents and indent < indents[-1]:
                stack.pop(); indents.pop()
            if val == "" or val == "|":
                # nested map or multiline scalar placeholder
                node = {} if val == "" else "MULTILINE"
                stack[-1][key] = node
                if val == "":
                    stack.append(node); indents.append(indent+2)
            else:
                stack[-1][key] = val.strip()
    return data

def audit_entity(yaml_path, rules):
    rec = load_min_yaml(yaml_path)
    cat = rec.get("category","misc")
    name = rec.get("name", os.path.basename(yaml_path))
    desc_present = "description" in rec
    # Extract some quick signals from filename/desc
    size_hint = 0
    try:
        # crude: file size as proxy for richness
        size_hint = os.path.getsize(yaml_path)
    except Exception:
        pass
    missing = []
    checklist = rules["checklists"].get(cat, [])
    # Our current records likely don't have detailed fields; check markers inside text
    desc_text_marker_count = 0
    # Quick read for markers like "Age:" etc.
    try:
        with open(yaml_path, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        for key in checklist:
            # consider present if "key:" appears or obvious synonym in text
            pattern = rf'\b{re.escape(key)}\s*:'
            if not re.search(pattern, txt, flags=re.IGNORECASE):
                missing.append(key)
            else:
                desc_text_marker_count += 1
    except Exception:
        missing = checklist[:]

    # Priority score: weighted by category, number of missing items, and inverse of size (smaller files prioritized)
    base_w = rules["weights"].get(cat, 1.0)
    gap_fraction = (len(missing) / max(1, len(checklist))) if checklist else 0.5
    size_penalty = 0.0 if size_hint > 4096 else 0.2  # smaller => slightly more urgent
    priority = round((base_w * (1.0 + gap_fraction) + size_penalty), 3)

    return {
        "id": rec.get("id",""),
        "name": name,
        "category": cat,
        "file": yaml_path,
        "missing": missing,
        "priority": priority,
        "desc_markers_found": desc_text_marker_count,
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canonical_dir", required=True)
    ap.add_argument("--rules_file", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    rules = load_rules(args.rules_file)
    findings = []
    for root, _, files in os.walk(args.canonical_dir):
        for f in files:
            if f.endswith(".yaml"):
                p = os.path.join(root, f)
                findings.append(audit_entity(p, rules))

    findings.sort(key=lambda r: r["priority"], reverse=True)
    report = {
        "generated_at": __import__("datetime").datetime.utcnow().isoformat()+"Z",
        "total_entities": len(findings),
        "top20_preview": findings[:20],
        "findings": findings,
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as jf:
        json.dump(report, jf, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
