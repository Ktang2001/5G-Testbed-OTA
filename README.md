# 5G-Testbed-OTA — over-the-air (real-radio) network-slicing testbed

Real-RF sibling of the ZMQ [5G-Testbed](https://github.com/Ktang2001/5G-Testbed).
Same stack — Open5GS 5G core + srsRAN Project gNB + srsRAN 4G srsUE with
per-slice PRB policy — but the ZeroMQ virtual radio is replaced by **USRP
hardware**: an **X310** base station for the gNB and one **B210** per slice UE.

Purpose: run the Confused-Deputy eMBB-throughput-under-contention measurement on
a real radio, which the ZMQ testbed cannot do (its broker can't carry two
simultaneously saturating uplinks — the 2–3-UE data-plane limit).

## What you must reserve on POWDER (before instantiating)

| Resource | What | Notes |
|---|---|---|
| gNB radio | 1× USRP **X310** | rooftop or OTA-lab; driven over 10 GbE by a `d740`/`d430` compute node |
| UE radios | **B210** × (number of slices) | one per UE (UE1=eMBB, UE2=URLLC, UE3=mMTC) |
| Spectrum | an **uplink + downlink** range | reserve in the POWDER portal; **band 7 is gone** — use a currently-open range in 1695–2690 MHz and ask the POWDER Users list if unsure |
| RF authorization | transmit permission for that spectrum | required for over-the-air |
| Time slot | reservation of the specific radios | POWDER radios are reserved by resource **and** time |

Easiest for a single contention measurement: the **controlled / attenuated
OTA-lab** (X310 + B210s through an RF-isolated path) if your project has access —
repeatable, no open-air spectrum concerns.

## Instantiate

1. In the portal, create an experiment from this repo's `profile.py`.
2. Set parameters: the **X310 radio** component id, the **B210 endpoints**
   (comma-separated, one per UE in UE1,UE2,UE3 order), and the **uplink/downlink
   frequencies** matching your spectrum reservation.
3. Wait for `/local/setup.log` to finish on every node (`cn`, `gnb`, each `ueN`).

## Configure to your spectrum (one-time, before bring-up)

- **`config/gnb.yaml`** → set `dl_arfcn` and `band` to your reserved **downlink**
  (defaults are a band-7 placeholder). Use an NR ARFCN calculator for your centre
  frequency. Start `tx_gain`/`rx_gain` conservative and tune to the link.
- **`config/slices/ue*.conf`** → set `[rat.nr] bands` to the same band.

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
