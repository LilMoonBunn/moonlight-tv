#!/bin/bash
# usage: getani.sh <folder> <range> <query...>   downloads into ~/ani-work/<folder>
dir=~/ani-work/$1; rng=$2; shift 2
mkdir -p "$dir"; cd "$dir" || exit 1
export ANI_CLI_DOWNLOAD_DIR=$PWD
for i in $(seq ${rng%-*} ${rng#*-}); do
  n=$(printf "%02d" $i)
  ls *"Episode $i.mp4" >/dev/null 2>&1 && continue
  for try in 1 2 3; do
    ani-cli -d -S ${SEL:-1} -e $i -q 720 $ANI_FLAGS "$@" </dev/null >/dev/null 2>&1
    ls *"Episode $i.mp4" >/dev/null 2>&1 && break
  done
  echo "$(date +%T) $(basename $dir) ep$i $(ls *"Episode $i.mp4" 2>&1 | head -1)"
done
