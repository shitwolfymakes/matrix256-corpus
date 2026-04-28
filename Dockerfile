# syntax=docker/dockerfile:1.7
#
# matrix256-corpus: open-content optical disc ISOs for Tier 2 conformance.
#
# Two stages:
#   1. fetch  — downloads each ISO listed in corpus.lock.json and verifies its
#               raw-byte SHA-256 against the lock-file value. Any mismatch
#               aborts the build.
#   2. final  — minimal debian:bookworm-slim with the verified ISOs at
#               /corpus/<name>.iso and the lock file at /corpus/corpus.lock.json.
#               The image is data-only; consumers loop-mount the ISOs themselves.
#
# Build:
#   docker build -t ghcr.io/shitwolfymakes/matrix256-corpus:latest .
#
# Consume in CI:
#   docker pull ghcr.io/shitwolfymakes/matrix256-corpus:latest
#   id=$(docker create ghcr.io/shitwolfymakes/matrix256-corpus:latest)
#   docker cp "$id:/corpus" ./corpus
#   docker rm "$id"
#   sudo mount -o loop,ro ./corpus/sintel.iso /mnt/sintel

FROM debian:bookworm-slim AS fetch

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        jq \
        wget && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /corpus

COPY corpus.lock.json /corpus/corpus.lock.json

# Fetch each ISO and verify its SHA-256 in one shot. The shell loop reads
# corpus.lock.json with jq so all source-of-truth values live in the lock
# file, not duplicated into the Dockerfile.
RUN set -eu; \
    jq -c '.isos[]' /corpus/corpus.lock.json | while IFS= read -r iso; do \
        name=$(printf '%s' "$iso" | jq -r '.name'); \
        url=$(printf '%s' "$iso"  | jq -r '.url'); \
        sha=$(printf '%s' "$iso"  | jq -r '.sha256'); \
        case "$url" in TODO*) \
            printf 'error: corpus.lock.json url for %s is unset (TODO).\n' "$name" >&2; \
            exit 2;; esac; \
        case "$sha" in TODO*) \
            printf 'error: corpus.lock.json sha256 for %s is unset (TODO).\n' "$name" >&2; \
            exit 2;; esac; \
        printf '\nfetching %s -> /corpus/%s.iso\n' "$url" "$name"; \
        wget --progress=dot:giga --tries=3 -O "/corpus/${name}.iso" "$url"; \
        printf '%s  /corpus/%s.iso\n' "$sha" "$name" | sha256sum -c -; \
    done


FROM debian:bookworm-slim

LABEL org.opencontainers.image.title="matrix256-corpus" \
      org.opencontainers.image.description="Open-content optical disc ISOs (Big Buck Bunny, Sintel) bundled for matrix256v1 Tier 2 conformance testing. CC-BY 3.0 Blender Foundation; see /corpus/corpus.lock.json for per-ISO attribution." \
      org.opencontainers.image.source="https://github.com/shitwolfymakes/matrix256-corpus" \
      org.opencontainers.image.licenses="CC-BY-3.0" \
      org.opencontainers.image.vendor="shitwolfymakes"

# One layer per artifact so each blob is independently
# uploaded, cached, and pulled. A future re-rip of one ISO won't invalidate
# the other's layer, and registry upload timeouts can't be triggered by a
# single oversized 12 GB blob.
COPY --from=fetch /corpus/corpus.lock.json /corpus/corpus.lock.json
COPY --from=fetch /corpus/big_buck_bunny.iso /corpus/big_buck_bunny.iso
COPY --from=fetch /corpus/sintel.iso /corpus/sintel.iso

CMD ["/bin/sh", "-c", "ls -lh /corpus && cat /corpus/corpus.lock.json"]
