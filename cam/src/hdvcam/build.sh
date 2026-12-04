#!/bin/bash
set -e
cd "$(dirname "$0")"
for A in x86_64 i686; do
  O=out/$A; mkdir -p $O
  CXX=$A-w64-mingw32-g++-posix; CC=$A-w64-mingw32-gcc-posix
  FL="-O2 -DUNICODE -D_UNICODE -DWIN32_LEAN_AND_MEAN_X -DVIRTUALCAM_AVAILABLE -Isrc -D_WIN32_WINNT=0x0601 -DSTRSAFE_NO_DEPRECATE"
  [ $A = x86_64 ] && FL="$FL -D_WIN64_X"
  cat > $O/module.def <<DEF
EXPORTS
    DllGetClassObject       PRIVATE
    DllCanUnloadNow         PRIVATE
    DllRegisterServer       PRIVATE
    DllUnregisterServer     PRIVATE
    DllInstall              PRIVATE
DEF
  objs=()
  for f in src/*.c; do [ $(basename $f) = feed.c ] && continue; $CC $FL -c $f -o $O/$(basename $f).o; objs+=($O/$(basename $f).o); done
  for f in src/*.cpp src/source/*.cpp; do $CXX $FL -std=c++17 -c $f -o $O/$(basename $f).o; objs+=($O/$(basename $f).o); done
  $CXX -shared -o $O/hdcam-vcam.dll "${objs[@]}" $O/module.def -static -static-libgcc -static-libstdc++ \
     -lgdiplus -lstrmiids -lwinmm -lole32 -loleaut32 -luuid -lshlwapi -lsetupapi -Wl,--enable-stdcall-fixup
  $CC -O2 -Isrc -o $O/hdcam-vcam-feed.exe src/feed.c $O/shared-memory-queue.c.o $O/tiny-nv12-scale.c.o -static -lwinmm
  $A-w64-mingw32-strip $O/hdcam-vcam.dll $O/hdcam-vcam-feed.exe
done
ls -la out/*/
