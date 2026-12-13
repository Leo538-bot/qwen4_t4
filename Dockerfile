# ggml-org/llama.cpp server-cuda b13235, Linux AMD64, CUDA 12.8.1
FROM ghcr.io/ggml-org/llama.cpp@sha256:eed582b577bdc5139b76059b1a10679c88898b714920d308740881e72c28b85d
LABEL org.opencontainers.image.title="Qwen4 T4" \
      org.opencontainers.image.version="1.1.0" \
      org.opencontainers.image.description="Qwen4-35B-A3B Q4_K_M on llama.cpp b13235 for NVIDIA Tesla T4"
COPY --chown=10001:10001 runtime/ /opt/qwen4/
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/bin/bash", "/opt/qwen4/start.sh"]
