#!/bin/sh
# Convenience wrapper; the implementation is the cross-platform coco-qml.py
# (Windows users run "python coco-qml.py ..." directly).
exec python3 "$(dirname "$0")/coco-qml.py" "$@"
