#!/usr/bin/env python3
import os, json, argparse, math, re
try:
    import numpy as np
except Exception:
    np = None

def cosine(a, b):
    s = sum(x*y for x,y in zip(a,b))
    na = math.sqrt(sum(x*x for x in a)) or 1.0
    nb = math.sqrt(sum(y*y for y in b)) or 1.0
    return s/(na*nb)

def load_embeddings(dir_path):
    embs = []
    metas = []
    # Prefer embeddings.jsonl for portability
    with open(os.path.join(dir_path, "embeddings.jsonl"), "r", encoding="utf-8") as f:
        for line in f:
            obj = json.loads(line)
            embs.append(obj["vector"])
            metas.append({"id": obj["id"], **obj.get("metadata",{})})
    return embs, metas

def load_chunks_for_lookup(dir_path):
    # optional: to include original text in results
    text_map = {}
    for root, _, files in os.walk(dir_path):
        for f in files:
            if f.endswith(".jsonl"):
                p = os.path.join(root, f)
                with open(p, "r", encoding="utf-8", errors="ignore") as fin:
                    for line in fin:
                        try: obj = json.loads(line)
                        except: continue
                        text_map[obj.get("chunk_id","")] = obj.get("text","")
    return text_map

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--embeddings", required=True)
    ap.add_argument("--config", required=True)
    args = ap.parse_args()

    # Load config (yaml or json). We'll accept either; if yaml-like we'll parse trivially.
    cfg_text = open(args.config, "r", encoding="utf-8", errors="ignore").read()
    cfg = {"retrieval": {"k": 8, "filters": {}}}
    # naive yaml key finding
    m = re.search(r'k\s*:\s*(\d+)', cfg_text)
    if m: cfg["retrieval"]["k"] = int(m.group(1))

    embs, metas = load_embeddings(args.embeddings)
    # store as a simple DB folder
    out_dir = os.path.join(os.path.dirname(args.embeddings), "vectordb")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "metas.jsonl"), "w", encoding="utf-8") as f:
        for m in metas:
            f.write(json.dumps(m) + "\n")
    with open(os.path.join(out_dir, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

    # quick smoke: pick a couple of terms as queries; build a temp embedding with the same hash method used upstream
    def q_embed(q):
        import hashlib, re, math
        toks = re.findall(r"[a-zA-Z']+", q.lower())
        dim = len(embs[0]) if embs else 384
        vec = [0.0]*dim
        for tok in toks:
            h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
            idx = h % dim
            sign = -1.0 if (h >> 1) & 1 else 1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v*v for v in vec)) or 1.0
        return [v/norm for v in vec]

    # run two canned queries
    queries = ["Shattered Spire", "Vitaflow Rot tether"]
    results = {}
    for q in queries:
        qv = q_embed(q)
        sims = [(i, cosine(qv, v)) for i, v in enumerate(embs)]
        sims.sort(key=lambda t: t[1], reverse=True)
        topk = sims[:cfg["retrieval"]["k"]]
        records = []
        for idx, score in topk:
            m = metas[idx]
            records.append({"id": m["id"], "file": m.get("file",""), "score": round(score, 4)})
        results[q] = records

    with open(os.path.join(out_dir, "smoke_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(json.dumps({"ok": True, "embeddings": len(embs), "k": cfg["retrieval"]["k"], "smoke": {k: v[:3] for k,v in results.items()}}, indent=2))

if __name__ == "__main__":
    main()
