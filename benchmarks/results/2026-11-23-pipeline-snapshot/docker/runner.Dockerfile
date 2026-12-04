FROM python:3.10-slim
RUN pip install --no-cache-dir pytest==8.3.5
COPY runner.py /opt/bugtrace/runner.py
WORKDIR /tmp
ENV PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
ENTRYPOINT ["python", "/opt/bugtrace/runner.py"]
