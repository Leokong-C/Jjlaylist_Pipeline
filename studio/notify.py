"""
notify.py · 진행 상황을 이메일로 보고 (Gmail SMTP, 표준 라이브러리만 사용)

  python notify.py request  pending.json <run_url>   # 렌더 완료 + 승인 요청
  python notify.py result   <RESULT> <run_url>        # 업로드 결과
환경변수: MAIL_USERNAME, MAIL_PASSWORD(앱 비밀번호), MAIL_TO  ← 기존 GitHub 시크릿 재사용
"""
import html, json, os, smtplib, sys
from email.mime.text import MIMEText
from email.utils import formataddr

def send(subject: str, body_html: str):
    user, pw = os.getenv("MAIL_USERNAME", "").strip(), os.getenv("MAIL_PASSWORD", "").strip()
    to = os.getenv("MAIL_TO", "").strip() or user
    if not (user and pw):
        sys.exit("❌ MAIL_USERNAME / MAIL_PASSWORD 시크릿이 없습니다.")
    msg = MIMEText(body_html, "html", "utf-8")
    msg["Subject"] = subject
    msg["From"] = formataddr(("J_Jlaylist Studio", user))
    msg["To"] = to
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(user, pw)
        s.sendmail(user, [a.strip() for a in to.split(",")], msg.as_string())
    print(f"📧 메일 발송: {subject}")

def mmss(s): s = int(s or 0); return f"{s//60}:{s%60:02d}"

def btn(url, label, primary=True):
    bg = "#1f883d" if primary else "#57606a"
    return (f'<a href="{url}" style="display:inline-block;padding:10px 18px;margin:4px 8px 4px 0;'
            f'background:{bg};color:#fff;text-decoration:none;border-radius:6px;font-weight:600">{label}</a>')

def request(pending_file, run_url):
    p = json.load(open(pending_file, encoding="utf-8"))
    parts, names = [], []
    for r in p["releases"]:
        if r["approved"]:
            continue
        names.append(r["album"])
        rows = "".join(
            f"<tr><td style='padding:4px 8px;color:#57606a'>{t['no']:02d}</td>"
            f"<td style='padding:4px 8px'><b>{html.escape(t['title'])}</b><br>"
            f"<span style='color:#57606a'>“{html.escape(t['hook'])}”</span></td>"
            f"<td style='padding:4px 8px;color:#57606a'>{mmss(t['dur'])} · take {t['take'] or '-'}</td></tr>"
            for t in r["tracks"])
        parts.append(f"<h3 style='margin:18px 0 4px'>{html.escape(r['album'])} <code>{r['slug']}</code></h3>"
                     f"<p style='margin:0 0 8px'>풀앨범 예약 공개 <b>{r['album_at']} KST</b> · "
                     f"쇼츠 {len(r['tracks'])}개는 다음날부터 하루 1개</p>"
                     f"<table style='border-collapse:collapse'>{rows}</table>")
    body = (f"<div style='font-family:sans-serif;font-size:14px;line-height:1.5'>"
            f"<h2>🎧 업로드 승인 요청</h2>{''.join(parts)}"
            f"<p style='margin-top:18px'>{btn(run_url, '검토 · 승인하기')}{btn(run_url + '#artifacts', '미리보기 받기', False)}</p>"
            f"<p style='color:#57606a;font-size:12px'>링크에서 <b>Review deployments → youtube-publish 체크 → Approve and deploy</b>를 눌러야 업로드됩니다. "
            f"거절하려면 Reject. 모든 영상은 비공개+예약 공개, AI 합성 콘텐츠 표시.</p></div>")
    send(f"[J_Jlaylist] 승인 요청 — {', '.join(names)}", body)

LABELS = {"NOTHING_TO_DO": ("⏭", "올릴 것 없음"), "FAIL": ("❌", "실패"),
          "IG_NOTHING_TO_DO": ("⏭", "인스타그램: 오늘 게시할 릴스 없음")}

def result(res, run_url):
    if res.startswith("DRYRUN"):
        icon, text = "🧪", f"dry-run 완료 — {res.split('_')[-1]}개 업로드 리허설 (실제 업로드 없음)"
    elif res.startswith("UPLOADED"):
        icon, text = "✅", f"업로드 {res.split('_')[-1]}개 완료 (비공개 + 예약 공개)"
    elif res.startswith("IG_POSTED"):
        n = res.split('_')[-1]
        icon, text = ("📸" if n != "0" else "❌"), f"인스타그램 릴스 {n}개 게시"
    elif res.startswith("IG_DRYRUN"):
        icon, text = "🧪", f"인스타그램 dry-run — 게시 대상 {res.split('_')[-1]}개 (실제 게시 없음)"
    else:
        icon, text = LABELS.get(res, ("❌", res))
    send(f"[J_Jlaylist] {icon} {text}",
         f"<div style='font-family:sans-serif;font-size:14px'><p>{icon} <b>{text}</b></p>"
         f"<p>{btn(run_url, '실행 로그 보기', False)}</p></div>")

if __name__ == "__main__":
    {"request": request, "result": result}[sys.argv[1]](sys.argv[2], sys.argv[3])
