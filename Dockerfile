FROM python:3.11-slim

WORKDIR /app

COPY . /app

RUN python -m compileall -q src

CMD ["python", "-m", "src.main"]
