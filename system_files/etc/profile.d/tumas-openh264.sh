#!/bin/sh
if [ -z "${MOZ_GMP_PATH:-}" ] && [ -d /var/lib/tumas/openh264/lib64/mozilla/plugins/gmp-gmpopenh264/system-installed ]; then
    export MOZ_GMP_PATH=/var/lib/tumas/openh264/lib64/mozilla/plugins/gmp-gmpopenh264/system-installed
fi
