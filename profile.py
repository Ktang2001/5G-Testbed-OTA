"""5G network-slicing testbed, OVER-THE-AIR (real radios).

This is the real-RF sibling of the ZMQ 5G-Testbed profile. The stack is the
same -- Open5GS 5G core + srsRAN Project gNB + srsRAN 4G srsUE with per-slice
PRB policy -- but the virtual ZeroMQ radio is replaced by real USRP hardware:

    * gNB  : one USRP X310 (rooftop / OTA-lab base station), driven by a
             compute node over 10 GbE.
    * UEs  : one USRP B210 per slice UE (fixed endpoints), each running srsUE.
    * core : one compute node running Open5GS, wired to the gNB compute node.

Target: the POWDER indoor OTA Lab (RF-isolated, repeatable), which operates in
CBRS / band n48 (3550-3700 MHz, TDD). You MUST reserve the CBRS spectrum and the
specific radios (ota-x310-* + ota-nuc*) before instantiating -- POWDER radios are
reserved by resource AND time.

After instantiation, wait for /local/setup.log to finish on each node, then set
dl_arfcn in config/gnb.yaml to the centre of your reserved CBRS channel (band 48
is already set), bring up the gNB on the X310, then each srsUE on its B210. See
README.
"""

import geni.portal as portal
import geni.rspec.pg as rspec
import geni.rspec.emulab.pnext as pn
import geni.rspec.emulab.spectrum as spectrum

# Our own Ubuntu 22.04 image; the setup scripts build srsRAN + Open5GS + UHD.
IMAGE = "urn:publicid:IDN+emulab.net+image+emulab-ops//UBUNTU22-64-STD"
EMULAB_CM = "urn:publicid:IDN+emulab.net+authority+cm"

pc = portal.Context()

# ---- parameters ----------------------------------------------------------
pc.defineParameter("compute_nodetype", "Compute/X310-pair node type",
                   portal.ParameterType.NODETYPE, "d740")
pc.defineParameter("x310_radio", "X310 base-station radio (component_id)",
                   portal.ParameterType.STRING, "ota-x310-1",
                   longDescription="The indoor OTA-lab X310 for the gNB (ota-x310-1 .. "
                                   "ota-x310-4). Check availability in Radio Map / Resource "
                                   "Availability and use one that is free in your window.")
pc.defineParameter("b210_endpoints", "B210 UE endpoints (comma-separated component_ids)",
                   portal.ParameterType.STRING, "ota-nuc1,ota-nuc2,ota-nuc3",
                   longDescription="One OTA-lab B210 NUC per slice UE (ota-nuc1 .. ota-nuc4). "
                                   "Order maps to UE1=eMBB, UE2=URLLC, UE3=mMTC.")
# CBRS (band n48) is TDD: one shared uplink/downlink range (3550-3700 MHz).
pc.defineParameter("freq_min", "CBRS frequency min (MHz)",
                   portal.ParameterType.BANDWIDTH, 3550.0)
pc.defineParameter("freq_max", "CBRS frequency max (MHz)",
                   portal.ParameterType.BANDWIDTH, 3570.0)
params = pc.bindParameters()

# basic spectrum sanity
if params.freq_max - params.freq_min < 1:
    pc.reportError(portal.ParameterError("frequency span must be >= 1 MHz", ["freq_min"]))
pc.verifyParameters()

request = pc.makeRequestRSpec()

# ---- spectrum (CBRS / band n48, TDD -> single shared range) --------------
request.requestSpectrum(params.freq_min, params.freq_max, 0)

# ---- wired backhaul LAN (core <-> gNB compute) ---------------------------
lan = request.LAN("lan")

# 5G core node (Open5GS). Radio-agnostic -- same setup as the ZMQ profile.
cn = request.RawPC("cn")
cn.hardware_type = params.compute_nodetype
cn.disk_image = IMAGE
cn_if = cn.addInterface("if0")
cn_if.addAddress(rspec.IPv4Address("10.10.1.1", "255.255.255.0"))
lan.addInterface(cn_if)
cn.addService(rspec.Execute(shell="bash",
    command="sudo bash /local/repository/scripts/setup-cn.sh > /local/setup.log 2>&1"))

# gNB compute node: runs the srsRAN gNB, drives the X310 over 10 GbE, and
# connects to the core over the backhaul LAN.
gnb = request.RawPC("gnb")
gnb.hardware_type = params.compute_nodetype
gnb.disk_image = IMAGE
gnb_if = gnb.addInterface("if0")
gnb_if.addAddress(rspec.IPv4Address("10.10.1.2", "255.255.255.0"))
lan.addInterface(gnb_if)
# 10 GbE link to the X310
gnb_radio_if = gnb.addInterface("usrp_if")
gnb_radio_if.addAddress(rspec.IPv4Address("192.168.40.1", "255.255.255.0"))
gnb.addService(rspec.Execute(shell="bash",
    command="sudo bash /local/repository/scripts/setup-ran.sh > /local/setup.log 2>&1"))

# X310 base-station radio, linked to the gNB compute node.
radio_link = request.Link("radio-link")
radio_link.bandwidth = 10 * 1000 * 1000   # 10 Gbps
x310 = request.RawPC("gnb-x310")
x310.component_id = params.x310_radio
x310.component_manager_id = EMULAB_CM
radio_link.addNode(x310)
radio_link.addInterface(gnb_radio_if)

# ---- B210 UE fixed endpoints (one per slice UE) --------------------------
# UE1 = eMBB (SST 1), UE2 = URLLC (SST 2), UE3 = mMTC (SST 3).
endpoints = [e.strip() for e in params.b210_endpoints.split(",") if e.strip()]
for i, ep in enumerate(endpoints, start=1):
    ue = request.RawPC("ue%d" % i)
    ue.component_id = ep
    # Most OTA-lab B210 endpoints live at the Emulab CM. If a B210 you reserved
    # is at another POWDER aggregate, set its component_manager_id here instead.
    ue.component_manager_id = EMULAB_CM
    ue.disk_image = IMAGE
    ue.addService(rspec.Execute(shell="bash",
        command="sudo UE_INDEX=%d bash /local/repository/scripts/setup-ue.sh > /local/setup.log 2>&1" % i))

pc.printRequestRSpec(request)
