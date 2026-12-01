"""Resolve one immutable upstream image and decide whether to rebuild it."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

BASE_KEY = "io.github.jellyfin-whisper.base-digest"
RECIPE_KEY = "io.github.jellyfin-whisper.recipe"


def inspect(reference, raw=False):
    args = ["docker", "buildx", "imagetools", "inspect", reference]
    args += ["--raw"] if raw else ["--format", "{{json .Manifest}}"]
    result = subprocess.run(args, check=True, text=True, capture_output=True, timeout=120)
    return json.loads(result.stdout)


def resolve_digest(manifest):
    digest = manifest.get("digest", "")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Upstream response has no valid SHA-256 image digest")
    platforms = {
        (item.get("platform", {}).get("os"), item.get("platform", {}).get("architecture"))
        for item in manifest.get("manifests", [])
    }
    if not {("linux", "amd64"), ("linux", "arm64")} <= platforms:
        raise ValueError("Upstream image must contain both linux/amd64 and linux/arm64")
    return digest


def needs_build(event, digest, recipe, published):
    annotations = (published or {}).get("annotations", {})
    return (
        event != "schedule"
        or annotations.get(BASE_KEY) != digest
        or annotations.get(RECIPE_KEY) != recipe
    )


def main():
    repository = os.environ["GITHUB_REPOSITORY"].lower()
    event = os.environ["GITHUB_EVENT_NAME"]
    image = f"ghcr.io/{repository}"
    # Upstream errors deliberately fail the job. Never mistake them for no update.
    digest = resolve_digest(inspect("docker.io/jellyfin/jellyfin:latest"))
    recipe_hash = hashlib.sha256()
    for name in ("Dockerfile", "whisper-version"):
        recipe_hash.update(name.encode() + b"\0" + Path(name).read_bytes() + b"\0")
    recipe = recipe_hash.hexdigest()
    version = Path("whisper-version").read_text().strip()
    if not re.fullmatch(r"v\d+\.\d+\.\d+", version):
        raise ValueError("whisper-version must contain a release tag such as v1.9.6")
    published = None
    if event == "schedule":
        try:
            published = inspect(f"{image}:latest", raw=True)
        except (subprocess.SubprocessError, ValueError):
            # A missing package, registry outage, or unreadable metadata causes a
            # rebuild, never a false 'up to date'. A failed publish will retry later.
            print("Published metadata unavailable; attempting a rebuild.")
    build = needs_build(event, digest, recipe, published)
    outputs = {
        "build": str(build).lower(),
        "image": image,
        "base": f"docker.io/jellyfin/jellyfin@{digest}",
        "digest": digest,
        "recipe": recipe,
        "whisper": version,
    }
    with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
        for key, value in outputs.items():
            stream.write(f"{key}={value}\n")
    print(json.dumps(outputs, indent=2))


if __name__ == "__main__":
    main()
