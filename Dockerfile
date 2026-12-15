# Fully qualified, so engines without short-name resolution (Podman) build it as Docker does.
# The tool's own base image (W_NucleiSegmentation-Stardist5d v1.2.2: python:3.7-bullseye, as StarDist 0.9.1
# with TensorFlow 1.15 needs Python 3.7), pinned by digest.
FROM docker.io/library/python:3.7-bullseye@sha256:f36f6fe9ddb2622aab9803944cbe7e2bc50be75d624a081f7895e60e7c6b7f0a

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DEFAULT_TIMEOUT=120
# Debian packages from the snapshot the base image was built from (its sources.list names it): bullseye's
# mirrors are past their end of support, and the snapshot keeps apt reproducible
RUN sed -i -e 's|^deb |# deb |' -e 's|^# deb http://snapshot|deb http://snapshot|' /etc/apt/sources.list \
    && apt-get -o Acquire::Check-Valid-Until=false update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

# >>> tool layer: install the wrapped workflow, pinned (filled in per workflow)
# As the source's Dockerfile: GEOS for Shapely, the Cytomine client v2.7.3 and BIAFLOWS utilities v0.9.2
# (git tags), imageio, TensorFlow 1.15, Keras 2.1.6, h5py 2.10.0, protobuf 3.20, StarDist 0.9.1 (tf1) and
# tifffile[all]; every package at the version of the original image (requirements-tool.txt, its pip
# freeze, installed as is). The utilities' metric binaries are not installed: metrics are not computed (-nmc).
RUN apt-get -o Acquire::Check-Valid-Until=false update && apt-get install -y --no-install-recommends libgeos-dev \
    && rm -rf /var/lib/apt/lists/*
COPY requirements-tool.txt /app/biaflows/requirements-tool.txt
RUN pip install --no-deps -r /app/biaflows/requirements-tool.txt \
    && pip install --no-deps \
        "Cytomine-Python-Client @ git+https://github.com/cytomine-uliege/Cytomine-python-client.git@v2.7.3" \
        "BIAflows-Utilities @ git+https://github.com/Neubias-WG5/biaflows-utilities.git@v0.9.2"
# The pre-trained StarDist models of the source (2D_versatile_fluo, 2D_versatile_he), where run.py loads them
COPY models/ /models/
RUN chmod -R a+rX /models && chmod 444 /models/*/*
# The BIAFLOWS wrapper, unchanged
COPY biaflows/run.py /app/biaflows/run.py
# <<< tool layer

# --- bilayers layer: spec parsing, OME-Zarr conversion, RO-Crate ---
# The tool's Python is 3.7, so bilayers_auto gets its own Python 3.12 environment (uv, pinned; no uv
# release installs with pip on Python 3.7, so its binary comes from its official image).
COPY --from=ghcr.io/astral-sh/uv:0.9.30@sha256:538e0b39736e7feae937a65983e49d2ab75e1559d35041f9878b7b7e51de91e4 /uv /usr/local/bin/uv
ENV UV_PYTHON_INSTALL_DIR=/opt/uv-python
RUN uv venv /opt/bilayers --python 3.12 \
    && uv pip install --no-cache --python /opt/bilayers/bin/python "bilayers-auto-container @ git+https://github.com/NL-BioImaging/bilayers-auto-container.git@v0.2.1" \
    && chmod -R a+rX /opt/bilayers /opt/uv-python

LABEL org.opencontainers.image.title="bilayers_StarDist5D" \
      org.opencontainers.image.description="bilayers workflow container for StarDist 5D (W_NucleiSegmentation-Stardist5d v1.2.2), generated using bilayers-auto-container (https://github.com/NL-BioImaging/bilayers-auto-container)" \
      org.opencontainers.image.source="https://github.com/Cellular-Imaging-Amsterdam-UMC/bilayers_StarDist5D" \
      org.opencontainers.image.licenses="Apache-2.0 AND BSD-3-Clause"

# folder (in the build context) holding this workflow's config.yaml
ARG WORKFLOW_DIR=.
COPY ${WORKFLOW_DIR}/config.yaml wrapper.py /app/
RUN mkdir -p /data/in /data/out
WORKDIR /app
ENTRYPOINT ["/opt/bilayers/bin/python", "/app/wrapper.py"]
