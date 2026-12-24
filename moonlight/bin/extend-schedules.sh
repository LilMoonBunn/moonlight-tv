#!/bin/bash
# Keep every FieldStation42 channel scheduled at least DAYS days ahead.
# usage: extend-schedules.sh [DAYS]     (default 92, about three months)
DAYS=${1:-92}
# network_name of every channel that has a schedule (edit to match your confs/)
STATIONS="Shows1 Shows2 Shows3 Movies"
LOG=~/fs42-logs/extend.log
mkdir -p ~/fs42-logs
cd ~/FieldStation42 || exit 1
. env/bin/activate
target=$(date -d "+$DAYS days" +%s)
echo "=== $(date '+%F %T') extend to $(date -d "@$target" +%F)" >> "$LOG"

for round in $(seq 1 30); do
  need=""
  summary=$(python3 station_42.py -e 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g')
  for n in $STATIONS; do
    end=$(printf '%s\n' "$summary" | grep -a "^$n schedule extents" | sed -E 's/.* to ([0-9]{4}-[0-9]{2}-[0-9]{2} [0-9:]+)$/\1/')
    case "$end" in
      [0-9][0-9][0-9][0-9]-*) end_s=$(date -d "$end" +%s) ;;
      *) end_s=0 ;;      # no schedule yet
    esac
    [ "$end_s" -lt "$target" ] && need="$need $n"
  done
  [ -z "$need" ] && { echo "all stations covered after $((round-1)) rounds" >> "$LOG"; exit 0; }
  echo "round $round: adding a week to:$need" >> "$LOG"
  python3 station_42.py -w $need >> "$LOG" 2>&1
done
echo "gave up after 30 rounds" >> "$LOG"
exit 1
