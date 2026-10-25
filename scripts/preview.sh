#!/usr/bin/env bash
# Try a build on Vercel before it goes to production. Prints no secrets.
#
#   scripts/preview.sh setup   once: a separate preview database and Vercel's Preview variables
#   scripts/preview.sh         each time: deploy this folder as a preview at one fixed address
#
# Previews use their own schema ("preview") in the same Tiger database, so they
# never see or touch real accounts. Vercel's login wall keeps them private.
# Production still only changes with `vercel deploy --prod`.
# Works with macOS's bash 3.2.
set -euo pipefail
cd "$(dirname "$0")/.."

PREVIEW_HOST=mumble-preview-klee1611.vercel.app

env_value() {  # read NAME=value from an env file, without quotes
  grep "^$2=" "$1" | head -1 | cut -d= -f2- | sed -e 's/^["'\'']//' -e 's/["'\'']$//'
}

preview_db_url() {  # the production URL, pointed at the preview schema
  local url
  url=$(env_value .env.production DATABASE_URL)
  if [ -z "$url" ]; then echo "DATABASE_URL is missing from .env.production" >&2; exit 1; fi
  case "$url" in *\?*) echo "$url&options=-csearch_path%3Dpreview,public" ;; *) echo "$url?options=-csearch_path%3Dpreview,public" ;; esac
}

setup() {
  echo "1/2 Creating the preview tables (schema \"preview\")…"
  DATABASE_URL=$(preview_db_url) uv run python -c "
import psycopg
from mumble import config, db
with psycopg.connect(config.DATABASE_URL, autocommit=True) as c:
    c.execute('CREATE SCHEMA IF NOT EXISTS preview')
db.init()
with psycopg.connect(config.DATABASE_URL) as c:
    assert c.execute('select current_schema()').fetchone()[0] == 'preview'
print('   ready')"

  echo "2/2 Setting Vercel's Preview variables…"
  preview_db_url | vercel env add DATABASE_URL preview --sensitive --force --non-interactive >/dev/null
  echo "   set DATABASE_URL (preview schema)"
  # Auth0 domain, client ID and audience are public (they're in web/config.js too).
  for name in AUTH0_DOMAIN AUTH0_CLIENT_ID AUTH0_AUDIENCE; do
    value=$(env_value .env "$name")
    if [ -z "$value" ]; then echo "   $name is missing from .env"; exit 1; fi
    vercel env add "$name" preview --value "$value" --type config --force --non-interactive >/dev/null
    echo "   set $name"
  done
  # Its own calendar-link secret, so a preview link never opens a production event.
  openssl rand -hex 32 | tr -d '\n' | vercel env add MUMBLE_ICS_SECRET preview --sensitive --force --non-interactive >/dev/null
  echo "   set MUMBLE_ICS_SECRET (new random value)"
  if vercel env rm MUMBLE_TOKEN preview -y --non-interactive >/dev/null 2>&1; then
    echo "   removed the old MUMBLE_TOKEN"
  fi
  echo
  echo "Last step, in Auth0 (Applications → Mumble → Settings), add"
  echo "   https://$PREVIEW_HOST"
  echo "to Allowed Callback URLs, Allowed Logout URLs and Allowed Web Origins (after a comma)."
}

deploy() {
  echo "Deploying a preview of $(git branch --show-current) @ $(git rev-parse --short HEAD)…"
  url=$(vercel deploy --non-interactive)
  vercel alias set "$url" "$PREVIEW_HOST" --non-interactive >/dev/null
  echo
  echo "Preview: https://$PREVIEW_HOST"
  echo "   (this build: $url)"
  echo "Memos recorded there are sorted when you run:"
  echo "   DATABASE_URL=\"\$(scripts/preview.sh db-url)\" uv run --group nap python -m mumble.nap"
  echo "Happy with it? Ship the same commit:  vercel deploy --prod"
}

case "${1:-deploy}" in
  setup) setup ;;
  deploy) deploy ;;
  db-url) preview_db_url ;;
  *) echo "usage: scripts/preview.sh [setup|deploy|db-url]" >&2; exit 2 ;;
esac
