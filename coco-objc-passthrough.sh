#!/bin/sh
# Objective-C passthrough for the Coco toolchain: CoverageScanner cannot
# instrument Objective-C, so drop the injected --cs-* flags and call clang.

args=""
for arg in "$@"; do
    case "$arg" in
        --cs-*) ;;
        *) args="$args \"$arg\"" ;;
    esac
done
eval exec /usr/bin/clang "$args"
