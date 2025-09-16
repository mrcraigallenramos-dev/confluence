#!/usr/bin/env python3
import os, re, uuid, json, argparse, pathlib, datetime, io, sys
from collections import defaultdict

def slugify(name: str) -> str:
    import re, uuid
    name = re.sub(r"[^\w\s-]", "", name, flags=re.UNICODE)
    name = name.strip().lower()
    name = re.sub(r"[\s_-]+", "-", name)
    return name[:80] or f"entity-{uuid.uuid4().hex[:8]}"

CATEGORY_ALIASES = {
    "characters": ["character", "characters", "cast", "people", "personae", "protagonists", "antagonists"],
    "locations": ["location", "locations", "places", "setting", "settings", "world"],
    "magic": ["magic", "spells", "abilities", "powers", "artifacts", "items", "tech", "technology"],
    "events": ["event", "events", "history", "timeline", "lore"],
    "scenes": ["scene", "scenes", "chapters", "beats"],
}

def detect_category_from_heading(h: str):
    hlow = (h or "").strip().lower()
    for cat, keys in CATEGORY_ALIASES.items():
        for k in keys:
            if re.search(rf"\b{k}\b", hlow):
                return cat
    return None

def chunk_text(lines, chunk_size_words=600):
    chunks = []
    buf = []
    word_count = 0
    start_line = 1
    for i, line in enumerate(lines, start=1):
        words = len(line.split())
        if word_count + words > chunk_size_words and buf:
            chunks.append((start_line, i-1, "".join(buf)))
            buf = []
            word_count = 0
            start_line = i
        buf.append(line)
        word_count += words
    if buf:
        chunks.append((start_line, start_line+len(buf)-1, "".join(buf)))
    return chunks

def parse_file(path):
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        raw = f.read()
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = raw.split("\n")
    # Build sections from headings
    sections = []
    current = {"path": [], "start": 1, "text": []}
    heading_stack = []
    for i, line in enumerate(lines, start=1):
        m = re.match(r'^(#{1,6})\s+(.*)$', line)
        if m:
            if current["text"]:
                current["end"] = i-1
                sections.append(current)
            level = len(m.group(1))
            text = m.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, text))
            current = {"path": [t for _, t in heading_stack], "start": i, "text": [line+"\n"]}
        else:
            current["text"].append(line+"\n")
    if current["text"]:
        current["end"] = len(lines)
        sections.append(current)

    entities = []
    for sec in sections:
        cat = None
        for p in sec["path"]:
            c = detect_category_from_heading(p)
            if c:
                cat = c
        if cat:
            entity_name = sec["path"][-1] if sec["path"] else None
            if entity_name and (len(sec["path"]) > 1 or not detect_category_from_heading(entity_name)):
                entities.append({
                    "name": entity_name.strip("# ").strip(),
                    "category": cat,
                    "start": sec["start"],
                    "end": sec["end"],
                    "path": sec["path"],
                    "text": "".join(sec["text"]),
                })

    if not entities:
        text = "\n".join(lines)
        candidates = set(re.findall(r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b', text))
        for name in sorted(candidates):
            entities.append({
                "name": name,
                "category": "misc",
                "start": 1,
                "end": len(lines),
                "path": [],
                "text": text,
            })

    chunks = chunk_text([l+"\n" for l in raw.split("\n")], chunk_size_words=600)
    return entities, chunks

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chunk_size", type=int, default=600)
    ap.add_argument("--source_tag", default="uploaded_bibles")
    ap.add_argument("--chunks_out", default=None)
    ap.add_argument("--provenance_out", default=None)
    ap.add_argument("--log_path", default=None)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    for sub in ["characters","locations","magic","events","scenes","misc"]:
        os.makedirs(os.path.join(args.out, sub), exist_ok=True)

    all_chunks = []
    provenance = {}
    counts = {"characters":0,"locations":0,"magic":0,"events":0,"scenes":0,"misc":0}
    logs = []
    now = datetime.datetime.utcnow().isoformat()+"Z"

    for path in args.input:
        if not os.path.exists(path):
            logs.append(f"[WARN] Missing input: {path}")
            continue
        entities, chunks = parse_file(path)
        # chunks
        for (ls, le, txt) in chunks:
            import uuid, json
            all_chunks.append({
                "chunk_id": f"chunk-{uuid.uuid4().hex[:12]}",
                "text": txt,
                "metadata": {
                    "file": os.path.basename(path),
                    "line_start": ls,
                    "line_end": le,
                    "source_tag": args.source_tag
                }
            })
        # entities
        for e in entities:
            cat = e["category"] if e["category"] in counts else "misc"
            entity_id = f"{cat}-{slugify(e['name'])}-{uuid.uuid4().hex[:8]}"
            out_dir = os.path.join(args.out, cat)
            # unique filename
            fname = f"{slugify(e['name'])}.yaml"
            out_path = os.path.join(out_dir, fname)
            if os.path.exists(out_path):
                out_path = os.path.join(out_dir, f"{slugify(e['name'])}-{uuid.uuid4().hex[:6]}.yaml")
            # write minimal YAML manually
            def write_yaml(d, indent=0):
                lines = []
                for k, v in d.items():
                    if isinstance(v, dict):
                        lines.append("  " * indent + f"{k}:")
                        lines.extend(write_yaml(v, indent+1))
                    else:
                        if isinstance(v, str) and ("\n" in v or ":" in v):
                            lines.append("  "*indent + f"{k}: |")
                            for ln in v.splitlines():
                                lines.append("  "*(indent+1) + ln)
                        else:
                            lines.append("  " * indent + f"{k}: {v}")
                return lines
            record = {
                "id": entity_id,
                "name": e["name"],
                "category": cat,
                "description": e["text"].strip(),
                "source": {
                    "file": os.path.basename(path),
                    "section_heading": " > ".join(e["path"]),
                    "line_start": e["start"],
                    "line_end": e["end"],
                    "tag": args.source_tag,
                },
                "created_at": now,
            }
            with open(out_path, "w", encoding="utf-8") as yf:
                yf.write("\n".join(write_yaml(record)) + "\n")
            provenance[record["id"]] = record["source"]
            counts[cat] += 1
        logs.append(f"[OK] {os.path.basename(path)}: {len(entities)} entities, {len(chunks)} chunks")

    # write chunks.jsonl
    if args.chunks_out:
        with open(args.chunks_out, "a", encoding="utf-8") as outj:
            for c in all_chunks:
                outj.write(json.dumps(c, ensure_ascii=False) + "\n")

    if args.provenance_out:
        # merge with existing provenance if present
        old = {}
        if os.path.exists(args.provenance_out):
            try:
                old = json.load(open(args.provenance_out, "r", encoding="utf-8"))
            except Exception:
                old = {}
        old.update(provenance)
        with open(args.provenance_out, "w", encoding="utf-8") as pj:
            json.dump(old, pj, ensure_ascii=False, indent=2)

    if args.log_path:
        with open(args.log_path, "a", encoding="utf-8") as lg:
            lg.write(f"Ingestion batch @ {now}\n")
            for k, v in counts.items():
                lg.write(f"{k}: {v}\n")
            for L in logs:
                lg.write(L + "\n")

if __name__ == "__main__":
    main()
