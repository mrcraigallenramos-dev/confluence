#!/usr/bin/env python3
import os, re, json, argparse, random

GRIM = set("rot rust ash blood iron scar ruin knife knives wound bleak shadow void grave debt gore corpse fetid frost choke bone salt shatter spire".split())
ROMANCE = set("yearn yearning longing ache desire kiss vow oath forbidden tender intimacy touch breath bruise betrayal trust mercy".split())
UPBEAT = set("joy joyful cheerful sunny sunshine happy cozy delightful playful whimsical lighthearted".split())

def read_text(path):
    try:
        return open(path,"r",encoding="utf-8",errors="ignore").read().lower()
    except:
        return ""

def score_text(t):
    words = re.findall(r"[a-z']+", t)
    wset = set(words)
    grim = len([w for w in words if w in GRIM])
    romance = len([w for w in words if w in ROMANCE])
    upbeat = len([w for w in words if w in UPBEAT])
    length = max(1, len(words))
    g_rate = grim/length; r_rate = romance/length; u_rate = upbeat/length
    score = (g_rate*0.6 + r_rate*0.5 - u_rate*0.4) * 1000  # heuristic
    cls = "grimdark_romantasy" if (grim>2 and romance>1 and score>0.6) else ("potentially_upbeat" if u_rate>0.004 and grim<2 else "neutral_or_bland")
    return {"grim":grim,"romance":romance,"upbeat":upbeat,"g_rate":round(g_rate,4),"r_rate":round(r_rate,4),"u_rate":round(u_rate,4),"score":round(score,3),"classification":cls}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--model_model", required=False)  # accepted but unused
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    files = []
    for root, _, fs in os.walk(args.input):
        for f in fs:
            if f.endswith((".md",".txt",".yaml",".yml")):
                files.append(os.path.join(root, f))
    sample = files[:50]
    results = []
    for fp in sample:
        t = read_text(fp)
        if not t.strip():
            continue
        s = score_text(t)
        s["file"] = fp
        results.append(s)
    if results:
        conf = sum(1 for r in results if r["classification"]=="grimdark_romantasy")/len(results)
    else:
        conf = 0.0
    report = {"generated_at": __import__("datetime").datetime.utcnow().isoformat()+"Z", "sampled_count": len(results), "total_candidates": len(files), "tone_conformance": round(conf,3), "details": results}
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(json.dumps({"ok": True, "tone_conformance": report["tone_conformance"], "sampled": report["sampled_count"]}, indent=2))

if __name__ == "__main__":
    main()
