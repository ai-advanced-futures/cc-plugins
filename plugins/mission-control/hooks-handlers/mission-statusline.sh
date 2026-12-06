#!/bin/bash
# Mission-control statusline renderer.
# Uses "$PWD" prefix (I9) and numeric-suffix sort (I8) for deterministic ordering.

set -euo pipefail

STATUS_FILE=""
for MDIR in $(ls -d "${PWD}"/.mission-[0-9][0-9][0-9] 2>/dev/null | sort -r); do
    CANDIDATE="$MDIR/mission-status.json"
    if [ -s "$CANDIDATE" ]; then
        STATUS_FILE="$CANDIDATE"
        break
    fi
done

[ -z "$STATUS_FILE" ] && exit 0

MID=$(jq -r '.mission_id // ""' "$STATUS_FILE")
MNAME=$(jq -r '.mission_name // ""' "$STATUS_FILE" | cut -c1-20)
CDPO=$(jq -r '.current_dpo // ""' "$STATUS_FILE")
TDPO=$(jq -r '.total_dpos // ""' "$STATUS_FILE")
STAGE=$(jq -r '.current_stage // ""' "$STATUS_FILE")
SIDX=$(jq -r '.stage_index // ""' "$STATUS_FILE")
STOT=$(jq -r '.stages_total // ""' "$STATUS_FILE")
MODE=$(jq -r '.lifecycle_mode // ""' "$STATUS_FILE")
CONF=$(jq -r '.overall_confidence // ""' "$STATUS_FILE")
ELAP=$(jq -r '.elapsed_s // 0' "$STATUS_FILE")
REFUSAL=$(jq -r '.refusal_reason // ""' "$STATUS_FILE")

EH=$((ELAP / 3600))
EM=$(((ELAP % 3600) / 60))
ELAP_STR="${EH}h${EM}m"

if [ -n "$REFUSAL" ] && [ "$REFUSAL" != "null" ]; then
    printf "MC:%s │ ERROR │ %s\n" "$MID" "$REFUSAL"
    exit 0
fi

printf "MC:%s %s │ DPO %s/%s │ stage:%s (%s/%s) │ mode:%s │ conf:%s │ %s\n" \
    "$MID" "$MNAME" "$CDPO" "$TDPO" "$STAGE" "$SIDX" "$STOT" "$MODE" "$CONF" "$ELAP_STR"
