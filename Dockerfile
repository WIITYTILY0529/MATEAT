FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /app/data /app/uploads /app/logs /app/config
RUN chmod +x /app/entrypoint.sh

ENV PORT=3000
EXPOSE 3000
# Run the entrypoint inside the build environment: the school runner does not
# permit nested OCI runtime /proc mounts. No credentials or model calls needed.
RUN python tests/container_smoke.py
CMD ["./entrypoint.sh"]
