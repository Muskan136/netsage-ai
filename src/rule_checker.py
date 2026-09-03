"""
rule_checker.py -- deterministic, AI-free validation of the lab inventory.

These checks run BEFORE and AFTER the AI diagnosis. Anything the rule checker
catches is a fact, not an opinion: no model is involved, so the result is
reproducible and can be trusted as ground truth in the review workflow.

Checks implemented
    R1  duplicate IPv4 address
    R2  host mask does not match the gateway/router subnet mask
    R3  gateway not inside the host subnet (gateway mismatch)
    R4  interface administratively down while hosts depend on it
    R5  VLAN referenced by a port or host but missing from the VLAN database
    R6  VLAN missing from a trunk allowed-VLAN list
    R7  router subinterface missing dot1Q encapsulation
    R8  missing route for a documented required-reachability pair
    R9  NAT configured with no 'ip nat inside' interface
    R10 SVI used as a gateway but administratively down

Usage
    python src/rule_checker.py                     # human-readable report
    python src/rule_checker.py --json              # machine-readable
    python src/rule_checker.py --inventory <path>
Exit code is 1 when any HIGH/CRITICAL finding exists, so it can gate CI.
"""
import argparse
import ipaddress
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_INVENTORY = os.path.join(ROOT, "data", "lab_inventory.json")

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}


def finding(rule, severity, target, message, fix):
    return {"rule": rule, "severity": severity, "target": target,
            "message": message, "fix": fix}


def _net(ip, mask):
    """Return the IPv4 network for an address/mask pair, or None if malformed."""
    try:
        return ipaddress.ip_network(ip + "/" + mask, strict=False)
    except ValueError:
        return None


# --------------------------------------------------------------------------
# Individual rules
# --------------------------------------------------------------------------

def check_duplicate_ips(inv):
    seen = defaultdict(list)
    for h in inv.get("hosts", []):
        seen[h["ip"]].append(h["name"])
    for d in inv.get("devices", []):
        for i in d.get("interfaces", []):
            if i.get("ip"):
                seen[i["ip"]].append(d["name"] + " " + i["name"])
    out = []
    for ip, owners in sorted(seen.items()):
        if len(owners) > 1:
            out.append(finding(
                "R1-DUPLICATE-IP", "HIGH", ", ".join(owners),
                "IPv4 address " + ip + " is configured on " + str(len(owners)) + " endpoints: " + ", ".join(owners),
                "Re-address all but one endpoint, or move them to DHCP with reservations."))
    return out


def check_gateway_in_subnet(inv):
    out = []
    for h in inv.get("hosts", []):
        net = _net(h["ip"], h["mask"])
        if net is None:
            out.append(finding("R2-BAD-MASK", "HIGH", h["name"],
                               "Invalid address/mask " + h["ip"] + "/" + h["mask"],
                               "Correct the subnet mask on the host."))
            continue
        try:
            gw = ipaddress.ip_address(h["gateway"])
        except ValueError:
            out.append(finding("R3-BAD-GATEWAY", "HIGH", h["name"],
                               "Gateway " + h["gateway"] + " is not a valid IPv4 address",
                               "Set a valid default gateway."))
            continue
        if gw not in net:
            out.append(finding(
                "R3-GATEWAY-MISMATCH", "HIGH", h["name"],
                "Gateway " + h["gateway"] + " is outside the host subnet " + str(net),
                "Set the gateway to an address inside " + str(net) + ", or re-address the host."))
    return out


def check_host_mask_vs_router(inv):
    """A host whose mask differs from the router interface on the same subnet."""
    router_ifaces = []
    for d in inv.get("devices", []):
        for i in d.get("interfaces", []):
            if i.get("ip") and i.get("mask"):
                router_ifaces.append((d["name"], i["name"], i["ip"], i["mask"]))
    out = []
    for h in inv.get("hosts", []):
        for (dev, iface, rip, rmask) in router_ifaces:
            if rip != h["gateway"]:
                continue
            if rmask != h["mask"]:
                out.append(finding(
                    "R2-MASK-MISMATCH", "HIGH", h["name"],
                    "Host mask " + h["mask"] + " does not match " + dev + " " + iface + " mask " + rmask,
                    "Align the host mask with the router interface mask (" + rmask + ")."))
    return out


def check_admin_down_interfaces(inv):
    out = []
    ports_in_use = {(h["switch"], h["port"]): h["name"] for h in inv.get("hosts", [])}
    for d in inv.get("devices", []):
        for i in d.get("interfaces", []):
            if "administratively down" not in str(i.get("status", "")):
                continue
            user = ports_in_use.get((d["name"], i["name"]))
            if i.get("mode") == "svi":
                out.append(finding(
                    "R10-SVI-DOWN", "HIGH", d["name"] + " " + i["name"],
                    "SVI " + i["name"] + " (" + str(i.get("ip")) + ") is administratively down but serves as a gateway",
                    "Run: interface " + i["name"] + " / no shutdown"))
            elif user:
                out.append(finding(
                    "R4-INTERFACE-DOWN", "HIGH", d["name"] + " " + i["name"],
                    "Port " + i["name"] + " is administratively down but host " + user + " is connected to it",
                    "Run: interface " + i["name"] + " / no shutdown"))
            else:
                out.append(finding(
                    "R4-INTERFACE-DOWN", "LOW", d["name"] + " " + i["name"],
                    "Port " + i["name"] + " is administratively down (no host currently documented on it)",
                    "Leave shut if unused; otherwise no shutdown."))
    return out


def check_missing_vlans(inv):
    out = []
    by_name = {d["name"]: d for d in inv.get("devices", [])}
    for d in inv.get("devices", []):
        if d.get("type") != "switch":
            continue
        vlans = set(d.get("vlans", []))
        for i in d.get("interfaces", []):
            av = i.get("access_vlan")
            if av is not None and av not in vlans:
                out.append(finding(
                    "R5-MISSING-VLAN", "HIGH", d["name"] + " " + i["name"],
                    "Port is assigned to VLAN " + str(av) + " which is not in the VLAN database of " + d["name"],
                    "Create the VLAN: vlan " + str(av)))
    for h in inv.get("hosts", []):
        sw = by_name.get(h["switch"])
        if not sw:
            continue
        if h.get("vlan") is not None and h["vlan"] not in set(sw.get("vlans", [])):
            out.append(finding(
                "R5-MISSING-VLAN", "HIGH", h["switch"],
                "Host " + h["name"] + " expects VLAN " + str(h["vlan"]) + " but " + h["switch"] + " has no such VLAN",
                "Create VLAN " + str(h["vlan"]) + " on " + h["switch"] + " and allow it on the uplink trunks."))
        else:
            port = next((i for i in sw.get("interfaces", []) if i["name"] == h["port"]), None)
            if port and port.get("mode") == "access" and port.get("access_vlan") != h.get("vlan"):
                out.append(finding(
                    "R5-VLAN-ASSIGNMENT", "HIGH", h["switch"] + " " + h["port"],
                    "Host " + h["name"] + " belongs in VLAN " + str(h["vlan"]) +
                    " but the port is in VLAN " + str(port.get("access_vlan")),
                    "Run: interface " + h["port"] + " / switchport access vlan " + str(h["vlan"])))
    return out


def check_trunk_allowed_vlans(inv):
    """Every VLAN that carries hosts must be allowed on each switch trunk."""
    out = []
    for d in inv.get("devices", []):
        if d.get("type") != "switch":
            continue
        host_vlans = {h["vlan"] for h in inv.get("hosts", []) if h["switch"] == d["name"]}
        for i in d.get("interfaces", []):
            if i.get("mode") != "trunk":
                continue
            allowed = set(i.get("allowed_vlans", []))
            missing = sorted(v for v in host_vlans if v not in allowed)
            if missing:
                out.append(finding(
                    "R6-TRUNK-VLAN-MISSING", "HIGH", d["name"] + " " + i["name"],
                    "Trunk does not allow VLAN(s) " + ", ".join(str(m) for m in missing) + " that carry live hosts",
                    "Run: interface " + i["name"] + " / switchport trunk allowed vlan add " +
                    ",".join(str(m) for m in missing)))
    return out


def check_subinterface_encapsulation(inv):
    out = []
    for d in inv.get("devices", []):
        if d.get("type") != "router":
            continue
        for i in d.get("interfaces", []):
            if "." in i["name"] and i.get("encapsulation") in (None, 0):
                vlan_id = i["name"].split(".")[-1]
                out.append(finding(
                    "R7-NO-ENCAPSULATION", "HIGH", d["name"] + " " + i["name"],
                    "Subinterface " + i["name"] + " has an IP address but no dot1Q encapsulation",
                    "Run: interface " + i["name"] + " / encapsulation dot1Q " + vlan_id))
    return out


def check_required_routes(inv):
    out = []
    by_name = {d["name"]: d for d in inv.get("devices", [])}
    for req in inv.get("required_reachability", []):
        dev = by_name.get(req.get("via_device"))
        if not dev:
            continue
        target = _net(req["to_network"], req["mask"])
        if target is None:
            continue
        have = False
        for r in dev.get("routes", []):
            rn = _net(r["network"], r["mask"])
            if rn is not None and target.subnet_of(rn):
                have = True
                break
        if not have:
            out.append(finding(
                "R8-MISSING-ROUTE", "HIGH", dev["name"],
                dev["name"] + " has no route to " + str(target) + " required for " + req["from"] + " traffic",
                "Add: ip route " + req["to_network"] + " " + req["mask"] + " <next-hop>, or advertise it in the IGP."))
    return out


def check_nat_inside(inv):
    out = []
    for d in inv.get("devices", []):
        nat = d.get("nat")
        if not nat:
            continue
        if nat.get("outside_interfaces") and not nat.get("inside_interfaces"):
            out.append(finding(
                "R9-NAT-NO-INSIDE", "HIGH", d["name"],
                "NAT is configured with an outside interface but no interface marked 'ip nat inside'",
                "Run: interface <lan> / ip nat inside"))
    return out


ALL_CHECKS = [
    check_duplicate_ips,
    check_gateway_in_subnet,
    check_host_mask_vs_router,
    check_admin_down_interfaces,
    check_missing_vlans,
    check_trunk_allowed_vlans,
    check_subinterface_encapsulation,
    check_required_routes,
    check_nat_inside,
]


def run_checks(inventory):
    findings = []
    for fn in ALL_CHECKS:
        findings.extend(fn(inventory))
    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f["severity"], 9), f["rule"]))
    return findings


def format_report(findings, inventory_path):
    lines = []
    lines.append("=" * 74)
    lines.append("NetSage AI -- Deterministic Rule Checker")
    lines.append("Inventory: " + inventory_path)
    lines.append("=" * 74)
    if not findings:
        lines.append("PASS -- no deterministic configuration errors found.")
        return "\n".join(lines)

    counts = defaultdict(int)
    for f in findings:
        counts[f["severity"]] += 1
    summary = ", ".join(sev + "=" + str(counts[sev])
                        for sev in ["CRITICAL", "HIGH", "MEDIUM", "LOW"] if counts[sev])
    lines.append("FOUND " + str(len(findings)) + " issue(s):  " + summary)
    lines.append("")
    for n, f in enumerate(findings, 1):
        lines.append("[" + str(n).rjust(2) + "] " + f["severity"] + "  " + f["rule"])
        lines.append("     target : " + f["target"])
        lines.append("     issue  : " + f["message"])
        lines.append("     fix    : " + f["fix"])
        lines.append("")
    lines.append("-" * 74)
    lines.append("These findings are deterministic. They are facts about the config and")
    lines.append("do not require AI confirmation -- but a human still applies the fix.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Deterministic config checks for the NetSage lab.")
    ap.add_argument("--inventory", default=DEFAULT_INVENTORY)
    ap.add_argument("--json", action="store_true", help="emit JSON instead of a text report")
    args = ap.parse_args()

    with open(args.inventory, encoding="utf-8") as fh:
        inv = json.load(fh)

    findings = run_checks(inv)

    if args.json:
        print(json.dumps({"inventory": args.inventory,
                          "finding_count": len(findings),
                          "findings": findings}, indent=2))
    else:
        print(format_report(findings, args.inventory))

    blocking = [f for f in findings if f["severity"] in ("CRITICAL", "HIGH")]
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
