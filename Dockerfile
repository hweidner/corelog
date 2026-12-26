ARG alpine_version=latest
ARG corelog_version=unknown
ARG timestamp=unknown

FROM alpine:${alpine_version}
ARG corelog_version
ARG timestamp
LABEL org.opencontainers.image.title="CoreDNS Log Analyzer" \
      org.opencontainers.image.description="CoreDNS Log Analyzer (CoreLOG) runs CoreDNS and filters and analyzes its log output in a BSI compliant way." \
      org.opencontainers.image.version="${corelog_version}" \
      org.opencontainers.image.vendor="(c) 2026 Harald Weidner <hweidner@gmx.net>" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.source="https://github.com/hweidner/corelog.git" \
      org.opencontainers.image.created="${timestamp}" \
      org.opencontainers.image.documentation="https://github.com/hweidner/corelog/blob/main/README.md"

RUN apk update && apk upgrade && apk add coredns python3 procps-ng && rm -rf /var/cache/apk/* \
 && ln -s /etc/coredns/check_mk_agent /usr/bin/check_mk_agent
COPY conf/ /etc/coredns/

WORKDIR /etc/coredns
USER coredns:coredns
ENV CORELOG_VERSION=${corelog_version}
EXPOSE 53/udp 53/tcp 9153/tcp

ENTRYPOINT ["/etc/coredns/entrypoint.sh"]
