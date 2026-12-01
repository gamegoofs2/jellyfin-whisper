# Jellyfin Whisper Docker image

An unofficial community Docker image that extends `jellyfin/jellyfin` with
the CPU version of [whisper.cpp](https://github.com/ggml-org/whisper.cpp).
It provides the local executable needed by the independent
[Jellyfin Whisper plugin](https://github.com/electrovir/jellyfin-whisper).

The plugin and speech model are installed separately. This repository does
not fork or bundle the plugin, and is not affiliated with the Jellyfin,
whisper.cpp, or Jellyfin Whisper plugin maintainers.

## What gets published

The workflow publishes to `ghcr.io/<github-owner>/<repository>:latest`.
For a repository named `jellyfin-whisper`, that is:

```text
ghcr.io/<github-owner>/jellyfin-whisper:latest
```

The image supports Linux `amd64` and `arm64`. Each architecture is built
and checked on a native GitHub-hosted runner. Whisper uses the CPU; existing
Jellyfin video hardware acceleration settings can still be passed through.

The official Jellyfin entrypoint, configuration paths, ports, and health
check are inherited. The added executable is `/usr/local/bin/whisper-cli`.
Compiler packages are kept in a separate build stage.

## Publish your own copy

Use a **public** GitHub repository with `main` as its default branch. From
this folder, with Git and the GitHub CLI installed and authenticated:

```bash
git init -b main
git add .
git commit -m "Add Jellyfin Whisper image and automated upstream rebuilds"
gh repo create jellyfin-whisper --public --source=. --remote=origin --push
```

If needed, authenticate using `gh auth login` first. Alternatively, create
an empty public repository in the GitHub web interface and follow its
instructions for pushing this folder. Include the `.github` directory.
The first push starts the build. No personal access token needs to be
stored as a repository secret: publishing uses the workflow's temporary
`GITHUB_TOKEN` with `packages: write` permission.

Once the first build succeeds, open your GitHub profile's **Packages**,
select the container package, and use **Package settings → Change visibility
→ Public**. New container packages default to private even when their
repository is public. Public visibility lets other users pull anonymously.
If organization policy restricts Actions or package creation, an organization
administrator must allow this workflow and its package publication.

## Automatic Jellyfin updates

Every hour at minute 23 UTC, the workflow reads the multi-platform digest
of `docker.io/jellyfin/jellyfin:latest`. It compares that digest and the
Dockerfile recipe hash with annotations in the last published image index.
These checks read registry metadata without pulling the full image.

When the upstream digest changes:

1. Both Dockerfile stages use the same immutable upstream digest. A moving
   `latest` tag cannot cause the stages to use different Jellyfin versions.
2. Native amd64 and arm64 jobs build OCI-format candidates and check FFmpeg.
3. Candidates are pushed with distinct run and architecture tags. The jobs
   pull them by their published digests, check Whisper, and start Jellyfin
   to verify its HTTP health endpoint.
4. Only after both jobs succeed does the publish job assemble the public
   multi-platform `latest` tag and a unique rollback tag.

The last successful published index is the update record. A failed build
does not mark an upstream update as completed, so the next hourly run retries.
An unavailable upstream registry fails the check instead of reporting that
the image is current. An unreadable published image triggers a rebuild.

Changes to build files on `main` and the manual **Run workflow** button
also cause builds. Pull requests build and check both architectures without
logging in to the registry or publishing. Manual publishing is restricted
to the default branch. Publish runs are serialized.

Whisper is deliberately pinned in `whisper-version`; updating Jellyfin
does not silently change the speech engine. Change that file to a release
tag and push to rebuild with another Whisper release. The Dockerfile's
default version is for standalone local builds; keep it aligned when updating.

GitHub schedules are best effort and can be delayed. In public repositories,
GitHub disables scheduled workflows after 60 days without repository activity.
Check the Actions page periodically and re-enable the workflow if necessary.
This workflow does not add artificial keepalive commits.

Publishing an updated image does not restart existing Jellyfin containers.
Pull and recreate your container when you are ready to use the update.

## Configure Jellyfin and the plugin

Start with **copies of a few media files in a test library**. The plugin's
documented behavior is to process libraries automatically on startup and
library changes, and add filtered tracks to MKV files. It needs write access
to the media and space for temporary files and additional audio tracks.
The plugin documents a `.no-whisper-filter` marker for excluded folders.

For your existing Jellyfin Compose service, keep all current configuration,
media, device, and network mappings. Change the image to the GHCR image and
add this model mount:

```yaml
volumes:
  - ./models:/models:ro
```

An independent example service is in `compose.example.yml`. Set its image
through `.env`:

```dotenv
JELLYFIN_IMAGE=ghcr.io/YOUR-LOWERCASE-OWNER/jellyfin-whisper:latest
```

Download a model on the Docker host, for example:

```bash
mkdir -p models
curl -fL --retry 3 \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-medium.bin \
  -o models/ggml-medium.bin
```

The medium model is roughly 1.5 GB. Transcription speed and memory usage
depend on the model and CPU. This image does not download models at startup.
Ensure the Jellyfin container user can read the mounted model.

Follow the [plugin's installation and compatibility instructions](https://github.com/electrovir/jellyfin-whisper).
With the official image's default data path, the plugin folder is
`/config/plugins/Whisper/` inside the container, backed by your persistent
`/config` volume. Restart Jellyfin after installing the plugin.

Configure the plugin with these **container** paths:

| Setting | Value |
| --- | --- |
| Whisper binary | `/usr/local/bin/whisper-cli` |
| Whisper model | `/models/ggml-medium.bin` |
| FFmpeg binary | `/usr/lib/jellyfin-ffmpeg/ffmpeg` |

The plugin can preserve original audio alongside filtered tracks. This is
not an access-control mechanism preventing users from choosing original audio.
Transcription and word timing can miss profanity; review representative
results before relying on the filtered track. New Jellyfin versions may
require plugin updates even if this container builds successfully.

## Updating and rollback

For the example Compose service:

```bash
docker compose pull jellyfin
docker compose up -d jellyfin
```

Each successful build reports a rollback tag such as
`build-123456789-1` in its Actions summary. Set your image to that tag to
choose an earlier container build. Jellyfin can migrate its configuration
database during upgrades, so keep a matching backup of `/config` before
upgrading; selecting an earlier container alone may not undo that migration.

## Local development

Build for the Docker host's architecture:

```bash
docker build --pull \
  --build-arg WHISPER_VERSION="$(cat whisper-version)" \
  -t jellyfin-whisper:local .
```

Test the update decision logic without Docker or network access:

```bash
python3 -m unittest discover -s tests -v
```

The repository preparation checks cover update decisions and workflow syntax.
The full image builds and runtime checks run in GitHub Actions after publishing
the repository; they have not yet run merely because these files exist.

## Licensing and upstream projects

The original Dockerfile, workflow, scripts, and documentation in this
repository are MIT licensed. Distributed components retain their own licenses:

- [Jellyfin](https://github.com/jellyfin/jellyfin) — GPL-2.0.
- [whisper.cpp](https://github.com/ggml-org/whisper.cpp) and its ggml code — MIT.
- [Jellyfin Whisper plugin](https://github.com/electrovir/jellyfin-whisper) — GPL-3.0;
  installed separately, not included in this image.

The upstream MIT notice is copied into `/usr/share/doc/whisper.cpp/`.
Jellyfin remains provided by the official base image. Source links and
immutable upstream image metadata are included for traceability; this
repository's license does not relicense those components or model weights.
