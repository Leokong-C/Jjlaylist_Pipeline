"""
sync_notion.py — records/*.md → 노션 페이지 동기화 (표준 라이브러리만 사용)

- 부모 페이지(NOTION_PARENT_PAGE_ID) 아래에 MD 파일마다 하위 페이지 1개
- 파일명 ↔ 페이지 ID 매핑은 records/.sync/notion_map.json 에 저장 (Actions가 커밋)
- 바뀐 파일만 다시 씀 (내용 해시 비교). 페이지 본문은 통째로 교체
- 지원: 제목(#~###), 문단, 글머리/번호/체크 목록, 인용, 코드 블록, 표, 구분선,
        **굵게**, `코드`, [링크](url), [[위키링크]](→ 일반 텍스트)

환경변수: NOTION_TOKEN, NOTION_PARENT_PAGE_ID
  python tools/sync_notion.py            # 바뀐 것만
  python tools/sync_notion.py --all      # 전부 다시
  python tools/sync_notion.py --dry-run  # 변환 결과만 확인
"""
import hashlib, json, os, re, sys, time, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "records"
MAP = REC / ".sync" / "notion_map.json"
API, VER = "https://api.notion.com/v1", "2022-06-28"

# ── 인라인 서식 ────────────────────────────────────────────────
INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\[\[[^\]]+\]\]|\[[^\]]+\]\([^)]+\))")
def rich(text):
    out = []
    for part in INLINE.split(text):
        if not part:
            continue
        ann, link = {}, None
        if part.startswith("**") and part.endswith("**"):
            part, ann = part[2:-2], {"bold": True}
        elif part.startswith("`") and part.endswith("`"):
            part, ann = part[1:-1], {"code": True}
        elif part.startswith("[["):
            part = part[2:-2].split("|")[-1]
        elif part.startswith("[") and "](" in part:
            m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", part)
            part, link = m.group(1), m.group(2)
            if not link.startswith("http"):
                link = None
        for i in range(0, len(part), 1900):                     # 2000자 제한
            t = {"type": "text", "text": {"content": part[i:i+1900]}}
            if link: t["text"]["link"] = {"url": link}
            if ann: t["annotations"] = ann
            out.append(t)
    return out or [{"type": "text", "text": {"content": ""}}]

def blk(kind, text, **extra):
    return {"object": "block", "type": kind, kind: {"rich_text": rich(text), **extra}}

# ── MD → 노션 블록 ─────────────────────────────────────────────
def md_to_blocks(md):
    md = re.sub(r"\A---\n.*?\n---\n", "", md, flags=re.S)        # frontmatter 제거
    lines, blocks, i = md.splitlines(), [], 0
    title = None
    while i < len(lines):
        ln = lines[i]; s = ln.strip()
        if not s:
            i += 1; continue
        if s.startswith("```"):
            lang = s[3:].strip() or "plain text"; i += 1; code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i]); i += 1
            i += 1
            blocks.append({"object": "block", "type": "code", "code": {
                "rich_text": [{"type": "text", "text": {"content": "\n".join(code)[:1990]}}],
                "language": lang if lang in ("python", "bash", "json", "yaml", "markdown") else "plain text"}})
            continue
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*:?-", lines[i+1].strip()):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                if not re.match(r"^\|\s*:?-", lines[i].strip()):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            w = max(len(r) for r in rows)
            blocks.append({"object": "block", "type": "table", "table": {
                "table_width": w, "has_column_header": True, "has_row_header": False,
                "children": [{"object": "block", "type": "table_row",
                              "table_row": {"cells": [rich(c) for c in r + [""] * (w - len(r))]}} for r in rows]}})
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", s)
        if m:
            lvl = len(m.group(1))
            if lvl == 1 and title is None:
                title = m.group(2); i += 1; continue
            blocks.append(blk(f"heading_{min(lvl, 3)}", m.group(2))); i += 1; continue
        if re.match(r"^(-{3,}|\*{3,})$", s):
            blocks.append({"object": "block", "type": "divider", "divider": {}}); i += 1; continue
        m = re.match(r"^[-*]\s+\[( |x)\]\s+(.*)", s)
        if m:
            blocks.append(blk("to_do", m.group(2), checked=m.group(1) == "x")); i += 1; continue
        m = re.match(r"^[-*]\s+(.*)", s)
        if m:
            blocks.append(blk("bulleted_list_item", m.group(1))); i += 1; continue
        m = re.match(r"^\d+\.\s+(.*)", s)
        if m:
            blocks.append(blk("numbered_list_item", m.group(1))); i += 1; continue
        if s.startswith(">"):
            blocks.append(blk("quote", s.lstrip("> "))); i += 1; continue
        para = [s]; i += 1                                        # 문단: 빈 줄까지
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|[-*] |\d+\. |\||>|```)", lines[i].strip()):
            para.append(lines[i].strip()); i += 1
        blocks.append(blk("paragraph", " ".join(para)))
    return title, blocks

# ── 노션 API ───────────────────────────────────────────────────
def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {os.environ['NOTION_TOKEN']}",
                 "Notion-Version": VER, "Content-Type": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code in (429, 502, 503) and attempt < 3:
                time.sleep(2 ** attempt); continue
            raise SystemExit(f"Notion API {e.code} {path}: {e.read().decode()[:400]}")

def replace_children(page_id, blocks):
    cursor = None
    while True:                                                   # 기존 블록 삭제
        q = f"/blocks/{page_id}/children?page_size=100" + (f"&start_cursor={cursor}" if cursor else "")
        res = call("GET", q)
        for b in res.get("results", []):
            call("DELETE", f"/blocks/{b['id']}")
        if not res.get("has_more"): break
        cursor = res.get("next_cursor")
    for k in range(0, len(blocks), 90):
        call("PATCH", f"/blocks/{page_id}/children", {"children": blocks[k:k+90]})

def main():
    dry, force = "--dry-run" in sys.argv, "--all" in sys.argv
    files = sorted(REC.glob("*.md"))
    state = json.loads(MAP.read_text(encoding="utf-8")) if MAP.exists() else {}
    parent = os.environ.get("NOTION_PARENT_PAGE_ID", "")
    if not dry and not (parent and os.environ.get("NOTION_TOKEN")):
        raise SystemExit("NOTION_TOKEN / NOTION_PARENT_PAGE_ID 가 없습니다.")
    changed = 0
    for f in files:
        md = f.read_text(encoding="utf-8")
        h = hashlib.sha1(md.encode()).hexdigest()[:12]
        title, blocks = md_to_blocks(md)
        title = title or f.stem
        entry = state.get(f.name, {})
        if dry:
            print(f"[DRY] {f.name}: '{title}' · 블록 {len(blocks)}개"); continue
        if entry.get("hash") == h and not force:
            continue
        if entry.get("page_id"):
            call("PATCH", f"/pages/{entry['page_id']}", {"properties": {"title": {"title": rich(title)}}})
            replace_children(entry["page_id"], blocks)
        else:
            page = call("POST", "/pages", {"parent": {"page_id": parent},
                        "properties": {"title": {"title": rich(title)}}, "children": blocks[:90]})
            entry["page_id"] = page["id"]
            for k in range(90, len(blocks), 90):
                call("PATCH", f"/blocks/{page['id']}/children", {"children": blocks[k:k+90]})
        entry["hash"] = h; state[f.name] = entry; changed += 1
        print(f"✅ {f.name} → {entry['page_id']}")
    for name in [n for n in state if not (REC / n).exists()]:      # 삭제된 파일 → 페이지 보관
        call("PATCH", f"/pages/{state[name]['page_id']}", {"archived": True}); del state[name]
        print(f"🗄 {name} 보관 처리")
    if not dry:
        MAP.parent.mkdir(exist_ok=True)
        MAP.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"::RESULT::{changed}")

if __name__ == "__main__":
    main()
