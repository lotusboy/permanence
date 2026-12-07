#!/bin/bash
# timeline.sh — Permanence's recent history, one line per commit: "<date>  <subject>" (review S-15).
# The nightly consolidation runs unattended. It used to be granted `git log` itself, and
# `git log --output=<file>` writes any file the account can write, with text the caller chooses, so
# that grant allowed a write anywhere. This script takes one optional argument, a count, and nothing
# else, so granting it grants only reading the timeline.
#
# Usage: timeline.sh [N]   the last N commits (default 30; N is a whole number from 1 to 1000)
set -u
PERMA="${PERMA_DIR:-$HOME/permanence}"
n="${1:-30}"
if [ "$#" -gt 1 ] || ! [[ "$n" =~ ^([1-9][0-9]{0,2}|1000)$ ]]; then
  echo "usage: timeline.sh [N]   (N: a whole number from 1 to 1000)" >&2
  exit 2
fi
exec git -C "$PERMA" log --pretty=format:"%ad  %s" --date=short -"$n"
