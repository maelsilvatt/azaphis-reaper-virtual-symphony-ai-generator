FROM python:3.12-slim-bookworm

# PYTHONDONTWRITEBYTECODE: Prevents Python from writing .pyc files to disk, saving space.
# PYTHONUNBUFFERED: Ensures logs are flushed immediately to stdout/stderr, critical for real-time monitoring.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PYTHONPATH=/app

WORKDIR /app

# Install system-level dependencies for media processing (ffmpeg for yt-dlp) and general utilities.
# The APT cache is cleared immediately to prevent bloating the container layer.
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Pre-create the Playwright path so ownership can be assigned before downloading binaries.
RUN mkdir -p /ms-playwright

# Copy only requirements first. This leverages Docker's layer caching mechanism,
# preventing full re-installations of pip packages if only application code changes.
COPY requirements.txt .

# Install Python packages, Chromium, and Chromium's OS-level dependencies.
# Chaining these commands ensures temporary installation files and APT lists are removed in the same layer.
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    playwright install chromium && \
    playwright install-deps chromium && \
    rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces strictly run containers as a non-root user (UID 1000).
# Creating a dedicated user prevents privilege escalation and replaces the need for open 777 permissions.
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app /ms-playwright

# Enforce least privilege by switching to the newly created non-root user.
USER appuser

# Transfer source code into the container, explicitly applying the non-root ownership.
COPY --chown=appuser:appuser . .

# Hugging Face Spaces listens on port 7860 for internal routing and health checks.
EXPOSE 7860

CMD ["python", "src/main.py"]