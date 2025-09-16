#!/usr/bin/env python3
import os, re, json, argparse

def load_min_yaml(path):
    data = {}
    stack = [data]; indents = [0]
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            m = re.match(r'^(\s*)([^:\n]+):\s*(.*)$', raw.rstrip("\n"))
            if not m:
                continue
            i, k, v = len(m.group(1)), m.group(2).strip(), m.group(3)
            while indents and i < indents[-1]:
                stack.pop(); indents.pop()
            if v == "" or v == "|":
                node = {} if v == "" else "MULTILINE"
                stack[-1][k] = node
                if v == "":
                    stack.append(node); indents.append(i+2)
            else:
                stack[-1][k] = v.strip()
    return data

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canonical", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    bundle = {"version": "CANON v1.0", "generated_at": __import__("datetime").datetime.utcnow().isoformat()+"Z", "entities": []}
    for root, _, files in os.walk(args.canonical):
        for f in files:
            if not f.endswith(".yaml"):
                continue
            p = os.path.join(root, f)
            y = load_min_yaml(p)
            # include raw text for retrieval if needed
            try:
                raw = open(p, "r", encoding="utf-8", errors="ignore").read()
            except:
                raw = ""
            y["_raw"] = raw
            bundle["entities"].append(y)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as jf:
        json.dump(bundle, jf, ensure_ascii=False, indent=2)
    # also write JSONL
    outl = args.out.replace(".json",".jsonl")
    with open(outl, "w", encoding="utf-8") as jl:
        for e in bundle["entities"]:
            jl.write(json.dumps(e, ensure_ascii=False) + "\n")
    print(json.dumps({"ok": True, "count": len(bundle["entities"]), "out": args.out, "jsonl": outl}, indent=2))

if __name__ == "__main__":
    main()
