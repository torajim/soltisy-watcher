# Soltisy Watcher

솔리드옴므 · 타임옴므 · 시스템옴므 · 타임 · 시스템 · 스컬프스토어 · 비이커 · 프라다의 남성·여성 신상품을 모아 **큰 이미지로 스와이프하며 보고**, 마음에 들면 바로 상품 페이지로 이동하는 모바일 웹 앱.

- 세로 스와이프 → 다음 상품, 가로 스와이프 → 같은 상품의 다른 이미지
- 브랜드 / 종류(아우터·상의·하의·신발·잡화) 필터
- 설정에서 보여줄 상품을 남성 / 여성 / 전체 중에 선택 (처음에는 남성. 남녀 공용 상품은 양쪽에 나옴)
- **찜하기**: 상품마다 ♡ 를 눌러 찜하고, 상단 ♡ 버튼으로 찜한 상품만 모아 보기. 크롤링 데이터에서 빠진 상품도 찜할 때 정보로 계속 보여줌
- 상품별 사이즈 실측표와 재고는 `사이즈` 버튼에서 확인

## 구조

```
crawler/            Python 수집기 → site/data/products.json 생성
  brands.toml       수집 대상 브랜드 목록 (여기에 추가)
  watcher/sources/  사이트 유형별 어댑터 (thehandsome, cafe24)
site/               정적 모바일 웹 앱 (빌드 없음, 바닐라 JS)
  js/sizing.js      실측표 항목 이름·순서
  js/favorites.js   찜 목록 로직
.github/workflows/deploy.yml   6시간마다 수집 → GitHub Pages 배포
```

| 브랜드 | 출처 | 신상품 기준 |
|---|---|---|
| SOLID HOMME | solidhomme.com (Cafe24) | `신상품` 카테고리 (cate_no=83) |
| TIME HOMME | 더한섬닷컴 (BR06) | 신상품순 상위 60개, 품절 제외. 섞여 있는 여성 라인은 여성으로 분류 |
| SYSTEM HOMME | 더한섬닷컴 (BR07) | 신상품순 상위 60개, 품절 제외. 섞여 있는 여성 라인은 여성으로 분류 |
| TIME (여성) | 더한섬닷컴 (BR01) | 신상품순 상위 60개, 품절 제외 |
| SYSTEM (여성) | 더한섬닷컴 (BR03) | 신상품순 상위 60개, 품절 제외 |
| MINE (여성) | 더한섬닷컴 (BR02) | 신상품순 상위 60개, 품절 제외 |
| THE CASHMERE (여성) | 더한섬닷컴 (BR08) | 신상품순 상위 60개, 품절 제외. 남성 라인은 전시 카테고리로 남성 분류 |
| SCULP STORE | sculpstore.com (Cafe24 편집숍) | '전체보기'를 신상품순으로 상위 60개. 카드에 실제 브랜드 표시 |
| BEAKER | SSF SHOP 비이커 남성 (SFMA31A42) · 여성 (SFMA31A41) | 남녀 각각 목록 첫 페이지 60개. 카드에 실제 브랜드 표시 |
| PRADA | prada.com 남성 (10182KR) · 여성 (10111KR) 신상품 | 남녀 각각 첫 페이지 40개. 사이즈 정보 없음 |
| TOM GREYHOUND | 더한섬닷컴 (TGTN) | 신상품순 상위 60개, 품절 제외. 상품의 전시 카테고리로 남녀 분류 |
| COOR | coor.kr (Cafe24) 남성 (cate_no=94) · 여성 (93) NEW ARRIVALS | 남녀 각각 60개. 상품 정보 표의 텍스트 실측 사용 |
| PEER | 더현대Hi 피어 브랜드관 (M00021) | 남녀 각각 최신상품순 60개, 품절·아동 제외. 카드에 실제 브랜드 표시. 실측 없음 |
| UNIQLO | uniqlo.com/kr 남성 (57893) · 여성 (57892) 신상품순 | 남녀 각각 60개, 판매 예정 제외. 실측 없음 |
| CARHARTT WIP | carhartt-wip.co.kr 남성 (mainCategoryId=15) · 여성 (19) | 남녀 각각 최근 등록순 60개, 판매 예정 제외. 색상별로 따로 표시. 사이즈별 실측 사용 |
| OUTSTANDING | outstanding-co.kr (Cafe24) NEW ARRIVALS (cate_no=128) | 60개. 실측표가 이미지라 실측 없음 |
| ADER ERROR | adererror.com/kr 남성 (header_idx=1737087) · 여성 (1737125) 의류 전체보기 | 남녀 각각 신상품순 60개. 사이즈 가이드 실측 사용 |
| POLO · RRL · GUCCI · ZARA · COS · MASSIMO DUTTI · ORSLOW | 수집 안 함 | 자동 수집 불가/미확인이라 앱 탭에 표시하지 않음 (`brands.toml` 에 `source = "link"` 로만 남겨 둠) |

찜 목록은 **브라우저(localStorage)에만** 저장되고 서버로 보내지 않습니다.

## 브랜드 추가

더한섬닷컴 입점 브랜드나 Cafe24 자체몰이면 `crawler/brands.toml` 에 블록만 추가하면 됩니다.

```toml
[[brand]]
id = "lanvin"            # 앱 내부 id
name = "LANVIN COLLECTION"
source = "thehandsome"
brand_no = "BR??"        # getDispCtgBrandList API 에서 확인
limit = 60
```

다른 종류의 사이트는 `crawler/watcher/sources/base.py` 의 `Source` 를 상속한 어댑터를 만들고 `sources/__init__.py` 의 `SOURCE_TYPES` 에 등록합니다.

## 로컬 실행

```bash
cd crawler
pip install -r requirements.txt
python -m watcher              # 전체 수집 (약 2~3분)
python -m watcher --limit 5    # 빠르게 확인
python -m pytest -q            # 크롤러 테스트

cd ../site
npm test                       # 피드/찜/공유 로직 테스트
python3 -m http.server 8000    # http://localhost:8000
```

## 배포 (GitHub Pages)

1. 저장소 **Settings → Pages → Build and deployment → Source** 를 **GitHub Actions** 로 설정
2. `main` 브랜치에 푸시하면 테스트 → 배포 (수집은 건너뛰고 직전 데이터를 그대로 사용, 직전 데이터가 없을 때만 수집). 수집은 6시간마다 자동 실행되며 Actions 탭에서 수동 실행도 가능
3. 주소: `https://torajim.github.io/soltisy-watcher/` — 모바일 브라우저에서 "홈 화면에 추가"하면 앱처럼 쓸 수 있음
   (`torajim.github.io` 사용자 사이트와는 별개의 하위 경로라 서로 영향이 없음)

한 브랜드 수집이 실패하면 직전 배포본의 그 브랜드 데이터를 유지하고, 앱의 브랜드 칩에 `!` 와 "N일 전 데이터" 안내를 띄웁니다.
상품이 하나도 없는 브랜드(처음부터 수집에 실패했거나 `source = "link"`)는 상단 탭에 나오지 않고, 수집이 되기 시작하면 자동으로 다시 나타납니다.

### 수집 실패 알림 (이메일)

수집·배포가 실패하면 워크플로가 저장소 주인에게 할당된 `⚠️ 신상품 수집 실패` 이슈(라벨 `crawl-failure`)를 만들어 GitHub 알림 메일이 오게 합니다.
실패가 계속되면 같은 이슈에 댓글이 달리고, 모든 브랜드가 정상으로 돌아오면 이슈가 자동으로 닫힙니다.
사이트가 수집을 막은 브랜드(방화벽 차단 안내문, 봇 확인 페이지)는 코드로 고칠 수 없으니 `🚧 사이트가 수집을 막은 브랜드` 이슈(라벨 `site-blocked`) 하나로 따로 알립니다.
막힌 브랜드가 바뀔 때만 다시 알리고 풀리면 닫히며, 그동안 다른 브랜드의 실패 알림과 자동 복구는 평소대로 돕니다.
메일이 오지 않으면 GitHub **Settings → Notifications** 에서 *Participating* 알림의 Email 이 켜져 있는지 확인하세요.

### 수집 실패 자동 복구 (Claude)

브랜드 수집이 실패하면 같은 실행의 `repair` 작업이 GitHub 러너 위에서 [Claude Code Action](https://github.com/anthropics/claude-code-action)으로 원인을 찾아 고칩니다.

1. 수집 로그의 경고·오류 줄을 Claude 에게 넘기고, Claude 는 러너에서 사이트를 직접 확인해 `crawler/` 만 수정합니다.
2. 워크플로가 다시 확인합니다: 바뀐 파일이 `crawler/` 안에만 있는지, `pytest` 통과, 실패했던 브랜드가 실제로 수집되는지.
3. 통과하면 PR 을 만들어 바로 머지하고 알림 이슈에 링크를 남깁니다. 못 고치면 Claude 의 진단을 알림 이슈에 댓글로 남깁니다.

- 봇 차단(Akamai·Cloudflare 403)이나 일시적인 타임아웃은 우회하지 않고 진단만 남깁니다.
- 열린 알림 이슈 하나당 한 번만 시도합니다 (이슈에 `auto-repair` 라벨이 붙음). 다시 시도하려면 라벨을 지우면 다음 예약 실행에서 다시 합니다.
- **설정**: 저장소 **Settings → Secrets and variables → Actions** 에 `ANTHROPIC_API_KEY`(API 사용량 과금) 또는 `CLAUDE_CODE_OAUTH_TOKEN`(Claude 구독, 로컬에서 `claude setup-token` 으로 발급) 중 하나를 넣습니다. 시크릿이 없으면 이 단계는 건너뜁니다.
- **토큰 만료**: `CLAUDE_CODE_OAUTH_TOKEN` 은 1년 뒤 만료됩니다. `token-reminder` 워크플로가 만료 14일 전부터 `🔑 자동 복구 토큰 갱신 필요` 이슈를 열어 알려줍니다. 갱신 후 `.github/workflows/token-reminder.yml` 의 `EXPIRES` 를 새 만료일로 바꾸세요. 토큰이 만료·오류로 실패하면 알림 이슈에 갱신 방법이 댓글로 남습니다.

## 폰에 설치하기

앱스토어 배포 없이 웹 앱을 홈 화면에 추가해서 씁니다.

- **iPhone (Safari)**: 배포 주소 접속 → 공유 버튼 → **홈 화면에 추가**
- **Android (Chrome)**: 배포 주소 접속 → ⋮ 메뉴 → **홈 화면에 추가** (또는 *앱 설치*)

홈 화면 아이콘으로 열면 주소창 없이 전체 화면으로 실행됩니다. 데이터는 서버에서 6시간마다 갱신되므로 따로 업데이트할 필요가 없습니다.

> 사이트에는 브랜드의 공개 상품 정보만 담겨 있고, 찜 목록은 폰(브라우저)에만 저장되어 서버로 가지 않습니다.
> 저장소를 비공개로 되돌리면 무료 요금제에서는 GitHub Pages 가 꺼지니 주의하세요.
