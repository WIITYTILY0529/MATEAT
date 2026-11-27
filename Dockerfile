FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /app/data /app/uploads /app/logs /app/config
RUN chmod +x /app/entrypoint.sh

ENV PORT=3000
EXPOSE 3000
CMD ["./entrypoint.sh"]
