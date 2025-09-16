#!/usr/bin/env python3
import os, json, argparse, re

REQUIRED = ["id","name","category","description","source"]

def load_min_yaml(path):
    data = {}
    stack = [data]
    indents = [0]
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    # Very simple YAML parser for our structure
    current = data
    path_stack = []
    for line in lines:
        if not line.strip():
            continue
        m = re.match(r'^(\s*)([^:\n]+):\s*(.*)$', line.rstrip("\n"))
        if not m:
            continue
        indent = len(m.group(1))
        key = m.group(2).strip()
        val = m.group(3)
        while indents and indent < indents[-1]:
            stack.pop()
            indents.pop()
        if val == "" or val == "|":
            # create nested dict or multiline; store placeholder
            stack[-1][key] = {} if val == "" else "MULTILINE"
            if val == "":
                stack.append(stack[-1][key])
                indents.append(indent+2)
        else:
            stack[-1][key] = val.strip()
    return data

def validate_entity(path):
    data = load_min_yaml(path)
    errs = []
    for k in REQUIRED:
        if k not in data:
            errs.append(f"Missing {k}")
    cat = data.get("category","")
    if cat not in ["characters","locations","magic","events","scenes","misc"]:
        errs.append(f"Invalid category {cat}")
    if "source" not in data:
        errs.append("Missing source")
    return errs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("canonical_root")
    ap.add_argument("schema_dir")  # unused but kept for interface
    args = ap.parse_args()
    total = ok = 0
    errors = {}
    for root, _, files in os.walk(args.canonical_root):
        for f in files:
            if f.endswith(".yaml"):
                total += 1
                p = os.path.join(root, f)
                e = validate_entity(p)
                if e:
                    errors[p] = e
                else:
                    ok += 1
    print(json.dumps({"total": total, "ok": ok, "fail": len(errors), "errors": errors}, indent=2))

if __name__ == "__main__":
    main()
