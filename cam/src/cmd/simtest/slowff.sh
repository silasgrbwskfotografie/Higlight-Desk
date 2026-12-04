#!/bin/bash
args=()
for a in "$@"; do
  if [[ "$a" == scale=*bgr0 && "$*" == *pipe:0* ]]; then a="setpts=1.25*PTS,realtime,$a"; fi
  args+=("$a")
done
exec ffmpeg "${args[@]}"
