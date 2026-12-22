set -eu
x86_64-w64-mingw32-windres --preprocessor="$(command -v x86_64-w64-mingw32-gcc-posix)" --preprocessor-arg=-E --preprocessor-arg=-xc --preprocessor-arg=-DRC_INVOKED -J rc -O coff -i progress.rc -o icon.o
x86_64-w64-mingw32-gcc-posix -Wall -Wextra -Werror -Os -shared -static-libgcc -s -o progress.dll progress.c icon.o -lcomctl32 -lgdi32 -luser32
makensis -V3 -INPUTCHARSET UTF8 -DAI desktop.nsi
