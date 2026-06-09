# Uses the official PyTorch image with NVIDIA CUDA runtime support
FROM pytorch/pytorch:2.2.1-cuda12.1-cudnn8-runtime

# --- Environment Configuration ---
# PYTHONDONTWRITEBYTECODE: Prevents Python from writing ephemeral .pyc files to disk.
# PYTHONUNBUFFERED: Ensures Python stdout/stderr streams directly to the Docker daemon without buffering, essential for real-time observability.
# MKL_THREADING_LAYER: Prevents mathematical threading collisions and segmentation faults between PyTorch and underlying C libraries.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MKL_THREADING_LAYER=GNU

# --- System Dependencies ---
# Install FFmpeg (strictly required for audio decoding/encoding by Demucs and Librosa).
# We clean the apt cache immediately in the same layer to minimize the final image footprint.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Establish the working directory for the application payload
WORKDIR /app

# --- Python Dependencies ---
# Copies the requirements.txt first to leverage Docker's layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- Application Payload ---
# Copy the remaining worker node source code into the container image
COPY . .

# Execute the background polling loop
CMD ["python", "worker.py"]