#!/usr/bin/env bash
# 공고 데이터를 data 브랜치에서 읽고(load) 저장한다(save).
# data 브랜치에는 최신본 커밋 하나만 두어 저장소가 커지지 않게 한다.
set -euo pipefail
files=(site/jobs.json site/meta.json state.json)
case "${1:-}" in
  load)
    ref=$(git ls-remote --heads origin refs/heads/data)
    if [ -z "$ref" ]; then echo 'no data branch yet, using files in this branch'; exit 0; fi
    git fetch --quiet --depth=1 origin refs/heads/data
    for f in "${files[@]}"; do git show "FETCH_HEAD:$f" > "$f"; done
    echo "loaded $(git log -1 --format=%s FETCH_HEAD)" ;;
  save)
    export GIT_INDEX_FILE="$(git rev-parse --absolute-git-dir)/data-index"
    export GIT_AUTHOR_NAME='github-actions[bot]' GIT_AUTHOR_EMAIL='41898282+github-actions[bot]@users.noreply.github.com'
    export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
    git read-tree --empty
    git add -f "${files[@]}"
    commit=$(git commit-tree "$(git write-tree)" -m "Data $(date +%F)")
    rm -f "$GIT_INDEX_FILE"
    git push --quiet --force origin "$commit:refs/heads/data"
    echo "saved $commit" ;;
  *) echo 'usage: data.sh load|save' >&2; exit 2 ;;
esac
