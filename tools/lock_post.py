"""글에 비밀번호 잠금을 건다.

사용법:
  python3 tools/lock_post.py private/2026-12-10-memo.md invest          # 비밀번호를 물어봄
  python3 tools/lock_post.py private/2026-12-10-memo.md invest --hide-title

- private/ 의 원본(평문)은 저장소에 올라가지 않는다(.gitignore). 원본은 따로 꼭 보관할 것.
- 결과물 content/posts/<카테고리>/<같은 파일명>.md 에는 제목·날짜·태그와 암호문만 들어간다.
- 암호화: PBKDF2-SHA256(310,000회) → AES-256-GCM. 브라우저가 비밀번호로 직접 푼다.
- 글에 넣은 사진 파일 자체는 잠기지 않는다. 사진도 숨겨야 하면 사진을 빼고 쓸 것.
"""
import base64, getpass, os, re, sys
from pathlib import Path

import markdown, yaml
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
from build import fix_paths  # noqa: E402

ITER = 310_000


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    src, cat = Path(args[0]), args[1]
    text = src.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    meta, body = (yaml.safe_load(m.group(1)) or {}, m.group(2)) if m else ({}, text)
    pw = os.environ.get("LOCK_PASSWORD") or getpass.getpass("비밀번호: ")
    if len(pw) < 8:
        sys.exit("비밀번호는 8자 이상으로 해 주세요. 길수록 안전합니다.")
    if not os.environ.get("LOCK_PASSWORD") and getpass.getpass("한 번 더: ") != pw:
        sys.exit("비밀번호가 서로 다릅니다.")
    html = fix_paths(markdown.Markdown(extensions=["extra", "sane_lists", "attr_list"]).convert(body), "../")
    if meta.get("feel"):
        html += '<section class="feel"><h2>느낌</h2>' + "".join(
            f"<p>{x.strip()}</p>" for x in str(meta["feel"]).split("\n\n") if x.strip()) + "</section>"
    salt, iv = os.urandom(16), os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(pw.encode())
    ct = AESGCM(key).encrypt(iv, html.encode(), None)
    b64 = lambda b: base64.b64encode(b).decode()
    out_meta = {k: meta[k] for k in ("title", "date", "tags") if k in meta}
    if "--hide-title" in sys.argv:
        out_meta["hide_title"] = True
    out_meta["lock"] = {"salt": b64(salt), "iv": b64(iv), "iter": ITER, "data": b64(ct)}
    dest = ROOT / "content" / "posts" / cat / src.name
    dest.write_text("---\n" + yaml.safe_dump(out_meta, allow_unicode=True, sort_keys=False, width=10**9) + "---\n", encoding="utf-8")
    print(f"잠금 완료 → {dest.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
