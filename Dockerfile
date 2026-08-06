# simple Dockerfile
FROM python:3.11-slim

WORKDIR /app

# system deps for psycopg2 build + curl for wait-for-it
RUN apt-get update && apt-get install -y build-essential libpq-dev curl bash && rm -rf /var/lib/apt/lists/*

# copy project
COPY . /app

# download wait-for-it helper
RUN curl -sSL https://raw.githubusercontent.com/vishnubob/wait-for-it/master/wait-for-it.sh -o /wait-for-it.sh && chmod +x /wait-for-it.sh

RUN pip install --upgrade pip
RUN pip install -r backend/requirements.txt

WORKDIR /app

EXPOSE 8000

# Wait for postgres then run alembic migrations then start uvicorn.
CMD ["/wait-for-it.sh", "db:5432", "--", "bash", "-lc", "cd backend && alembic upgrade head && uvicorn backend.main:app --host 0.0.0.0 --port 8000"]
