# corelog - BSI IT-Grundschutz compliant CoreDNS logging

## Introduction

The IT-Grundschutz of the German
[Federal Office for Information Security](https://www.bsi.bund.de/EN/)
(Bundesamt für Sicherheit in der Informationstechnik)
is a methodology and catalog of security requirements covering
technical, organizational, infrastructural and personal aspects
in compliance with ISO/IEC 27001.
Applying IT-Grundschutz is mandatory for all institutions of the German
government.

Regarding DNS servers, IT Grundschutz control APP.3.6.A7 requires that
the following informations are logged:

  * number of DNS queries
  * number of errors in DNS queries
  * EDNS errors
  * errors regarging expiration of zone data, and
  * failed zone transfers

In larger environments, it is often not desireable to fully log each DNS query
as these logs can grow very big and offer no substantial informations.

The [CoreDNS](https://coredns.io/) DNS server, on the other hand,
has only very limit configuration options for logging. The "log"
plugin can just turn on or off the classes

  * success (any successful response)
  * denial (requests for non-existant records or types)
  * error (any error while answering the query)

## What corelog does

corelog is a Docker image that runs CoreDNS and handles logging with
respect of the IT-Grundschutz requirements. The log lines of CoreDNS are
filtered by the script `corelog.py`:

* any error is reported directly to the log output stream
* successful and denied queries are collected, and a statistics
  is printed every 5 minutes.

The statistics includes the number of successful and denied queries, the number
of errors, and a top 5 list of clients and target records both for successful
and denied queries.

## How to run corelog

Build the container image:

    $ docker build -t corelog .

Run corelog using the default (builtin) Corefile:

    $ docker run --rm -d --restart=unless-stopped --name corelog \
        -p 53:53/tcp -p 53:53/udp \
        corelog

Run corelog using a custom Corefile:

    $ docker run --rm -d --restart=unless-stopped --name corelog \
        -p 53:53/tcp -p 53:53/udp \
        -v /path/to/Corefile:/etc/coredns/Corefie:ro \
        corelog

Watch the logs:

    $ docker logs corelog -f

Alternatively, use the Makefile, e.g. `make build` for building the container
and `make run` to execute it in foreground.

## How corelog works

When running the container, CodeDNS is started, using the Corefile in
`/etc/coredns/Corefile`. A custom Corefile can be provided as a Docker
volume mount. If none is mounted, a default Corefile is used which forwards
all queries to the nameservers listed in `/etc/resolv.conf` and logs all
queries and errors.

The output of CoreDNS is forwarded through a named pipe to the
`corelog.py` Python script. The script reads every CoreDNS log entry
line by line, prints error messages directly to the standard output
and collects statistic informations of regular queries within a time
frame of five minutes. Each time the time frame is exceeded, the
statistics is printed and all counters are reset.

If the container is terminated, the termination signal is forwarded
to CoreDNS only, so that `corelog.py` has the chance to log its final
statistics before terminating.

## Bonus: Checkmk monitoring of CoreDNS statistics

When the container image is run with Docker (or Podman) and the
Docker host is monitored by the [Checkmk](https://checkmk.com/)
monitoring system and its
[Docker monitoring plugin](https://docs.checkmk.com/latest/en/monitoring_docker.html),
a corelog statistics will be available within the check items of
the container.

This is done by providing a minimal `/usr/bin/check_mk_agent` script that
submits the statistics to Checkmk. The Checkmk Docker plugin executes the
Checkmk agent within the container if it exists under this path.

## License

This work is licensed under the MIT license.
See the [LICENSE.txt](LICENSE.txt) file for the full text of the license.
