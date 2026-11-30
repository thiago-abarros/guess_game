FROM python:3.12.16-slim-bookworm AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
COPY docker/backend/constraints.txt .
RUN pip install --no-cache-dir -c constraints.txt -r requirements.txt gunicorn
COPY guess/ guess/
COPY repository/ repository/
COPY run.py docker/backend/gunicorn.conf.py ./
USER 10001:10001
EXPOSE 5000
CMD ["gunicorn", "-c", "gunicorn.conf.py", "run:app"]

FROM python:3.12.16-slim-bookworm AS tests
WORKDIR /app
ENV PYTHONPATH=/app
COPY requirements.txt .
COPY docker/backend/constraints.txt .
RUN pip install --no-cache-dir -c constraints.txt -r requirements.txt pytest==8.3.5
COPY guess/ guess/
COPY repository/ repository/
COPY tests/ tests/
CMD ["pytest", "-q", "tests"]
