#!/bin/bash
# Starts the version of the API received on standard input (a saved Docker image
# named muscat-forms-api:new). If it does not become healthy, the version that was
# running before is started again. The deploy key can run this script and nothing else.
set -euo pipefail

APP=muscat-forms-api
WAIT_SECONDS=45
MAX_BYTES=$((300 * 1024 * 1024))

stop() { echo "$1" >&2; exit 1; }
id() { docker image inspect --format '{{.Id}}' "$1" 2>/dev/null || true; }
start() { docker compose up -d --wait --wait-timeout "$WAIT_SECONDS" >/dev/null 2>&1; }

cd "$(dirname "$(readlink -f "$0")")"
exec 9>.deploy.lock
flock -n 9 || stop "Another deployment is running."

archive=$(mktemp ./incoming.XXXXXX)
trap 'rm -f "$archive"' EXIT
head -c $((MAX_BYTES + 1)) >"$archive"
[ "$(stat -c %s "$archive")" -le "$MAX_BYTES" ] || stop "The image is too large."

# Loading an image can rename others on the server, so accept our own name only.
python3 - "$archive" "$APP:new" <<'PY' 2>/dev/null || stop "This is not an image of $APP."
import json, sys, tarfile

path, name = sys.argv[1:]
with tarfile.open(path) as archive:
    files = archive.getnames()
    assert len(files) == len(set(files))
    manifest = json.load(archive.extractfile("manifest.json"))
    names = [tag for image in manifest for tag in image["RepoTags"]]
    if "index.json" in files:
        for image in json.load(archive.extractfile("index.json"))["manifests"]:
            full = image.get("annotations", {}).get("io.containerd.image.name")
            names += [full.removeprefix("docker.io/library/")] if full else []
    if "repositories" in files:
        for repository, tags in json.load(archive.extractfile("repositories")).items():
            names += [f"{repository}:{tag}" for tag in tags]
    assert set(names) == {name}
PY

docker load --quiet --input "$archive" >/dev/null
new=$(id "$APP:new") running=$(id "$APP:latest") older=$(id "$APP:previous")
[ -n "$running" ] || stop "There is no running version to return to."
docker tag "$APP:new" "$APP:latest"
docker image rm "$APP:new" >/dev/null

if start; then
  if [ "$new" != "$running" ]; then
    docker tag "$running" "$APP:previous"
    [ -z "$older" ] || [ "$older" = "$new" ] || [ "$older" = "$running" ] ||
      docker image rm "$older" >/dev/null 2>&1 || true
  fi
  echo "The new version is running and healthy."
else
  docker tag "$running" "$APP:latest"
  start || stop "The new version failed, and the one before it is not healthy either. Check the server now."
  [ "$new" = "$older" ] || docker image rm "$new" >/dev/null 2>&1 || true
  stop "The new version did not become healthy. The one before it is running again."
fi
