#!/usr/bin/env bash
# Restore ASUS fan curves, keyboard RGB, battery threshold, and Panel Overdrive after suspend/hibernate.
set -euo pipefail

if [[ "${1:-}" == "post" ]]; then
    if [[ -x /usr/local/bin/caelestia-cc ]]; then
        /usr/local/bin/caelestia-cc restore >/dev/null 2>&1 || true
    fi
fi
