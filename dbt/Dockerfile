FROM python:3.12-slim
RUN pip install --no-cache-dir "dbt-core>=1.11.10,<1.12" "dbt-postgres==1.10.0" && pip check
WORKDIR /project
COPY --chown=10001:10001 . .
RUN chown 10001:10001 /project
ENV HOME=/tmp DBT_PROFILES_DIR=/project DBT_SEND_ANONYMOUS_USAGE_STATS=false
USER 10001:10001
ENTRYPOINT ["dbt"]
