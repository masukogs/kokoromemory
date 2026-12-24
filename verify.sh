#!/bin/sh
set -eu
cd "$(dirname "$0")"
export KOKORO_DB=:memory:
python -m unittest -v test_game test_multi test_topics test_security
python -m unittest -v test_release test_hardening test_shutdown test_expiry test_periodic test_strict_json test_backup
python -m unittest -v test_soak
python -m unittest -v test_restore
python -m unittest -v test_live
python -m py_compile server.py topics.py
node --check game.js

node test_timeout.js
