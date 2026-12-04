#!/bin/sh
echo "fakecam $*" >&2
exec cat > /dev/null
