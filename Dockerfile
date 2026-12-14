# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Yusri in a container: an optional way to install, beside start.sh and start.bat (I2). Nothing else is required:
# the AI is the host's Ollama, a second container (compose profile "ai") or an AI server on the network (OLLAMA_URL).
# The family's data lives in the volume at /data and never in the image.

FROM python:3.12-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOUSEHOLD_DATA=/data HOUSEHOLD_PORT=8080
WORKDIR /app
COPY pyproject.toml README.md LICENSE NOTICE ./
COPY household ./household
COPY scripts ./scripts
RUN pip install . && useradd --create-home --uid 1000 yusri && mkdir -p /data && chown yusri:yusri /data
USER yusri
VOLUME /data
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/api/status', timeout=4)"
CMD ["python", "-m", "household"]

# CI runs the tests inside the same image: docker build --target test .
# Everyone else builds only the app above (compose.yaml says target: app), so installing never runs the tests.
FROM app AS test
USER root
COPY . .
RUN pip install ".[dev]"
USER yusri
RUN python -m pytest -q -p no:cacheprovider tests
