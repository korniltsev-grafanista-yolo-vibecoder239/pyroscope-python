#!/bin/sh
pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io >/dev/null 2>&1 || exit 99
(apt-get update -qq && apt-get install -y -qq gdb) >/dev/null 2>&1 || { echo no gdb; exit 98; }
SECS=1 gdb -q -batch -ex run -ex 'bt 25' -ex 'info registers rsp' -ex 'info threads' --args python /h/stk.py ${STK:-262144} ${DEP:-340} prof 2>&1 | grep -v '^\[New Thread\|^\[Thread .* exited\|Using host libthread' | tail -n 60
