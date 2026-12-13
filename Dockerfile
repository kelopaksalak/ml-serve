FROM python:3.14-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["sh", "-c", "flask --app run:app db upgrade && exec gunicorn --bind 0.0.0.0:5000 --threads 100 run:app"]
