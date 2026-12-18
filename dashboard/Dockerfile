FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir streamlit==1.56.0
COPY chat.py app.py reporting.py test_reporting.py ./
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--browser.gatherUsageStats=false", "--server.fileWatcherType=none"]
