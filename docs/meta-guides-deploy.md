# 작성한 메타 설명을 배포 DB에 반영하기

이번 전달 파일은 `Crawling/data/meta_guides.json`이며 세트 19 설명 35개를 포함한다(2027-01-02에 텐센트 공식 덱을 추가하고 레벨만 다른 덱을 합침, 세트 18 설명은 폐기). DB 접속 정보·계정·로컬 DB ID는 포함하지 않는다.

## 2026-12-03 세트 19 전환

로컬에서 한 작업은 [세트 19 전환 기록](meta-refresh-2026-12-03.md)에 있다. 서버에는 아직 반영하지 않았다.

```bash
cd ~/srv/WebApplicationServer
source ~/venv/bin/activate
git pull --ff-only origin deploy
python manage.py showmigrations Meta          # 먼저 읽기 전용으로 확인
python manage.py migrate Meta                 # 0013(시너지 설명 1000자·7코스트), 0014(챔피언 해금 조건), 0015(메타 팀 코드)
python manage.py clear_db                     # 세트 18 기초 데이터·메타·설명·댓글·반응·즐겨찾기 삭제
python manage.py data_crawl                   # 세트 19 기초 데이터, Cloudinary URL 조회만 함
python manage.py meta_crawl --dry-run
python manage.py meta_crawl
python manage.py import_meta_guides --update --dry-run
python manage.py import_meta_guides --update
python manage.py import_level_boards --dry-run   # 35개 덱의 비어 있던 5~10레벨 보드 151개
python manage.py import_level_boards
python manage.py team_code --dry-run          # meta_crawl이 팀 코드도 함께 만든다. 단독 재생성용
python manage.py reroll_level --dry-run       # meta_crawl이 리롤 레벨도 다시 계산한다. 크롤링 없이 단독 재계산용
sudo systemctl restart uwsgi                  # API 응답 코드(상징 계산, 챔피언 unlock)가 바뀜
```

- **마이그레이션:** 서버에 따로 만든 `0013_merge_*`가 있으면 이번 `0013`과 갈라질 수 있다. `showmigrations`로 먼저 확인하고, 갈라지면 서버에서 병합 마이그레이션이 필요하다.
- **`clear_db`:** 세트 전환용 초기화다. 기초 데이터와 이전 세트 메타, 메타에 연결된 설명·레벨 배치·댓글·반응·즐겨찾기를 하나의 트랜잭션으로 지운다. 모두 세트 18 덱에 대한 데이터이므로 지운다(2026-12-03 결정). 되돌릴 수 없으므로 마이그레이션이 끝난 뒤, 세트 전환 때만 실행한다. 계정·사용자 정보는 지우지 않는다.
- 서버의 수집 시점이 다르면 신규 덱 제목·개수가 달라 일부 설명이 연결되지 않을 수 있다. 남은 빈 설명은 아래 "서버에 남은 빈 설명 작성하기"를 따른다.
- Linux Firefox·GeckoDriver 설정은 그대로 사용한다.

## 전달

다음 파일을 deploy 브랜치에 커밋하고 푸시한 뒤 서버에서 받는다.

- `Crawling/crawl/authored_guides.py`
- `Crawling/management/commands/export_meta_guides.py`
- `Crawling/management/commands/import_meta_guides.py`
- `Crawling/data/meta_guides.json`
- `Crawling/crawl/level_boards.py`
- `Crawling/management/commands/export_level_boards.py`
- `Crawling/management/commands/import_level_boards.py`
- `Crawling/data/meta_level_boards.json`
- `Crawling/management/commands/admin_like.py`

추후 로컬에서 작성 설명을 추가하면 다음 명령으로 전달 파일을 다시 만든다.

```powershell
.\venv\Scripts\python.exe manage.py export_meta_guides Crawling/data/meta_guides.json
```

## 서버에서 실행

```bash
cd ~/srv/WebApplicationServer
source ~/venv/bin/activate
git pull --ff-only origin deploy
python manage.py import_meta_guides --dry-run
python manage.py import_meta_guides
```

이미 저장한 자체 작성 설명도 갱신하려면 다음 명령을 사용한다. 다른 출처의 설명은 수정하지 않는다. 대응하는 원본이 없으면 기존 문구의 아이템 라벨만 정리한다. 출력은 적용·건너뜀 합계 한 줄이다.

```bash
python manage.py import_meta_guides --update --dry-run
python manage.py import_meta_guides --update
```

`저장된 아이템 예시:`·`저장된 아이템:`은 `아이템:`으로 정리한다. 새로 작성하는 아이템 예시에도 같은 라벨을 사용한다. 기본 실행은 기존 설명을 계속 보존한다.

서버 체크아웃이 deploy 브랜치인지 먼저 확인한다. 다른 브랜치라면 작업 내용을 확인한 뒤 deploy로 전환한다. Git pull이 충돌·로컬 변경 때문에 실패하면 이후 명령을 진행하기 전에 해당 상태를 해결한다.

출력은 `적용 N개 / 건너뜀 N개` 한 줄만 표시한다. `--dry-run`은 DB에 저장하지 않고 `적용 예정 N개 / 건너뜀 N개`만 표시한다. 기본적으로 DB의 빈 설명 전체에 대해 35개 원본 중 적합한 설명을 찾는다. 하나의 원본을 여러 호환 덱에 사용할 수 있으므로 적용 수는 원본 수와 다를 수 있다. 매칭 기준은 변경하지 않았다.

- 공백·문자 정규화와 수집 시 붙은 끝 번호를 고려한다. `Rush 9`처럼 운영을 뜻하는 숫자는 제거하지 않는다.
- 배치 좌표와 일반 대체 아이템 차이는 허용한다. 대표 레벨 차이는 1 이내만 허용한다.
- 소환수를 제외한 챔피언 Jaccard 비율은 같은 제목 계열이면 0.75 이상, 다른 제목이면 0.9 이상이어야 한다.
- 제목에 나온 장착 유닛을 우선 주력으로 식별한다. 없으면 공격 관련 아이템을 2개 이상 장착한 유닛을 기준으로 삼는다. 주력 유닛이 서로 유지돼야 한다.
- 주력의 3성 리롤 여부, 상징 종류와 장착 유닛, 제목에 명시된 특수 증강 조건이 다르면 건너뛴다. 아이템 운영 문단에 필요한 유닛이 빠져도 건너뛴다.
- 유물·상징 요약표는 예외로 같은 제목 계열과 완전 일치한 대표 배치만 허용한다.
- 여러 후보의 점수 차이가 0.04 미만이면 완전 일치 배치나 유일한 정확한 제목을 우선하며, 그래도 구별되지 않으면 건너뛴다.
- 점수는 챔피언 겹침 80%, 공통 유닛 성급 일치 10%, 장착 아이템 겹침 10%다. 전투 승률이나 설명 정확도의 확률이 아니다.
- 아이템 예시 문단은 대상 DB의 현재 배치에 맞춰 재작성한다. 자체 작성한 운영 설명의 추천 후보는 그대로 유지한다.
- 출처에 관계없이 level=0의 비어 있지 않은 설명은 그대로 보존한다.

없는 덱을 새로 만들거나 챔피언·아이템·배치·댓글을 수정하지 않는다. 여러 번 실행해도 이미 설명이 있는 덱은 건너뛴다. 저장은 하나의 트랜잭션으로 처리한다. 상세 설명 연결만 변경하며 메타 크롤링의 중복 제거 기준은 변경하지 않았다.

이전의 제목·대표 배치 완전 일치 방식도 사용할 수 있다.

```bash
python manage.py import_meta_guides --strict --dry-run
```

원본에 없는 덱이나 주력·상징·증강 조건이 다른 덱은 남을 수 있다. 무조건 모든 덱을 연결하는 기능은 아니다.

## 레벨별 보드 전달 (2026-12-06)

수집한 레벨별 보드가 하나도 없던 덱 25개에 대표 레벨을 제외한 5~10레벨 보드 125개를 [레벨별 덱 전환 기준](level-progression.md)으로 작성했다. `MetaGuide(source='ai', level>0)`에 `champions`만 저장하고 설명(content)은 비운다. 전달 파일은 `Crawling/data/meta_level_boards.json`(형식 `flc-level-boards-v1`)이다.

- `import_level_boards`는 제목과 대표 배치(챔피언·성급·위치·아이템)가 완전히 같은 덱에만 적용한다. 서버 수집 결과가 달라 대표 배치가 바뀌면 `일치 덱 없음`으로 출력하고 건너뛴다.
- 대표 레벨, 다른 출처 보드가 이미 있는 레벨, DB에 없는 챔피언이 들어간 레벨은 건너뛴다. 기존 `ai` 보드는 파일 내용으로 갱신한다.
- 출력은 `적용: 생성 N개 / 갱신 N개 / 건너뜀 N개 / 일치 덱 없음 N개`다. 하나의 트랜잭션으로 저장하며 `--dry-run`은 롤백한다.
- 로컬에서 보드를 수정하면 `.\venv\Scripts\python.exe manage.py export_level_boards`로 전달 파일을 다시 만든다.
- 2026-12-14 추가: 패치 후 수집한 신규 덱 중 보드가 없던 4개(20개)와, 수집 보드가 일부 레벨에만 있던 22개 덱의 빈 레벨(88개)을 채웠다. 빈 레벨은 가장 가까운 위 레벨 보드에서 한 명씩 빼거나, 아래 레벨 보드에서 한 명씩 더해 만든다. 전달 파일은 덱 51개·보드 233개이고, 로컬 87개 덱 모두 5~10레벨을 갖는다.
- 2026-12-19 추가: 신규 덱 2개와 수집 보드가 빠진 1개 덱의 빈 레벨 10개를 채웠다. 수집 보드가 새로 생긴 레벨의 자체 보드 3개(일류 비트 드레이븐 2의 5·6레벨, HEARTSTEEL 아펠리오스/알룬의 7레벨)는 지웠다. API는 수집 보드를 우선하므로 표시는 같다. 전달 파일은 덱 53개·보드 240개이고, 로컬 92개 덱 모두 5~10레벨을 갖는다.
- 2027-01-01 갱신: 설명 53개를 모두 고쳐 썼으므로 이미 가져온 서버는 `import_meta_guides --update`로 실행해야 바뀐다. 시너지 계산 코드도 바뀌어 `uwsgi`를 재시작해야 한다. K/DA를 별 합으로 세도록 바꾸면서 자체 보드 12개를 교체했다. 전달 파일은 덱 53개·보드 240개 그대로이고, 로컬 93개 덱 모두 5~10레벨을 갖는다. 이미 가져온 서버에서는 `import_level_boards`를 다시 실행하면 바뀐 보드가 갱신된다.
- 2027-01-02 갱신: OP.GG 대신 텐센트 공식 사이트를 수집하고, 레벨이나 한 명만 다른 덱을 하나로 합쳤다. 전달 파일은 설명 35개, 덱 35개·보드 151개다. 서버에서는 `duplicate_check --dry-run` → `duplicate_check` → `meta_crawl` → `import_meta_guides --update` → `import_level_boards` 순서로 실행한다. `duplicate_check`는 덱을 지우므로 먼저 DB를 백업하고 목록을 확인한다. 마이그레이션은 없고 `uwsgi` 재시작이 필요하다.
- 고밸류 소나는 수집 대표 보드에 라칸이 3칸으로 들어 있어, 레벨 보드에서는 라칸을 1명(가장 높은 성급)으로 합쳤다.
- 로컬 검증: 25개 덱 125개 생성, 재실행 시 생성·갱신 0개, 레벨 보드가 없는 덱 0개, `metasearch`의 `level` 파라미터로 해당 보드와 `available_levels` 5~10 응답 확인.
- DB 데이터만 추가하므로 uWSGI 재시작은 필요 없다.
## 추천 덱 관리자 좋아요 (2026-12-06)

현재 덱 중 성적과 운영이 좋은 3개에 슈퍼유저 계정으로 좋아요를 1개씩 준다. 리액션 API와 같이 `MetaReaction`을 만들고 `like_count`를 1 올린다.

| 덱 | 근거 (2026-12-06, 19.1) |
|---|---|
| 클래식 재즈 진 | lolchess.gg 추천 메타 S 티어 1위 |
| 매니저 아리 알룬 | lolchess.gg 추천 메타 S 티어 |
| 전쟁기계 베인 그브 | lolchess.gg A 티어 1위, tactics.tools 전쟁기계 베인·자크 평균 4.33등·Top 4 55.0%로 플레이 비율이 높은 덱 중 최상위, 빠른 8레벨이라 운영이 쉬움 |

```bash
python manage.py admin_like "클래식 재즈 진" "매니저 아리 알룬" "전쟁기계 베인 그브" --dry-run
python manage.py admin_like "클래식 재즈 진" "매니저 아리 알룬" "전쟁기계 베인 그브"
```

- 제목이 정확히 일치해야 한다. 하나라도 없으면 아무것도 저장하지 않는다. 서버 수집 시점이 달라 제목이 다르면 `LolMeta` 제목을 먼저 확인한다.
- `--user`를 생략하면 가장 먼저 만든 활성 슈퍼유저 계정을 쓴다. 다른 계정은 `--user <로그인 ID>`로 지정한다.
- 이미 좋아요를 준 덱은 건너뛰고, 싫어요였다면 좋아요로 바꾼다. `--undo`는 그 계정의 좋아요를 취소한다.
- 패치로 티어가 바뀌면 `--undo`로 이전 덱을 취소하고 새 덱에 준다. `clear_db`는 리액션도 지우므로 세트 전환 뒤 다시 실행한다.
- 로컬 검증: 적용 3개, 재실행 시 건너뜀 3개, 세 덱 모두 좋아요 1·리액션 1개 확인. DB 데이터만 바꾸므로 uWSGI 재시작은 필요 없다.
## 서버 전용 덱 설명 (2026-12-20)

배포 서버 API(`/meta/metasearch/`)로 100개 덱을 조회해 설명이 빈 덱 8개를 찾았다. 모두 로컬 DB에 없는 덱이라 `meta_guides.json`과 분리한 `Crawling/data/meta_guides_server.json`으로 전달한다. `export_meta_guides`는 로컬 DB 기준으로 `meta_guides.json`만 다시 쓰므로 이 파일을 덮어쓰지 않는다.

| 서버 ID | 덱 | 대표/리롤 레벨 |
|---|---|---|
| 1195 | 경호대 잭스/레나타 글라스크 | 7 / 6 |
| 1199 | 신속타격대 레넥톤 | 8 / 6 |
| 1200 | Ionic Spark 애니 | 8 / 7 |
| 1211 | 비치 팝 탈리야/그레이브즈 2 | 9 / 9 |
| 1169 | 전쟁기계 베인 | 9 / 8 |
| 1174 | 펜타킬 케일 | 9 / 8 |
| 1180 | 전쟁기계 그레이브즈/케일 | 8 / 8 |
| 1207 | 앙코르 자야 | 8 / 8 |

``````bash
python manage.py import_meta_guides Crawling/data/meta_guides_server.json --dry-run
python manage.py import_meta_guides Crawling/data/meta_guides_server.json
``````

- 서버 API는 장착 아이템을 내려주지 않는다. 배치·성급·위치는 서버 값 그대로이고, 아이템은 OP.GG 19.2 같은 덱과 로컬 유사 덱에서 가져온 추정값이다.
- 매칭은 주력 유닛(제목에 있는 유닛 중 아이템을 든 유닛)과 상징 장착 유닛이 같아야 한다. 상징은 서버 특성 수에서 확인했고, 장착 유닛은 다음과 같이 정했다. 비치 팝 탈리야/그레이브즈 2의 비치 팝 상징은 유미(로컬 유사 덱 2개), 전쟁기계 그레이브즈/케일의 신속타격대 상징은 그레이브즈(OP.GG), Ionic Spark 애니의 Ionic Spark 상징은 유일한 비 Ionic Spark 유닛인 크산테다. Ionic Spark 애니의 신동 상징은 근거가 없어 애니로 추정했다.
- 서버의 실제 아이템이나 상징 위치가 다르면 해당 덱은 `건너뜀`으로 남는다. 그때는 아래 `--missing` 내보내기 파일을 받아 실제 아이템으로 다시 맞춘다.
- 로컬 검증: 서버 배치에 추정 아이템을 넣은 임시 덱 8개(트랜잭션 롤백)가 모두 자기 설명과 `완전 일치`로 연결됐다. 이 설명들은 `[상징] 7비치팝 그브`·`전쟁기계 베인 그브`와도 맞을 수 있지만, 두 덱은 이미 롤체지지 설명이 있어 가져오기 대상이 아니다.
- 서버의 이 8개 덱은 레벨 보드도 일부 레벨만 있다(예: 앙코르 자야 8레벨만). 이번에는 설명만 전달했다.

## 서버에 남은 빈 설명 작성하기

서버의 실제 구성이 로컬과 다르거나 원본 설명에 없는 덱이면 분석 자료를 내보낸다.

```bash
python manage.py export_meta_guides /tmp/flc-missing-meta-context.json --missing
```

출력 파일에는 빈 설명 덱의 제목·대표 레벨·리롤 값·배치·성급·아이템과 해당 챔피언·아이템·특성의 수집 정보만 포함한다. 관련 특수 증강은 DB에 있을 때만 포함하며 최신 게임 수치와 같은 시점이라는 보장은 없다. 계정·댓글·DB 접속 정보·로컬 DB ID는 포함하지 않는다. DB를 변경하지 않는다.

이 파일을 로컬로 전달해 실제 구성에 맞는 설명을 작성한 후 배포용 설명 파일에 추가한다. 분석용 형식은 `flc-meta-context-v1`이므로 설명을 작성하기 전에 가져오기 명령에 직접 넣을 수 없다. 새로 저장되는 설명은 source_id에 원본 설명 제목을 남겨 어떤 설명에서 연결됐는지 확인할 수 있다.

DB 설명만 추가하는 작업이므로 Nginx·uWSGI 재시작은 필요하지 않다. 크롤러를 실행하거나 브라우저를 설치할 필요도 없다. 해당 서버가 이미 detail_info를 응답하는 코드를 사용하고 있다는 전제다.

## 수행한 로컬 검증

- Django 시스템 검사 통과
- 세트 19 설명 35개의 형식과 로컬 대표 보드 일치 확인
- 2026-12-06 추가분 15개: `import_meta_guides --update`가 아이템 묶음을 배치 순서로 다시 정렬하므로 로컬에도 적용한 뒤 내보냄. 재실행 시 `--update`·기본 모두 적용 예정 0개
- `import_meta_guides`와 `--update` 재실행 모두 적용 예정 0개로, 기존 설명을 보존함을 확인
- Ubuntu 서버 DB는 직접 접근하지 않음

새 테스트 파일은 작성하지 않았다. Linux에서 동일한 관리 명령을 사용하는 구조이며 Firefox·Chromium 설정은 변경하지 않았다.
