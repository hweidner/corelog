#!/bin/sh

# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Harald Weidner <hweidner@gmx.net>

CORELOG_VERSION="${CORELOG_VERSION:-unknown}"
echo "This is CoreLOG version $CORELOG_VERSION"

PIPE="/tmp/corelog.pipe"
rm -f "$PIPE"
mkfifo "$PIPE"

# Run corelog.py and CoreDNS 
python3 -u /etc/coredns/corelog.py < "$PIPE" &
PID_CORELOG=$!

coredns -conf /etc/coredns/Corefile > "$PIPE" 2>&1 &
PID_COREDNS=$!

cleanup() {
    echo "Stopping CoreDNS..."
    kill -TERM "$PID_COREDNS" 2>/dev/null
    wait "$PID_COREDNS" 2>/dev/null
    
    echo "CoreDNS stopped. Waiting for corelog to finish processing remaining logs..."
    wait "$PID_CORELOG" 2>/dev/null
    
    echo "Exiting."
    rm -f "$PIPE"
    exit 0
}

# Trap SIGTERM (Docker/K8s stop) and SIGINT (Ctrl+C)
trap cleanup TERM INT

wait "$PID_COREDNS"
wait "$PID_CORELOG"
rm -f "$PIPE"
exit 0
