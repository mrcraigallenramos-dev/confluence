#!/usr/bin/env python3
import os, re, json, argparse, hashlib, math

def tokenize(text):
    return re.findall(r"[a-zA-Z']+", text.lower())

def hash_embed(tokens, dim=384):
    import hashlib, math
    vec = [0.0]*dim
    for tok in tokens:
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        idx = h % dim
        sign = -1.0 if (h >> 1) & 1 else 1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v*v for v in vec)) or 1.0
    return [v / norm for v in vec]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dim", type=int, default=384)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    vectors = []
    metas = []
    count = 0
    for root, _, files in os.walk(args.input):
        for f in files:
            if f.endswith(".jsonl"):
                p = os.path.join(root, f)
                with open(p, "r", encoding="utf-8", errors="ignore") as fin:
                    for line in fin:
                        try:
                            obj = json.loads(line)
                        except Exception:
                            continue
                        text = obj.get("text","")
                        tokens = tokenize(text)
                        vec = hash_embed(tokens, dim=args.dim)
                        vectors.append(vec)
                        metas.append({"chunk_id": obj.get("chunk_id",""), **obj.get("metadata",{})})
                        count += 1

    # Save embeddings.jsonl
    with open(os.path.join(args.out, "embeddings.jsonl"), "w", encoding="utf-8") as f:
        for i, v in enumerate(vectors):
            rec = {"id": metas[i].get("chunk_id") or f"row-{i}", "vector": v, "metadata": metas[i]}
            f.write(json.dumps(rec) + "\n")

    # Save meta.json
    with open(os.path.join(args.out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"count": count, "dim": args.dim}, f, indent=2)

    print(json.dumps({"ok": True, "count": count, "dim": args.dim, "out_dir": args.out}, indent=2))

if __name__ == "__main__":
    main()
