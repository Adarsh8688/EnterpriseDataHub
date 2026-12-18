FROM python:3.12-slim AS runtime
WORKDIR /app
COPY pyproject.toml .
COPY src src
RUN pip install --no-cache-dir ".[quality]"
COPY database/migrations database/migrations
COPY alembic.ini .
USER 10001:10001
CMD ["uvicorn", "enterprise_datahub.api:app", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime AS analyst
USER root
RUN pip install --no-cache-dir ".[ai]" && pip check
USER 10001:10001
CMD ["uvicorn", "enterprise_datahub.analyst:app", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime AS tests
USER root
RUN pip install --no-cache-dir ".[test,quality,ai]"
COPY tests tests
USER 10001:10001
CMD ["pytest", "-q", "-o", "cache_dir=/tmp/pytest-cache"]
