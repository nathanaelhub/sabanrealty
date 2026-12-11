#!/bin/bash
# Post-push production verification for sabanrealty.com.
#   bash scripts/site-test/prod-check.sh            # waits for origin/main (fetched first)
#   bash scripts/site-test/prod-check.sh <commit>   # waits for that commit
# Waits for the GitHub Pages build of the target commit, then spot-checks live URLs.
# The local HEAD is never used: it may not be on origin (e.g. a worktree or an unpushed main).
set -u
cd "$(dirname "$0")/../.."
FAIL=0
chk() { # name, condition(0=ok)
  if [ "$2" -eq 0 ]; then echo "  PASS: $1"; else echo "  FAIL: $1"; FAIL=1; fi
}

git fetch -q origin main || { echo "PROD-CHECK: could not fetch origin main"; exit 1; }
if [ $# -ge 1 ]; then
  SHA=$(git rev-parse --verify -q "$1^{commit}") \
    || { echo "PROD-CHECK: '$1' is not a commit in this clone (try git fetch)"; exit 1; }
  LABEL="$1"
else
  SHA=$(git rev-parse origin/main)
  LABEL="origin/main"
fi
# Pages builds only what is on the remote: refuse a target origin/main does not contain.
if ! git merge-base --is-ancestor "$SHA" origin/main; then
  echo "PROD-CHECK: $LABEL (${SHA:0:8}) is not on origin/main, so Pages will never build it."
  echo "  Push or merge it first, or pass a commit that is on origin/main."
  exit 1
fi
TARGET=${SHA:0:8}

echo "== Waiting for GitHub Pages build of $LABEL ($TARGET) (max ~4 min) =="
BUILT=1
for i in $(seq 1 24); do
  ST=$(gh api repos/nathanaelhub/sabanrealty/pages/builds/latest 2>/dev/null \
       | python3 -c "import sys,json;d=json.load(sys.stdin);print(d.get('status'),d.get('commit',''),(d.get('error') or {}).get('message'))" 2>/dev/null)
  echo "  t+$((i*10))s: $ST"
  read -r BSTATUS BCOMMIT _ <<< "$ST"
  # Done when the latest build is the target or a later commit that contains it.
  if [ "$BSTATUS" = "built" ] && [ -n "$BCOMMIT" ] && git merge-base --is-ancestor "$SHA" "$BCOMMIT" 2>/dev/null; then
    BUILT=0; break
  fi
  echo "$ST" | grep -qi "errored" && break
  sleep 10
done
chk "Pages build completed for $LABEL ($TARGET)" $BUILT

echo "== Live spot checks =="
for u in "" "buy/" "rent/" "blog/" "sitemap.xml"; do
  CODE=$(curl -s -o /dev/null -w '%{http_code}' "https://sabanrealty.com/$u")
  [ "$CODE" = "200" ]; chk "https://sabanrealty.com/$u -> 200 (got $CODE)" $?
done

# one listing + one blog post from the target commit's sitemap (not the working tree)
SITEMAP=$(git show "$SHA:sitemap.xml")
LISTING=$(grep -oE '<loc>https://sabanrealty\.com/properties/[a-z0-9-]+/</loc>' <<< "$SITEMAP" | head -1 | sed 's/<[^>]*>//g')
POST=$(grep -oE '<loc>https://sabanrealty\.com/blog/[a-z0-9-]+/</loc>' <<< "$SITEMAP" | head -1 | sed 's/<[^>]*>//g')
for u in "$LISTING" "$POST"; do
  [ -n "$u" ] || continue
  CODE=$(curl -s -o /dev/null -w '%{http_code}' "$u")
  [ "$CODE" = "200" ]; chk "$u -> 200 (got $CODE)" $?
done

# assets + invariants
curl -s https://sabanrealty.com/css/styles.min.css | grep -q 'property-ribbon'; chk "min CSS live (has property-ribbon)" $?
CODE=$(curl -s -o /dev/null -w '%{http_code}' https://sabanrealty.com/js/main.min.js)
[ "$CODE" = "200" ]; chk "main.min.js serves (got $CODE)" $?
N=$(curl -s "$LISTING" | grep -c 'content="noindex"'); [ "$N" = "0" ]; chk "listing pages indexable (noindex=$N)" $?
N=$(curl -s https://sabanrealty.com/property-detail.html | grep -c 'content="noindex"'); [ "$N" = "1" ]; chk "bare engine is noindex" $?

echo
[ $FAIL -eq 0 ] && { echo "PROD-CHECK: ALL PASS"; exit 0; }
echo "PROD-CHECK: FAILURES"
exit 1
