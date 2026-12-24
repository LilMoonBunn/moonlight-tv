#!/bin/bash
# usage: getani_mux.sh <folder> <range> <audio-lang: en|ja> <query...>
# ani-cli's downloader drops the separate audio tracks of some streams; this grabs the video with ani-cli,
# then fetches the chosen audio rendition from the same master playlist and muxes them. Dub mode (--dub).
dir=~/ani-work/$1; rng=$2; lang=$3; shift 3
mkdir -p "$dir"; cd "$dir" || exit 1
export ANI_CLI_DOWNLOAD_DIR=$PWD
dump=/tmp/master_dump_$1.txt
for i in $(seq ${rng%-*} ${rng#*-}); do
  ls *"Episode $i.mp4" >/dev/null 2>&1 && continue
  for try in 1 2 3; do
    rm -f "$dump" *"Episode $i.mp4" .tmp_v.mp4 .tmp_a.m4a
    ANI_DUMP="$dump" $HOME/.local/bin/ani-cli-dbg -d -S ${SEL:-1} -e $i -q 720 --dub "$@" </dev/null >/dev/null 2>&1
    v=$(ls *"Episode $i.mp4" 2>/dev/null | head -1); [ -z "$v" ] && continue
    M=$(sed -n 's/^MASTER=//p' "$dump"); R=$(sed -n 's/^REFR=//p' "$dump")
    U=$(grep "LANGUAGE=\"$lang\"" "$dump" | head -1 | sed -E 's/.*URI="([^"]*)".*/\1/')
    [ -z "$M" ] || [ -z "$U" ] && { echo "$(date +%T) $1 ep$i no $lang audio in master"; rm -f "$v"; continue; }
    mv "$v" .tmp_v.mp4
    if ffmpeg -nostdin -extension_picky 0 -referer "$R" -loglevel error -y -i "${M%/*}/$U" -c copy .tmp_a.m4a \
       && ffmpeg -nostdin -loglevel error -y -i .tmp_v.mp4 -i .tmp_a.m4a -map 0:v -map 1:a -c copy -metadata:s:a:0 language=$([ $lang = en ] && echo eng || echo jpn) -shortest "$v"; then
      [ -f "${v%.mp4}.vtt" ] || true
      rm -f .tmp_v.mp4 .tmp_a.m4a; break
    else
      rm -f "$v" .tmp_v.mp4 .tmp_a.m4a
    fi
  done
  echo "$(date +%T) $(basename $dir) ep$i $(ls *"Episode $i.mp4" 2>&1 | head -1)"
done
