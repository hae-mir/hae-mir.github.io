# 정해찬 홈페이지

글을 추가하거나 고치면 GitHub Actions가 사이트를 다시 만들어 1~2분 뒤 반영합니다.

## 템플릿
`templates/` 폴더에 카테고리별 틀이 있습니다(running·invest·study·life). 파일 내용을 복사해 `content/posts/<카테고리>/날짜-제목.md`로 새 파일을 만들고 고쳐 쓰면 됩니다.

## 새 글 쓰기
1. `content/posts/<카테고리>/` 폴더에 `날짜-제목.md` 파일을 만듭니다. 예: `content/posts/life/2026-12-10-first-post.md`
   - 카테고리 폴더: `running`(러닝 일지) · `invest`(인사이트) · `study`(연구·공부) · `life`(일상)
2. 파일 맨 위에 아래 머리말을 넣고 그 아래에 본문을 씁니다.

```
---
title: 글 제목
tags: [태그1, 태그2]
cover: images/폴더/사진.jpg   # 목록에 보일 사진(없으면 이 줄 삭제)
---

본문은 마크다운으로 씁니다.

## 소제목

![사진 설명](images/폴더/사진.jpg)
```

- 사진은 `content/images/` 아래에 올리고 `images/...`로 적습니다.
- 사진만 한 줄에 여러 장 나란히 적으면 자동으로 갤러리(2~3열)가 됩니다.
- 잠시 숨기려면 머리말에 `draft: true`를 넣습니다.
- 한 카테고리에 글이 10편을 넘으면 자동으로 쪽이 나뉩니다(`build.py`의 `PER_PAGE`).

## 글 고치기
GitHub에서 파일을 열고 연필 아이콘 → 수정 → Commit changes.

## 카테고리 추가
`build.py`의 `CATEGORIES` 목록에 한 줄 추가하고 `content/posts/<key>/` 폴더를 만듭니다.

## 데이터
- `data/running.json` 러닝 기록(월간·연도별·대회·최근 러닝). `log`에는 러닝마다 날짜·거리·시간(초)·평균 심박이 120일치 쌓이고, 러닝 페이지의 분석 칸(요즘 얼마나 달리나, 같은 심박이면 얼마나 빠른가)이 이걸로 계산된다. `tools/add_run.py`가 자동으로 추가한다.
- `data/market.json` 시장 숫자와 공포탐욕지수. 그날 한 줄 생각을 남기고 싶으면 해당 날짜의 `note`에 적으면 시장 기록 아래에 보입니다(비워 두면 숨김).

## 로컬 미리보기
`pip install markdown pyyaml` 후 `python build.py`, `_site` 폴더에서 `python -m http.server`.

## 러닝 일지 자동 작성
`tools/add_run.py run.json`이 COROS 데이터(JSON)로 러닝 글을 만들고 `data/running.json`을 갱신합니다. 매일 밤 예약 작업이 실행합니다. 같은 날짜 글이 이미 있으면(사진으로 직접 만든 글 등) 건너뜁니다.
사진으로 일지를 직접 쓸 때는 글과 함께 `python tools/add_run.py run.json --data-only`를 실행해 `data/running.json`에도 그날 기록을 넣습니다. 러닝 페이지의 분석·통계·달력은 이 파일만 읽기 때문입니다. 같은 기록이 이미 있으면 건너뛰어서 두 번 들어가지 않습니다.
느낌은 글 머리말에 `feel: 내용`을 넣으면 "느낌" 상자로 보입니다.


## 비밀번호 잠금 글

공개하기 싫은 글은 잠글 수 있습니다. 원본은 `private/` 폴더에 두고(저장소에 올라가지 않음) 아래처럼 잠급니다.

```
python3 tools/lock_post.py private/2026-12-10-메모.md invest
python3 tools/lock_post.py private/2026-12-10-메모.md invest --hide-title   # 제목도 "잠긴 글"로
```

- 저장소에는 제목·날짜·태그와 암호문만 올라갑니다. 원본과 비밀번호는 직접 보관하세요. 잊으면 복구할 수 없습니다.
- 비밀번호는 길게(문장형 추천). 글 속 사진 파일은 잠기지 않습니다.

## 작성일·수정일

글 페이지에 작성일이 나오고, 처음 올린 뒤 고친 적이 있으면 수정일이 함께 나옵니다. 수정일은 git 기록에서 자동으로 읽습니다. 직접 정하려면 머리말에 `updated: 2026-12-20`을 넣으세요.
