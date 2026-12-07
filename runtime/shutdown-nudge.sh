#!/usr/bin/env bash
# shutdown-nudge.sh — a weekday end-of-day notification reminding you to run /perma-shutdown,
# so the day's open loops land in Permanence instead of coming home with you. Opt-in scaffolding for
# the /perma-shutdown ritual; the ritual is the point, this just remembers it for you.
#
#   (no args)          fire the notification now — this is what the scheduled task runs
#   --install [HH:MM]  install/reload the Mon–Fri schedule (default 17:00)
#   --uninstall        remove it
#
# Notification backend is per-OS (macOS: osascript, Linux: notify-send if present, Windows: msg.exe
# via Git Bash) and degrades to a log line if no native notifier is available — the schedule is the
# load-bearing part; the popup is a nice-to-have.
set -uo pipefail
PERMA="${PERMA_DIR:-$HOME/permanence}"
LABEL="perma-shutdown-nudge"

notify() {
  local msg="Run /perma-shutdown to get today's open loops into Permanence before you stop."
  case "$(uname -s)" in
    Darwin)
      osascript -e "display notification \"$msg\" with title \"🧠 Wind-down\" sound name \"Glass\"" 2>/dev/null && return ;;
    Linux)
      if command -v notify-send >/dev/null 2>&1; then
        notify-send "🧠 Wind-down" "$msg" 2>/dev/null && return
      fi ;;
    MINGW*|MSYS*|CYGWIN*)
      command -v msg.exe >/dev/null 2>&1 && msg.exe "$(whoami)" "$msg" 2>/dev/null && return ;;
  esac
  echo "[$(date '+%Y-%m-%d %H:%M')] wind-down nudge: $msg" >> "$PERMA/runtime/logs/shutdown-nudge.log"
}

case "${1:-notify}" in
  --install)
    when="${2:-17:00}"
    # Check the time before anything is written (review S-27): "5pm" used to fail in the arithmetic
    # after the scheduler file was opened, leaving a half-written file. Same test as install.sh's
    # .consolidate-time.
    case "$when" in
      [01][0-9]:[0-5][0-9]|2[0-3]:[0-5][0-9]) ;;
      *) echo "shutdown-nudge: '$when' is not a time — expected HH:MM (24-hour), for example 17:00. Nothing was scheduled." >&2
         exit 2 ;;
    esac
    mkdir -p "$PERMA/runtime/logs"
    source "$PERMA/runtime/schedule-task.sh"
    # Same embedded-quote treatment as install.sh's scheduler calls (F09): $SELF is re-parsed as
    # a shell command a second time when the job fires, so a space in $PERMA needs to survive
    # that re-parse rather than word-split it.
    schedule_task "$LABEL" "\"$PERMA\"/runtime/shutdown-nudge.sh" "weekdays $when"
    ;;
  --uninstall)
    source "$PERMA/runtime/schedule-task.sh"
    unschedule_task "$LABEL"
    ;;
  *) notify ;;
esac
