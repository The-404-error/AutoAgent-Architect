FROM python:3.12-slim
WORKDIR /app
COPY --chmod=755 autoagent /app/autoagent
COPY --chmod=755 examples /app/examples
RUN python3 -m pip uninstall --yes pip \
    && rm -rf /usr/local/lib/python3.12/ensurepip \
    && mkdir /data && chown 10001:10001 /data
USER 10001:10001
ENTRYPOINT ["python3", "-B", "-m", "autoagent", "--db", "/data/architect.db"]
CMD ["--help"]
