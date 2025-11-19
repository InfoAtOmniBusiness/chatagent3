#!/bin/bash
set -e

MODEL_FILE="/models/ggml-${WHISPER_MODEL_SIZE}.bin"

if [ -f "$MODEL_FILE" ]; then
    echo "Model already exists: $MODEL_FILE"
else
    echo "Downloading Whisper model: ${WHISPER_MODEL_SIZE}"
    cd /opt/whisper.cpp
    bash ./models/download-ggml-model.sh ${WHISPER_MODEL_SIZE}
    mv models/ggml-${WHISPER_MODEL_SIZE}.bin /models/
    echo "Model downloaded successfully"
fi
