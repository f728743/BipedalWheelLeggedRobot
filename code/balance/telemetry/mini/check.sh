#!/bin/sh
# Только локальная проверка исходников Mini на Mac. Нет драйверов USB или CAN.
set -eu
file=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
cd "$(dirname "$0")"
expected=a8cbc2af68deccdadad150e20d8337cc7a1ae430f8ccb441625315e2f04d2430
test "$(shasum -a 256 "$file" | cut -d' ' -f1)" = "$expected"
out=$(mktemp -d)
for name in can_helpers.hpp can_simple.cpp can_simple.hpp; do
    bsdtar -xOf "$file" "*/Firmware/communication/$name" > "$out/$name"
done
touch "$out/odrive_main.h"
c++ -std=c++17 -I. -I"$out" test.cpp -o "$out/check"
"$out/check"
