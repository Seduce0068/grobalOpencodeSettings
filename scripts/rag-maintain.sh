#!/usr/bin/env bash
# Keep the local RAG index fresh when its dependencies are available.
# Runs ragcore doctor first and only ingests when Qdrant and the embedding
# endpoint are healthy, so the timer is a no-op instead of a failure otherwise.
set -uo pipefail
rag_dir="${RAG_DIR:-$HOME/document/deepseek-harness/default-workspace/rag_poc}"
log="${RAG_LOG:-$HOME/.local/share/rag-maintain.log}"
ragcore="${RAGCORE_BIN:-$HOME/.local/bin/ragcore}"

mkdir -p "$(dirname "$log")"
{
	printf '[%s] start\n' "$(date -Is)"
	if ! cd "$rag_dir"; then
		printf 'rag dir missing: %s\n' "$rag_dir"
		exit 1
	fi
	report="$(mktemp)"
	# doctor exits non-zero when any check reports an error; the JSON report is
	# still complete, so parse it either way and fail only on unparsable output.
	"$ragcore" doctor --format json >"$report" 2>&1 || true
	if ! jq -e . "$report" >/dev/null 2>&1; then
		printf 'doctor produced no JSON:\n'
		cat "$report"
		rm -f "$report"
		exit 1
	fi
	status_of() { jq -r --arg n "$1" '.checks[] | select(.name == $n) | .status' "$report" 2>/dev/null | head -1; }
	qdrant="$(status_of qdrant)"
	embedding="$(status_of embedding)"
	rm -f "$report"
	if [ "$qdrant" != "ok" ] || [ "$embedding" != "ok" ]; then
		printf 'skip: qdrant=%s embedding=%s\n' "${qdrant:-unknown}" "${embedding:-unknown}"
		exit 0
	fi
	"$ragcore" ingest --skip-unreadable
	rc=$?
	printf '[%s] ingest exit=%s\n' "$(date -Is)" "$rc"
	exit "$rc"
} >>"$log" 2>&1
