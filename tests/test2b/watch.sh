#!/usr/bin/env bash
# usage: watch.sh <cli> <owner/slug> <outdir>; polls status, retries, downloads output when done
cli="$1"; ref="$2"; out="$3"; mkdir -p "$out"
while true; do
  s=$($cli kernels status "$ref" 2>&1 | grep -o 'KernelWorkerStatus\.[A-Z_]*\|COMPLETE\|ERROR\|CANCEL[A-Z]*\|RUNNING\|QUEUED' | head -1)
  echo "$(date -u +%FT%TZ) $s" >> "$out/status.log"
  case "$s" in *COMPLETE*|*ERROR*|*CANCEL*) break;; esac
  sleep 60
done
for i in $(seq 1 20); do $cli kernels output "$ref" -p "$out" >> "$out/download.log" 2>&1 && ls "$out"/*.zip >/dev/null 2>&1 && break; sleep 30; done
echo "$(date -u +%FT%TZ) done" >> "$out/status.log"
