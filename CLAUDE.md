# 정해찬 개인 홈페이지 (hae-mir.github.io)

GitHub Pages로 공개되는 개인 홈페이지. 카테고리는 소개, 러닝, 투자일기, 연구·공부, 일상.

## 작업 시작 전

- 항상 `git pull`로 최신을 받고 시작한다. 예약 작업(러닝 일지 자동 작성, 시장 기록)이 매일 저장소에 커밋한다.
- 큰 변경은 먼저 어떻게 할지 설명하고 확인을 받은 뒤 진행한다.
- main에 push하면 GitHub Actions가 빌드해서 1~2분 뒤 사이트에 반영된다. push는 사용자가 올리라고 했을 때만 한다.

## 구조와 빌드

- `python build.py` → `_site/`에 사이트 생성. 필요 패키지: `pip install markdown pyyaml`
- 로컬 미리보기: `python -m http.server 8000 --directory _site` 후 http://localhost:8000
- 글: `content/posts/<running|invest|study|life>/YYYY-MM-DD-이름.md` (머리말: title, date, tags, summary, cover, pin, feel, draft, updated)
- `draft: true`인 글은 빌드에서 빠진다. 미리보기로 보려면 로컬에서만 잠시 지우고, 올릴 때 정리한다.
- 사진: `content/images/...`, 글에서는 `images/...` 상대 경로. 휴대폰 캡처는 `{: .shot}`, 가로 캡처는 `{: .cap}`
- 고정 페이지: `content/pages/*.html`, 스타일 `assets/style.css`, 스크립트 `assets/site.js`
- 데이터: `data/running.json`(러닝 통계·달력·라벨), `data/market.json`(시장 기록, `note` 필드는 사용자만 씀)
- 도구: `tools/add_run.py`(COROS 러닝 → 일지 글)
- 러닝 일지를 캡처로 직접 써서 올릴 때는 같은 커밋에서 `python tools/add_run.py run.json --data-only`로 `data/running.json`도 갱신한다. run.json은 date, distance_km, time_s(운동 시간), avg_hr, focus. 러닝 페이지 분석·통계·달력은 이 파일만 읽는다., `tools/lock_post.py`(비밀번호 잠금 글, 원본은 `private/`에 두고 절대 커밋하지 않음)
- 템플릿: `templates/`

## 글 말투

- 음슴체나 담백한 일기체. 있었던 일과 느낀 것만 쓴다.
- AI 같은 정리 문장, 교훈조 문장, 과장된 비유는 쓰지 않는다. (예: "날짜가 정해져야 사람이 움직이니까" 같은 문장 금지)
- 쉼표는 나열, 인과로 이어지는 두 절, "~가 아니라" 대비 같은 자연스러운 자리에만 쓴다.
- 보고서처럼 쓰지 않는다. 제목은 명사형으로 짧게.
- 러닝 글에 심박 구간 처방이나 Z2 목표를 넣지 않는다. 러닝 목표는 "꾸준히 주 3회 이상".
- 어학 시험 이야기는 토익스피킹만 다룬다.

## 공개하면 안 되는 것 (저장소도 공개 상태)

- GPS 지도, 좌표, 동네·출발 장소, 시험장 이름
- 보유 금액, 수익률 같은 개인 재무 숫자 (필요하면 잠금 글로)
- 다른 사람 얼굴이 나온 사진, 브랜드 로고·이미지 복제
- 사진은 올리기 전에 위치 정보(EXIF)를 지운다

## 디자인

- 검정(#0d0c0b) + 오렌지(#f37021) 에디토리얼. 제목·라벨은 Montserrat 대문자, 본문은 Pretendard.
- 이탤릭, 한글 세리프 폰트는 쓰지 않는다.
- 모바일(390px)과 넓은 화면 모두 확인한다. 가독성이 최우선.
