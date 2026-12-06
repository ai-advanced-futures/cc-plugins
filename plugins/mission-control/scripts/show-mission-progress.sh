#!/usr/bin/env bash
# show-mission-progress.sh — tmux status-right segment for mission-control
#
# Reads ~/.config/tmux/mission_progress and renders a compact progress indicator.
# Outputs nothing when no mission is active or mission is complete.
#
# Add to ~/.tmux.conf:
#   MCROOT=$(ls -d ~/.claude/plugins/cache/cc-plugins/mission-control/*/scripts 2>/dev/null | sort -V | tail -1)
#   set -g status-right "#($MCROOT/show-mission-progress.sh) "
#
# Env overrides:
#   MISSION_NOTIFY_BG   background color (default: #4C566A Nord dark grey)
#   MISSION_NOTIFY_FG   foreground color (default: #ECEFF4 Nord white)
#   MISSION_PROGRESS_FILE   path to progress file (default: ~/.config/tmux/mission_progress)

PROGRESS_FILE="${MISSION_PROGRESS_FILE:-$HOME/.config/tmux/mission_progress}"

[ -f "$PROGRESS_FILE" ] || exit 0

# Parse flat key=value file
plan_id="" dpos_completed=0 dpos_total=0 wave=0 status=""
while IFS='=' read -r key val; do
    case "$key" in
        plan_id)        plan_id="$val" ;;
        dpos_completed) dpos_completed="$val" ;;
        dpos_total)     dpos_total="$val" ;;
        wave)           wave="$val" ;;
        status)         status="$val" ;;
    esac
done < "$PROGRESS_FILE"

# Render nothing for terminal states or incomplete data
[ "$status" = "completed" ] && exit 0
[ "$status" = "aborted" ]   && exit 0
[ -z "$plan_id" ]           && exit 0
[ "$dpos_total" -le 0 ] 2>/dev/null && exit 0

# Build 8-block progress bar
BAR_WIDTH=8
filled=$(( dpos_completed * BAR_WIDTH / dpos_total ))
empty=$(( BAR_WIDTH - filled ))
bar=""
for ((i=0; i<filled; i++)); do bar="${bar}■"; done
for ((i=0; i<empty;  i++)); do bar="${bar}□"; done

BG="${MISSION_NOTIFY_BG:-#4C566A}"
FG="${MISSION_NOTIFY_FG:-#ECEFF4}"

# Truncate plan slug to 8 chars
slug="${plan_id:0:8}"

printf '#[bg=%s,fg=%s,bold] %s %s %d/%d · wave %d #[default]' \
    "$BG" "$FG" "$slug" "$bar" "$dpos_completed" "$dpos_total" "$wave"
