FROM node:24-alpine AS screen-review
WORKDIR /build
COPY mateat/assets/ mateat/assets/
COPY screen-review/ screen-review/
ARG REVIEW_REVISION=local
RUN REVIEW_REVISION=$REVIEW_REVISION node screen-review/build.cjs

FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=screen-review /build/mateat/assets/screen-review.html mateat/assets/screen-review.html
RUN mkdir -p /app/data /app/uploads /app/logs /app/config

ENV PORT=3000
EXPOSE 3000
CMD ["python", "app.py"]
