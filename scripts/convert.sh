#!/bin/bash
set -eu
shopt -s nullglob
program=${AOO_PROGRAM:?Set AOO_PROGRAM to the local OpenOffice program directory}
pipe=aci_$$
profile=$(mktemp -d)
export HOME="$profile" XDG_CACHE_HOME="$profile/cache"
mkdir -p "$2"
"$program/soffice" "-env:UserInstallation=file://$profile" -headless -nologo -nofirststartwizard "-accept=pipe,name=$pipe;urp;StarOffice.ServiceManager" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
"$program/python" scripts/openoffice_export.py "$pipe" "$2" "$1"/*.xlsx "$1"/*.docx
