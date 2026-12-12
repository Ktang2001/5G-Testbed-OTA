"""5G network-slicing testbed, OVER-THE-AIR (real radios).

This is the real-RF sibling of the ZMQ 5G-Testbed profile. The stack is the
same -- Open5GS 5G core + srsRAN Project gNB + srsRAN 4G srsUE with per-slice
PRB policy -- but the virtual ZeroMQ radio is replaced by real USRP hardware:

    * gNB  : one USRP X310 (rooftop / OTA-lab base station), driven by a
             compute node over 10 GbE.
    * UEs  : one USRP B210 per slice UE (fixed endpoints), each running srsUE.
    * core : one compute node running Open5GS, wired to the gNB compute node.

You MUST reserve spectrum (uplink + downlink) and the specific radios before
instantiating -- POWDER radios are reserved by resource AND time. Band 7 is no
longer available on POWDER; pick a currently-usable cellular range (1695-2690
MHz) and set the frequency parameters accordingly. Ask on the POWDER Users list
if unsure which band is open.

After instantiation, wait for /local/setup.log to finish on each node, then set
dl_arfcn / band in config/gnb.yaml and the UE frequencies to match your reserved
spectrum, bring up the gNB on the X310, then each srsUE on its B210. See README.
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
                   portal.ParameterType.STRING, "cellsdr1-browning",
                   longDescription="A reservable POWDER X310. Set to the radio you "
                                   "reserved (e.g. cellsdr1-browning, cellsdr1-honors). "
                                   "Check availability in the POWDER portal first.")
pc.defineParameter("b210_endpoints", "B210 UE endpoints (comma-separated component_ids)",
                   portal.ParameterType.STRING, "nuc1,nuc2,nuc4",
                   longDescription="One POWDER fixed-endpoint B210 per slice UE "
                                   "(eMBB, URLLC, mMTC). Set to B210 nodes you reserved; "
                                   "the order maps to UE1, UE2, UE3.")
pc.defineParameter("ul_freq_min", "Uplink frequency min (MHz)",
                   portal.ParameterType.BANDWIDTH, 2500.0)
pc.defineParameter("ul_freq_max", "Uplink frequency max (MHz)",
                   portal.ParameterType.BANDWIDTH, 2520.0)
pc.defineParameter("dl_freq_min", "Downlink frequency min (MHz)",
                   portal.ParameterType.BANDWIDTH, 2620.0)
pc.defineParameter("dl_freq_max", "Downlink frequency max (MHz)",
                   portal.ParameterType.BANDWIDTH, 2640.0)
params = pc.bindParameters()

# basic spectrum sanity
if params.ul_freq_max - params.ul_freq_min < 1:
    pc.reportError(portal.ParameterError("uplink span must be >= 1 MHz", ["ul_freq_min"]))
if params.dl_freq_max - params.dl_freq_min < 1:
    pc.reportError(portal.ParameterError("downlink span must be >= 1 MHz", ["dl_freq_min"]))
pc.verifyParameters()

request = pc.makeRequestRSpec()

# ---- spectrum (FDD uplink + downlink) ------------------------------------
request.requestSpectrum(params.ul_freq_min, params.ul_freq_max, 0)
request.requestSpectrum(params.dl_freq_min, params.dl_freq_max, 0)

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
