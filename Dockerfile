FROM python:3.15.3
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "-m", "flask", "--app", "flask_dependencies_practice:create_app('development')", "run", "--host=0.0.0.0", "--port=5000"]
