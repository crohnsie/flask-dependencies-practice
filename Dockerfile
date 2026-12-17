FROM python:3.15.3

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["sh", "-c", "exec gunicorn --bind \"0.0.0.0:${PORT:-8000}\" 'flask_dependencies_practice:create_app()'"]