FROM python:3.12-slim
WORKDIR /app
COPY --chmod=755 autoagent /app/autoagent
COPY --chmod=755 examples /app/examples
RUN --mount=type=secret,id=build_ca,mode=0444 \
    if [ -r /run/secrets/build_ca ]; then \
        printf '%s\n' 'Acquire::https::CaInfo "/run/secrets/build_ca";' > /etc/apt/apt.conf.d/99-build-ca; \
    fi \
    && sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get -o APT::Update::Error-Mode=any update \
    && apt-get install -y --only-upgrade --no-install-recommends libssl3t64 libzstd1 openssl openssl-provider-legacy \
    && rm -rf /var/lib/apt/lists/* /etc/apt/apt.conf.d/99-build-ca
RUN python3 -m pip uninstall --yes pip \
    && rm -rf /usr/local/lib/python3.12/ensurepip \
    && mkdir /data && chown 10001:10001 /data
USER 10001:10001
ENTRYPOINT ["python3", "-B", "-m", "autoagent", "--db", "/data/architect.db"]
CMD ["--help"]
