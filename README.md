# Openings

미국, 유럽, 한국, 동아시아 회사의 인턴십·펠로우십·정규직 공고와 대학 연구 프로그램 일정을 한곳에서 찾아보는 페이지입니다.

- 직무, 지역, 형태, 회사로 거르기
- 관심 공고 저장과 지원 단계 관리 (GitHub로 로그인하면 계정에 저장되어 다른 기기에서도 이어짐)
- 매일 새로 열린 공고와 닫힌 공고 반영
- 대학 여름 연구 프로그램 마감일 보기

## 구성

| 경로 | 내용 |
|---|---|
| `site/index.html` | 페이지 |
| `site/jobs.json`, `site/meta.json` | 공고 데이터와 갱신 날짜 |
| `site/sync.js`, `site/config.js` | 로그인과 저장 동기화, Supabase 주소와 공개 키 |
| `supabase/schema.sql` | 데이터베이스 표와 접근 규칙 |
| `update.py` | 공고 수집기 (Python 표준 라이브러리만 사용) |
| `data.sh` | `data` 브랜치에서 공고 데이터를 읽고 저장 |
| `.github/workflows/deploy.yml` | 매일 공고 갱신과 GitHub Pages 배포 |

## 배포

GitHub Actions가 매일 아침 8시 17분(한국 시간)쯤 공고를 새로 모아 GitHub Pages에 배포합니다. `main`의 `site/`가 바뀔 때도 배포합니다. 바로 갱신하려면 **Actions → Update and deploy → Run workflow**를 누릅니다.

최신 공고 데이터는 `data` 브랜치에 커밋 하나로만 보관하고, `main`의 데이터는 `data` 브랜치가 없을 때만 씁니다. 처음 한 번은 저장소의 **Settings → Pages → Source**를 **GitHub Actions**로 바꿔야 합니다.

## 백엔드 켜기 (Supabase)

`site/config.js`가 비어 있으면 저장한 공고는 그 브라우저에만 남습니다. 계정에 저장하려면 한 번만 설정합니다.

1. [Supabase](https://supabase.com)에서 프로젝트를 만듭니다.
2. **SQL Editor**에 `supabase/schema.sql`을 붙여 넣고 실행합니다.
3. GitHub의 **Settings → Developer settings → OAuth Apps**에서 앱을 만듭니다. Homepage URL은 `https://openprojectarchive.github.io/Openings/`, callback URL은 `https://<프로젝트 ID>.supabase.co/auth/v1/callback`입니다.
4. Supabase의 **Authentication**에서 GitHub 로그인을 켜고 그 앱의 Client ID와 Client secret을 넣습니다. **URL Configuration**의 Site URL과 Redirect URLs에는 `https://openprojectarchive.github.io/Openings/`를 넣습니다.
5. 프로젝트 주소와 publishable(anon) 키를 `site/config.js`에 넣고 `main`에 올립니다.

publishable 키는 공개되어도 됩니다. 각 사용자는 데이터베이스 규칙에 따라 자기 행만 읽고 쓸 수 있습니다. secret 키와 service_role 키, Client secret은 저장소에 넣지 마세요. 혼자 쓰려면 처음 로그인한 뒤 Supabase에서 새 가입을 꺼 두세요.

## 로컬에서 보기

```
python -m http.server 8765 --directory site
```

브라우저에서 http://localhost:8765 를 엽니다.

## 공고 갱신

```
python update.py
```

`bash data.sh load`로 최신 데이터를 먼저 받아 두면 이어서 갱신합니다. 5분쯤 걸리며 `site/jobs.json`과 `site/meta.json`을 새로 씁니다. 공고는 각 회사의 공개 채용 페이지에서 읽고, 자동 수집을 금지한 사이트에는 접속하지 않습니다. 접속 제한에 걸린 회사는 이전 목록을 최대 14일 유지합니다.

이미 마감된 공고가 있을 수 있으니 지원 전에 원문을 확인하세요. 공고의 권리는 각 회사에 있습니다.
