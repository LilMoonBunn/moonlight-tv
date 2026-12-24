#!/bin/bash
# Fit the whole desktop inside the CRT's visible area.
# ~/.config/crt-margins holds "LEFT RIGHT TOP BOTTOM" in pixels of black margin.
# usage: crt-screen.sh [LEFT RIGHT TOP BOTTOM]   (with arguments, saves and applies them)
export DISPLAY=${DISPLAY:-:0}
W=800 H=600
conf=~/.config/crt-margins
[ $# -eq 4 ] && echo "$*" > $conf
read -r l r t b < $conf 2>/dev/null || { l=0; r=0; t=0; b=0; }
out=$(xrandr | awk '/ connected/{print $1; exit}')
matrix=$(awk -v W=$W -v H=$H -v l=$l -v r=$r -v t=$t -v b=$b 'BEGIN{
  sx=W/(W-l-r); sy=H/(H-t-b);
  printf "%.5f,0,%.2f,0,%.5f,%.2f,0,0,1", sx, -l*sx, sy, -t*sy }')
xrandr --output "$out" --mode ${W}x${H} --rate 75 --fb ${W}x${H} --transform "$matrix" 2>/dev/null
# tell apps the desktop is exactly WxH, not the larger transformed area
xrandr --delmonitor CRT 2>/dev/null
xrandr --setmonitor CRT ${W}/160x${H}/90+0+0 "$out"
echo "$out margins left=$l right=$r top=$t bottom=$b"
