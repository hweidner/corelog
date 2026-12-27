#!/usr/bin/python3 -u

# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Harald Weidner <hweidner@gmx.net>

# This script reads CoreDNS log lines from stdin and generates statistics about the requests.
# It is intended to be used with the CoreDNS log and errors plugins in standard log format.
#
# The script is started as destination for the CoreDNS output like in a Linux pipe:
#   coredns -conf /etc/coredns/Corefile 2>&1 | /usr/bin/python3 -u /path/to/corelog.py
#
# The script generates statistics every 5 minutes (configurable in the SLICE variable)
# and prints them to stdout. Log lines of queries with return codes NOERROR and NXDOMAIN
# are intercepted and counted for the statistics. All other log lines are printed to stdout
# directly.


import sys
import time

# configuration
SLICE = 300     # 5 minutes
WARN_NXD = 0.4  # warning threshold for NXDOMAIN requests
CRIT_NXD = 0.8  # critical threshold for NXDOMAIN requests
WARN_ERR = 0.1  # warning threshold for request errors
CRIT_ERR = 0.2  # critical threshold for request errors

# global variables
n_ok = 0
n_nxd = 0
n_err = 0
n_misc = 0

clients_ok:  dict[str, int] = {}  # client IP addresses
clients_nxd: dict[str, int] = {}  # client IP addresses
clients_err: dict[str, int] = {}  # client IP addresses
targets_ok:  dict[str, int] = {}  # target records
targets_nxd: dict[str, int] = {}  # target records
targets_err: dict[str, int] = {}  # target records
rcodes     : dict[str, int] = {}  # response codes
types      : dict[str, int] = {}  # query types


def main():
    ts = int(time.time())

    for line in sys.stdin:
        ts_new = int(time.time())
        if ts_new // SLICE > ts // SLICE:
            statistics(ts, ts_new)
            ts = ts_new
        process(line.strip())

    # print final statistics after CoreDNS terminated
    statistics(ts, int(time.time()) + 1)


def process(s: str):
    global n_ok, n_nxd, n_err, n_misc

    if s.count(" ") != 14:
        print(s)
        n_misc += 1
        return

    try:
        (_severity, client, _dummy, _id, type, _cls, target, _proto, _size, _do_bit, bufsize, rcode, _flags, _rsize, duration) = s.split(" ", 15)
        ip, _port = client.split(":", 1)
        type = type[1:]
        bufsize = bufsize[:-1]
        duration = duration[:-1]
    except:
        print(s)
        n_misc += 1
        return

    rcodes.setdefault(rcode, 0)
    rcodes[rcode] += 1
    types.setdefault(type, 0)
    types[type] += 1

    if rcode == "NOERROR":
        n_ok += 1
        clients_ok.setdefault(ip, 0)
        clients_ok[ip] += 1
        targets_ok.setdefault(target, 0)
        targets_ok[target] += 1

    elif rcode == "NXDOMAIN":
        n_nxd += 1
        clients_nxd.setdefault(ip, 0)
        clients_nxd[ip] += 1
        targets_nxd.setdefault(target, 0)
        targets_nxd[target] += 1

    else:
        print(s)
        n_err += 1
        clients_err.setdefault(ip, 0)
        clients_err[ip] += 1
        targets_err.setdefault(target, 0)
        targets_err[target] += 1


def statistics(t_start: int, t_end: int):
    global n_ok, n_nxd, n_err, n_misc

    total = n_ok + n_nxd + n_err
    if total == 0 or t_end <= t_start:
        return
    permin = (t_end - t_start) / 60

    cmk_perf = []
    cmk_long = []

    # output full statistics

    print("----------------------------------------------------------------------")
    print(f"CoreDNS request statistics for {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t_start))} - {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t_end))}:")
    print()
    print(f"Total requests: {total} ({total/permin:.2f} per minute)")
    print(f"NOERROR: {n_ok} ({n_ok/permin:.2f} per minute, {n_ok/total*100:.2f}%)")
    print(f"NXDOMAIN: {n_nxd} ({n_nxd/permin:.2f} per minute, {n_nxd/total*100:.2f}%)")
    print(f"Request errors: {n_err} ({n_err/permin:.2f} per minute, {n_err/total*100:.2f}%)")
    print(f"Other messages: {n_misc} ({n_misc/permin:.2f} per minute)")
    print()

    cmk_long.append(f"CoreDNS request statistics for {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t_start))} - {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t_end))}\\n")
    cmk_perf.append(("total", total/permin))
    cmk_perf.append(("noerror", n_ok/permin))
    if total < 20:
        cmk_perf.append(("nxdomain", n_nxd/permin))
        cmk_perf.append(("errors", n_err/permin))
    else:
        cmk_perf.append(("nxdomain", n_nxd/permin, total/permin*WARN_NXD, total/permin*CRIT_NXD))
        cmk_perf.append(("errors", n_err/permin, total/permin*WARN_ERR, total/permin*CRIT_ERR))
    cmk_perf.append(("other", n_misc/permin))

    cmk_desc = (
        f"Total requests: {total} ({total/permin:.2f} per minute), " +
        f"NOERROR: {n_ok} ({n_ok/permin:.2f} per minute, {n_ok/total*100:.2f}%), " +
        f"NXDOMAIN: {n_nxd} ({n_nxd/permin:.2f} per minute, {n_nxd/total*100:.2f}%), " +
        f"Request errors: {n_err} ({n_err/permin:.2f} per minute, {n_err/total*100:.2f}%), " +
        f"Other messages: {n_misc} ({n_misc/permin:.2f} per minute)"
    )

    if n_ok > 0:
        print("Top 10 clients with NOERROR:")
        print("\n".join(f"{ip}: {count} ({count/total*100:.2f}%)" for ip, count in top10(clients_ok)))
        print()
        cmk_long.append(f"Top 10 clients with NOERROR:\\n{'\\n'.join(f'{ip}: {count} ({count/total*100:.2f}%)' for ip, count in top10(clients_ok))}\\n")

    if n_nxd > 0:
        print("Top 10 clients with NXDOMAIN:")
        print("\n".join(f"{ip}: {count} ({count/total*100:.2f}%)" for ip, count in top10(clients_nxd)))
        print()
        cmk_long.append(f"Top 10 clients with NXDOMAIN:\\n{'\\n'.join(f'{ip}: {count} ({count/total*100:.2f}%)' for ip, count in top10(clients_nxd))}\\n")

    if n_err > 0:
        print("Top 10 clients with request errors:")
        print("\n".join(f"{ip}: {count} ({count/total*100:.2f}%)" for ip, count in top10(clients_err)))
        print()
        cmk_long.append(f"Top 10 clients with request errors:\\n{'\\n'.join(f'{ip}: {count} ({count/total*100:.2f}%)' for ip, count in top10(clients_err))}\\n")

    if n_ok > 0:
        print("Top 10 targets with NOERROR:")
        print("\n".join(f"{target}: {count} ({count/total*100:.2f}%)" for target, count in top10(targets_ok)))
        print()
        cmk_long.append(f"Top 10 targets with NOERROR:\\n{'\\n'.join(f'{target}: {count} ({count/total*100:.2f}%)' for target, count in top10(targets_ok))}\\n")

    if n_nxd > 0:
        print("Top 10 targets with NXDOMAIN:")
        print("\n".join(f"{target}: {count} ({count/total*100:.2f}%)" for target, count in top10(targets_nxd)))
        print()
        cmk_long.append(f"Top 10 targets with NXDOMAIN:\\n{'\\n'.join(f'{target}: {count} ({count/total*100:.2f}%)' for target, count in top10(targets_nxd))}\\n")

    if n_err > 0:
        print("Top 10 targets with request errors:")
        print("\n".join(f"{target}: {count} ({count/total*100:.2f}%)" for target, count in top10(targets_err)))
        print()
        cmk_long.append(f"Top 10 targets with request errors:\\n{'\\n'.join(f'{target}: {count} ({count/total*100:.2f}%)' for target, count in top10(targets_err))}\\n")

    print("Top 10 response codes:")
    print("\n".join(f"{rcode}: {count} ({count/total*100:.2f}%)" for rcode, count in top10(rcodes)))
    print()
    cmk_long.append(f"Top 10 response codes:\\n{'\\n'.join(f'{rcode}: {count} ({count/total*100:.2f}%)' for rcode, count in top10(rcodes))}\\n")

    print("Top 10 query types:")
    print("\n".join(f"{type}: {count} ({count/total*100:.2f}%)" for type, count in top10(types)))
    print("----------------------------------------------------------------------")
    cmk_long.append(f"Top 10 query types:\\n{'\\n'.join(f'{type}: {count} ({count/total*100:.2f}%)' for type, count in top10(types))}\\n")

    # emit checkmk local check
    localcheck = checkmk_localcheck("P", "CoreDNS log statistics", cmk_perf, cmk_desc, cmk_long)
    with open("/tmp/cmk_local_corelog.txt", "w", encoding="utf-8") as f:
        f.write(localcheck + "\n")

    # clear statistics
    n_ok = 0
    n_nxd = 0
    n_err = 0
    n_misc = 0
    clients_ok.clear()
    clients_nxd.clear()
    clients_err.clear()
    targets_ok.clear()
    targets_nxd.clear()
    targets_err.clear()
    types.clear()
    rcodes.clear()

def top10(d):
    return sorted(d.items(), key=lambda x: x[1], reverse=True)[:10]


def checkmk_localcheck(status, name, perfdata, details, longoutput):
    st = 0
    if len(perfdata) == 0:
        perfstr = "-"
    else:
        perfstr = ""
        for item in perfdata:
            if len(item) == 2:
                key, value = item
                perfstr += f"{key}={value}|"
            elif len(item) == 4:
                key, value, warn, crit = item
                perfstr += f"{key}={value};{warn};{crit}|"
                if st < 2 and value > crit:
                    st = 2
                elif st < 1 and value > warn:
                    st = 1
            else:
                return "3 UNKNOWN - Invalid perfdata format"
        perfstr = perfstr[:-1]
    if status is not None:
        st = status
    long = "\\n" + "\\n".join(longoutput) + "\\n" if len(longoutput) > 0 else ""
    return f"{st} \"{name}\" {perfstr} {details}{long}"


def initlocalcheck():
    with open("/tmp/cmk_local_corelog.txt", "w", encoding="utf-8") as f:
        f.write("0 \"CoreDNS log statistics\" - No data yet\\n")


if __name__ == "__main__":
    main()
