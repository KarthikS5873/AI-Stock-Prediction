FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ml.txt ./
RUN pip install --no-cache-dir -r ml.txt
COPY *.py alembic.ini ./
COPY certs ./certs
COPY routers ./routers
COPY migrations ./migrations
CMD ["uvicorn","main:app","--host","0.0.0.0"]
