#!/bin/bash
# B210 UE node: build srsUE with UHD and create the slice network namespace.
# UE_INDEX (1=eMBB, 2=URLLC, 3=mMTC) is passed in by the profile's startup svc.
set -ex
export DEBIAN_FRONTEND=noninteractive
UE_INDEX="${UE_INDEX:-1}"

apt-get update
apt-get install -y build-essential cmake git pkg-config libfftw3-dev libmbedtls-dev \
  libsctp-dev libboost-program-options-dev libconfig++-dev iperf3 iproute2 \
  libuhd-dev uhd-host

# UHD images for the B210.
uhd_images_downloader || echo "WARN: uhd_images_downloader failed; run it manually before starting srsUE"

cd /opt
# srsRAN 4G (srsUE). UHD auto-detected; ZeroMQ off.
git clone --depth 1 https://github.com/srsran/srsRAN_4G.git
cd srsRAN_4G && mkdir build && cd build
cmake ..
make -j"$(nproc)" srsue

# This node runs exactly one UE; create its namespace so routing/probes match
# the ZMQ testbed's tooling (the controller probes `ip netns exec ueN ...`).
ip netns add "ue${UE_INDEX}" || true

echo "UE${UE_INDEX} (B210) SETUP DONE"
