# Invented: the intake assistant's image, as step 1.1 renders it. The digest is invented; a real one is copied from
# the registry when the base is chosen.
FROM python:3.12-slim@sha256:4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f AS build
COPY requirements.lock .
RUN python -m pip install --require-hashes --no-cache-dir --target /deps -r requirements.lock
FROM python:3.12-slim@sha256:4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f4f
RUN useradd --uid 10001 --no-create-home intake
COPY --from=build /deps /deps
COPY app/ /app/
ENV PYTHONPATH=/deps
USER 10001
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
