#!/bin/bash
# Check more images, adding to the results of atomic_defaults.sh.
exec "$(dirname "$0")/atomic_defaults.sh" "${@:?usage: atomic_retry.sh IMAGE...}"
