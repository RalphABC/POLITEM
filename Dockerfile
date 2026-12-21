FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY data/sample ./data/sample
RUN apt-get update && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 \
    && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir .
EXPOSE 8000
CMD ["uvicorn", "politem.main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "src"]
