#!/usr/bin/env bash
# Install and initialize Tencent Cloud CLS LogListener on Exam4CET6WAI VM (ap-beijing).
# Usage:
#   CLS_SECRET_ID=AKID... CLS_SECRET_KEY=... bash deploy/setup_tencent_cls.sh
#
# After running this script, in Tencent Cloud CLS Console (ap-beijing):
#   1. Create a Machine Group (IP: 82.156.162.146 or label: exam4cet6wai-vm).
#   2. Create a Logset (e.g., exam4cet6wai) and Log Topic (e.g., backend-jsonl).
#   3. Add Collection Rule:
#        - Path 1 (Structured Backend JSONL): /home/ubuntu/Exam4CET6WAI/data/logs/backend.jsonl  (Mode: JSON)
#        - Path 2 (All Docker Containers):    /var/lib/docker/containers/*/*-json.log             (Mode: JSON)
#   4. Enable Full-Text + Key-Value Index on: level, status_code, method, path, error, traceback.

set -euo pipefail

REGION="${CLS_REGION:-ap-beijing}"
NETWORK="${CLS_NETWORK:-internet}"
SECRET_ID="${CLS_SECRET_ID:-}"
SECRET_KEY="${CLS_SECRET_KEY:-}"

if [[ -z "$SECRET_ID" || -z "$SECRET_KEY" ]]; then
  echo "ERROR: Please set CLS_SECRET_ID and CLS_SECRET_KEY environment variables."
  echo "Example: CLS_SECRET_ID=AKIDxxx CLS_SECRET_KEY=xxx bash deploy/setup_tencent_cls.sh"
  exit 1
fi

echo "[1/3] Downloading Tencent Cloud CLS LogListener (${REGION})..."
PKG_URL="https://mirrors.tencent.com/install/cls/loglistener-linux-x64-latest.tar.gz"
TMP_DIR="$(mktemp -d)"
curl -fsSL "$PKG_URL" -o "${TMP_DIR}/loglistener.tar.gz"
tar -zxf "${TMP_DIR}/loglistener.tar.gz" -C "${TMP_DIR}"

echo "[2/3] Installing LogListener..."
cd "${TMP_DIR}"/loglistener-linux-x64-*
sudo ./tools/loglistener.sh install
sudo ./tools/loglistener.sh init -secretid "${SECRET_ID}" -secretkey "${SECRET_KEY}" -region "${REGION}" -network "${NETWORK}" -label "exam4cet6wai-vm"

echo "[3/3] Starting LogListener daemon..."
sudo /etc/init.d/loglistenerd restart
sudo /etc/init.d/loglistenerd status || true
rm -rf "${TMP_DIR}"

echo "Done! LogListener is running in ${REGION} with label 'exam4cet6wai-vm'."
echo "Configure CLS collection paths:"
echo "  - /home/ubuntu/Exam4CET6WAI/data/logs/backend.jsonl"
echo "  - /var/lib/docker/containers/*/*-json.log"
