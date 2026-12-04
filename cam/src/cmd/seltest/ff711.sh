#!/bin/bash
# simuliert ffmpeg 7.1.1: NVENC geht (ersetzt durch libx264, da keine GPU)
args=(); for a in "$@"; do case "$a" in h264_nvenc) a=libx264;; p1) a=ultrafast;; ull) a=zerolatency;; esac; args+=("$a"); done
if [[ "$*" == *h264_nvenc* ]]; then
  # nvenc-spezifische Optionen entfernen
  out=(); skip=0; for a in "${args[@]}"; do if [[ $skip == 1 ]]; then skip=0; continue; fi; case "$a" in -zerolatency|-rc) skip=1; continue;; esac; out+=("$a"); done; args=("${out[@]}")
fi
if [[ "$*" == *h264_qsv* || "$*" == *h264_amf* ]]; then echo "Error while opening encoder" >&2; exit 1; fi
exec ffmpeg "${args[@]}"
