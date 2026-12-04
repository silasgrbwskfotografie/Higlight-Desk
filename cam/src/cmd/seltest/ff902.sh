#!/bin/bash
# simuliert ffmpeg 9.0.2 auf GTX 1060 mit Treiber 581.57
if [[ "$*" == *h264_nvenc* ]]; then
  echo "[h264_nvenc @ 0x1] Driver does not support the required nvenc API version. Required: 13.1 Found: 13.0" >&2
  echo "[h264_nvenc @ 0x1] The minimum required Nvidia driver for nvenc is 610.00 or newer" >&2
  echo "[vost#0:0/h264_nvenc @ 0x2] Error while opening encoder - maybe incorrect parameters such as bit_rate, rate, width or height." >&2
  echo "[out#0/null @ 0x3] Nothing was written into output file, because at least one of its streams received no packets." >&2
  exit 187
fi
if [[ "$*" == *h264_qsv* ]]; then echo "[h264_qsv @ 0x1] Error creating a MFX session: -9." >&2; exit 1; fi
if [[ "$*" == *h264_amf* ]]; then echo "[h264_amf @ 0x1] DLL amfrt64.dll failed to open" >&2; echo "Error while opening encoder" >&2; exit 1; fi
exec ffmpeg "$@"
