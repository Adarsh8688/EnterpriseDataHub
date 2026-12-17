FROM apache/airflow:3.4.1-python3.12
USER airflow
COPY --chown=airflow:root pyproject.toml /opt/airflow/edh-src/
COPY --chown=airflow:root src /opt/airflow/edh-src/src
RUN python -m venv /opt/airflow/edh-venv \
 && /opt/airflow/edh-venv/bin/python -I -m pip install --no-cache-dir "/opt/airflow/edh-src[quality]" \
 && /opt/airflow/edh-venv/bin/python -I -c "from enterprise_datahub import crm, sales_csv, inventory"

RUN python -m venv /opt/airflow/dbt-venv \
 && /opt/airflow/dbt-venv/bin/python -I -m pip install --no-cache-dir "dbt-core==1.11.17" "dbt-postgres==1.10.0" \
 && /opt/airflow/dbt-venv/bin/python -I -m pip check
COPY --chown=airflow:root airflow/dbt_runner.py /opt/airflow/dbt_runner.py
