# 5G-Testbed-OTA — over-the-air (real-radio) network-slicing testbed

Real-RF sibling of the ZMQ [5G-Testbed](https://github.com/Ktang2001/5G-Testbed).
Same stack — Open5GS 5G core + srsRAN Project gNB + srsRAN 4G srsUE with
per-slice PRB policy — but the ZeroMQ virtual radio is replaced by **USRP
hardware**: an **X310** base station for the gNB and one **B210** per slice UE.

Purpose: run the Confused-Deputy eMBB-throughput-under-contention measurement on
a real radio, which the ZMQ testbed cannot do (its broker can't carry two
simultaneously saturating uplinks — the 2–3-UE data-plane limit).

## What you must reserve on POWDER (before instantiating)

Target the **indoor OTA Lab** (RF-isolated, repeatable — best for a clean,
attributable contention measurement).

| Resource | What | Notes |
|---|---|---|
| gNB radio | 1× OTA-lab **X310** | `ota-x310-1` … `ota-x310-4`; driven over 10 GbE by a `d740`/`d430` compute node |
| UE radios | OTA-lab **B210** × slices | `ota-nuc1` … `ota-nuc4`; one per UE (UE1=eMBB, UE2=URLLC, UE3=mMTC) |
| Spectrum | a **CBRS** channel | the OTA lab runs **band n48 / CBRS, 3550–3700 MHz (TDD)**; reserve a 20 MHz channel in the portal |
| Time slot | reservation of the specific radios | POWDER radios are reserved by resource **and** time |

Use **Radio Map** / **Resource Availability** in the portal to pick an `ota-x310-*`
and `ota-nuc*` set that is free in your window, and reserve the CBRS channel for
that time.

## Instantiate

1. In the portal, create an experiment from this repo's `profile.py`.
2. Set parameters: the **X310 radio** component id, the **B210 endpoints**
   (comma-separated, one per UE in UE1,UE2,UE3 order), and the **uplink/downlink
   frequencies** matching your spectrum reservation.
3. Wait for `/local/setup.log` to finish on every node (`cn`, `gnb`, each `ueN`).

## Configure to your spectrum (one-time, before bring-up)

Band n48 / 30 kHz SCS / TDD is already set. You mainly set the centre frequency:

- **`config/gnb.yaml`** → set `dl_arfcn` to the **centre of your reserved CBRS
  channel**: `NR-ARFCN = 600000 + (F_MHz − 3000) / 0.015` (e.g. 3550 MHz → 636666).
  Start `tx_gain`/`rx_gain` conservative and tune to the link. The TDD pattern,
  `coreset0_index`, and `prach_config_index` are n48/30 kHz defaults — confirm
  against srsRAN's n48 reference if the cell won't come up.
- **`config/slices/ue*.conf`** → already `bands = 48`; no change unless you move band.

## Bring-up order

On `gnb` (drives the X310):
```bash
sudo /opt/srsRAN_Project/build/apps/gnb/gnb -c /local/repository/config/gnb.yaml
```
On each UE node (its own B210):
```bash
sudo /opt/srsRAN_4G/build/srsue/src/srsue /local/repository/config/slices/ue1.conf   # ue1 node (eMBB)
sudo /opt/srsRAN_4G/build/srsue/src/srsue /local/repository/config/slices/ue2.conf   # ue2 node (URLLC)
sudo /opt/srsRAN_4G/build/srsue/src/srsue /local/repository/config/slices/ue3.conf   # ue3 node (mMTC)
```
No ZMQ broker — the air interface replaces it.

## Running the SON-RL controller / attacks here

The controller, attacks, and run scripts live in the main repo under
`allocator/son_rl/` and `scripts/son_rl/`; copy them onto the `gnb` node (or add
this repo's controller the same way). **One integration change vs. ZMQ:**

- In the ZMQ testbed every UE is a network namespace on the single RAN node, so
  `HardwareBackend` probes with `ip netns exec ueN iperf3/ping` **locally**.
- Over the air, each UE is a **separate B210 node**. So the per-slice probes must
  run **on each UE node** (e.g. the controller SSHes to `ue1`/`ue2`/`ue3` to run
  `iperf3`/`ping`, or a small per-UE agent reports KPIs back). Update the `_ns()`
  helper in `powder_controller.py :: HardwareBackend` to target the UE nodes
  instead of local namespaces. Everything else (gnb.yaml rewrite, the SON filter,
  Q-agent, reward orchestrator, both attacks) is unchanged.

With real RF the data plane carries two saturating uplinks, so the Confused-Deputy
eMBB throughput drop should be measurable here — the result the ZMQ cell could not
produce.

## Layout
```
profile.py                 POWDER OTA profile (X310 gNB + B210 UEs + spectrum)
config/gnb.yaml            srsRAN gNB, UHD/X310 radio, 7-slice slicing
config/slices/ue{1,2,3}.conf  srsUE, UHD/B210, SST 1/2/3
scripts/setup-cn.sh        Open5GS core (radio-agnostic; same as ZMQ repo)
scripts/setup-ran.sh       gNB node: srsRAN + UHD + 10 GbE tuning
scripts/setup-ue.sh        B210 UE node: srsUE + UHD + slice netns
```
