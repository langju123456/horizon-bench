# horizon-bench as a container: the environments, judges and scripted references, with no API key inside.
# Build:  docker build -t horizon-bench .
# Check:  docker run --rm horizon-bench                       (four-layer check of the rental family)
#         docker run --rm horizon-bench hb check-env --family reactor --seeds 3
# Model runs read the key from the environment at run time, never from the image:
#         docker run --rm -e DEEPSEEK_API_KEY horizon-bench hb run --family rental --policy llm ...
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install -e . && useradd --create-home bench && mkdir -p /app/runs && chown bench /app/runs
COPY profiles ./profiles
COPY scripts ./scripts

USER bench
CMD ["hb", "check-env", "--family", "rental", "--seeds", "3"]
