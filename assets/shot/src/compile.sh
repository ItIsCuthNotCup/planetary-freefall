#!/bin/sh
set -e
clang++ -O3 -dynamiclib -fobjc-arc -framework Foundation -framework Metal src/gpu.mm -o build/gpu.dylib
clang++ -O3 -dynamiclib -fobjc-arc -framework Foundation -framework Metal src/visor.mm -o build/visor.dylib
