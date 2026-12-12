#!/bin/bash
# gNB compute node: build srsRAN with UHD and prepare the 10 GbE link to the X310.
set -ex
export DEBIAN_FRONTEND=noninteractive

apt-get update
apt-get install -y build-essential cmake git pkg-config libfftw3-dev libmbedtls-dev \
  libsctp-dev libyaml-cpp-dev libgtest-dev libboost-program-options-dev \
  libconfig++-dev python3-pip python3-yaml \
  libuhd-dev uhd-host

# UHD FPGA/firmware images for the USRP (needed before the X310 will initialise).
uhd_images_downloader || echo "WARN: uhd_images_downloader failed; run it manually before starting the gNB"

# Python deps for the SON-RL controller + its optional LLM orchestrator.
pip3 install --no-input numpy || echo "WARN: numpy not installed; son_rl controller won't load the Q-table"
pip3 install --no-input anthropic || echo "WARN: anthropic SDK not installed; LLM orchestrator runs offline only"

cd /opt

# srsRAN Project (gNB). UHD is auto-detected from libuhd-dev; keep ZeroMQ off.
git clone --depth 1 -b release_24_10_1 https://github.com/srsran/srsRAN_Project.git
cd srsRAN_Project && mkdir build && cd build
cmake .. -DENABLE_UHD=ON -DENABLE_EXPORT=ON
make -j"$(nproc)" gnb
cd /opt

# ---- tune the 10 GbE NIC facing the X310 (reduce drops at high sample rates) ----
# The usrp_if interface is 192.168.40.1/24 (see profile.py). Find and tune it.
IF=$(ip -o -4 addr show | awk '/192\.168\.40\.1\//{print $2; exit}')
if [ -n "$IF" ]; then
  ip link set "$IF" mtu 9000 || true
  sysctl -w net.core.rmem_max=33554432 || true
  sysctl -w net.core.wmem_max=33554432 || true
fi

echo "RAN (gNB/X310) SETUP DONE"
