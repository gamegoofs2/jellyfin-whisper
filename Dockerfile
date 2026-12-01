# syntax=docker/dockerfile:1
ARG JELLYFIN_IMAGE=jellyfin/jellyfin:latest
FROM ${JELLYFIN_IMAGE} AS whisper-builder
USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       build-essential cmake git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ARG WHISPER_VERSION=v1.9.6
RUN git clone --depth 1 --branch "${WHISPER_VERSION}" \
      https://github.com/ggml-org/whisper.cpp.git /src/whisper \
    && cmake -S /src/whisper -B /src/whisper/build \
       -DCMAKE_BUILD_TYPE=Release \
       -DBUILD_SHARED_LIBS=OFF \
       -DGGML_NATIVE=OFF \
       -DGGML_OPENMP=OFF \
       -DGGML_CUDA=OFF \
       -DWHISPER_CURL=OFF \
       -DWHISPER_BUILD_TESTS=OFF \
       -DWHISPER_BUILD_SERVER=OFF \
    && cmake --build /src/whisper/build \
       --config Release --target whisper-cli -j2

FROM ${JELLYFIN_IMAGE}
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends libstdc++6 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=whisper-builder /src/whisper/build/bin/whisper-cli /usr/local/bin/whisper-cli

# Retain component license notices alongside the added executable.
COPY --from=whisper-builder /src/whisper/LICENSE /usr/share/doc/whisper.cpp/LICENSE
COPY --from=whisper-builder /src/whisper/ggml/LICENSE /usr/share/doc/whisper.cpp/GGML-LICENSE

ARG WHISPER_VERSION=v1.9.6
LABEL io.github.jellyfin-whisper.whisper-version="${WHISPER_VERSION}"

# Fail the image build if any required executable cannot load.
RUN /usr/local/bin/whisper-cli --help \
    && /usr/lib/jellyfin-ffmpeg/ffmpeg -version \
    && /usr/lib/jellyfin-ffmpeg/ffprobe -version
