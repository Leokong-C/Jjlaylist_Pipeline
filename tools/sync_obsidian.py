"""
sync_obsidian.py — records/*.md → 옵시디언 볼트로 미러 (PC에서 실행)

  python tools/sync_obsidian.py "C:\\Users\\sso03\\OneDrive\\문서\\Obsidian Vault"
  python tools/sync_obsidian.py <볼트경로> --pull   # 먼저 git pull 후 복사

- 내용이 다른 파일만 덮어씀. 볼트에만 있는 다른 노트는 건드리지 않음
- 볼트에서 직접 고친 내용이 records보다 새것이면 덮어쓰지 않고 경고 (records로 옮겨서 커밋하세요)
- Windows 작업 스케줄러에 --pull 로 등록하면 GitHub 변경이 자동으로 볼트에 반영됨
"""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "records"

def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    vault = Path(sys.argv[1])
    if "--pull" in sys.argv:
        subprocess.run(["git", "-C", str(ROOT), "pull", "--ff-only", "-q"], check=False)
    n = 0
    for f in sorted(REC.glob("*.md")):
        dst = vault / f.name
        src_txt = f.read_text(encoding="utf-8")
        if dst.exists():
            if dst.read_text(encoding="utf-8") == src_txt:
                continue
            if dst.stat().st_mtime > f.stat().st_mtime + 60:
                print(f"⚠️  {f.name}: 볼트 쪽이 더 최근에 수정됨 — 건너뜀 (records로 옮겨 커밋하세요)")
                continue
        dst.write_text(src_txt, encoding="utf-8"); n += 1
        print(f"✅ {f.name}")
    print(f"옵시디언 반영 {n}개")

if __name__ == "__main__":
    main()
