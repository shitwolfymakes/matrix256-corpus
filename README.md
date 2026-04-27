# matrix256-corpus

Open-content optical disc ISOs bundled as a Docker image, for **Tier 2 conformance testing** of [`matrix256v1`](https://github.com/shitwolfymakes/matrix256) implementations.

The two ISOs (Big Buck Bunny on Blu-ray, Sintel on DVD-Video) together approach ~13 GB. Pulling them once into an OCI image, then caching the layers in a registry, lets every CI run for every language implementation skip a 13 GB download from blender.org and instead pull the bytes from a fast registry mirror.

The image is **data-only**: it carries the verified ISOs at known paths and nothing else. Consumers loop-mount the ISOs in their own test environment.

## Where this fits

The matrix256v1 conformance architecture has three tiers:

- **Tier 1 — synthetic fixtures.** Constructed locally at test time. Defined in [`CONFORMANCE_FIXTURES.md`](https://github.com/shitwolfymakes/matrix256/blob/main/CONFORMANCE_FIXTURES.md). No external data.
- **Tier 2 — open-content discs.** This image. Sintel + Big Buck Bunny, redistributable under CC-BY 3.0, fingerprints recorded in [`CORPUS.md`](https://github.com/shitwolfymakes/matrix256/blob/main/CORPUS.md) entries 1 and 2.
- **Tier 3 — full corpus.** Commercial pressings the implementer owns. Local-only.

This image satisfies Tier 2 only.

## Image contents

Pulled from `ghcr.io/shitwolfymakes/matrix256-corpus`:

```
/corpus/
  big_buck_bunny.iso       # Blu-ray ISO
  sintel.iso               # DVD-Video ISO
  corpus.lock.json         # manifest with attribution, source URL, raw SHA-256, expected matrix256v1 digest
```

Tags:

- `latest` — most recent build of `main`
- `sha-<short>` — pinned to a specific commit
- `vN.N.N` — published release (when tagged)

For reproducibility, **pin a specific tag** (`sha-...` or `v...`) in CI rather than `latest`.

## Consuming the image

In a GitHub Actions workflow:

```yaml
- name: Fetch matrix256 Tier 2 corpus
  run: |
    docker pull ghcr.io/shitwolfymakes/matrix256-corpus:latest
    id=$(docker create ghcr.io/shitwolfymakes/matrix256-corpus:latest)
    mkdir -p corpus
    docker cp "$id:/corpus/." ./corpus/
    docker rm "$id"

- name: Mount ISOs
  run: |
    sudo mkdir -p /mnt/sintel /mnt/bbb
    sudo mount -o loop,ro ./corpus/sintel.iso /mnt/sintel
    sudo mount -o loop,ro ./corpus/big_buck_bunny.iso /mnt/bbb

- name: Run matrix256 conformance
  run: |
    your-impl /mnt/sintel        # must produce ee3ac7007f0854a3...
    your-impl /mnt/bbb           # must produce 652e8189d14d260e...
```

The full per-ISO expected digest is in `/corpus/corpus.lock.json` inside the image.

## Source of truth

[`corpus.lock.json`](corpus.lock.json) is the manifest. Each entry pins:

- the durable download URL (Blender or Internet Archive mirror)
- the raw-byte SHA-256 of the ISO (verified at build time)
- the expected matrix256v1 digest (verified by consumers and by [`verify_corpus.py`](verify_corpus.py) locally)
- license and attribution per CC-BY 3.0

The Dockerfile reads from `corpus.lock.json` so values are never duplicated. To upgrade an ISO (e.g., if Blender re-releases), update the lock file; the next build picks it up.

## Local build and verification

```sh
# Build the image (downloads ~13 GB the first time; cached after).
docker build -t matrix256-corpus:dev .

# Verify the built image's ISOs produce the expected matrix256v1 digests.
# Requires root (loop mount) and the matrix256-py reference implementation
# either pip-installed or checked out at ../matrix256-py/.
sudo python3 verify_corpus.py --image matrix256-corpus:dev
```

`verify_corpus.py` is a development tool, not part of the published image. It's how you sanity-check that a freshly built image still reproduces the corpus digests before pushing a tag.

## Attribution

Both ISOs are licensed under [CC-BY 3.0](https://creativecommons.org/licenses/by/3.0/) by the Blender Foundation:

- **Big Buck Bunny** — © copyright 2008, Blender Foundation / [www.bigbuckbunny.org](https://peach.blender.org/)
- **Sintel** — © copyright Blender Foundation / [www.sintel.org](https://durian.blender.org/)

Per-ISO attribution is also embedded in `corpus.lock.json` and persists into the published image.

## License

The contents of this repository (Dockerfile, lock file, scripts, documentation) are released under the same license as the matrix256 spec. The bundled ISOs retain their original CC-BY 3.0 license; redistribution must preserve attribution.
