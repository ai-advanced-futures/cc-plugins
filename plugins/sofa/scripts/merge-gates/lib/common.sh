# Shared start of each gate script of the sofa plugin folder scripts/merge-gates/ (D-9093).
# A gate script sets GATE_ARGS (the count of its arguments, with the work folder) and then sources this file.
# - `<script> version` prints the SHA-256 hash of the script, for the script_version of gate_results.
# - Else $1 is the work folder: a git work folder. The script runs git there.
# - Exit 0: pass. Exit 1: fail. Each other exit: uncertain. The last line of the output is the detail.
# A gate script changes no ref, no worktree and no branch. It reads B_c from an argument, never origin/main,
# because other sessions move origin/main.
set -o pipefail
if [ "${1:-}" = version ]; then
  shasum -a 256 "$0" | cut -d' ' -f1
  exit 0
fi
[ "$#" -eq "$GATE_ARGS" ] || { echo "uncertain: $# arguments, need $GATE_ARGS"; exit 3; }
cd -- "$1" || { echo "uncertain: no work folder $1"; exit 3; }
git rev-parse --git-dir >/dev/null 2>&1 || { echo "uncertain: $1 is not a git work folder"; exit 3; }
shift
d() { echo "DIFF ($1)"; exit 1; }
