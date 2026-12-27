FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY ["app/", "/app/app/"]
COPY ["scripts/", "/app/scripts/"]
COPY ["static/", "/app/static/"]
COPY ["templates/", "/app/templates/"]
COPY ["connectiq/", "/app/connectiq/"]

EXPOSE 8008

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8008"]
