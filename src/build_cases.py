"""
build_cases.py -- authoring source for the NetSage AI case dataset.

Running this file regenerates:
    data/cases.csv                 (one row per troubleshooting case)
    data/show_outputs/case_XX.txt  (raw show-command evidence per case)

Keeping the dataset in code makes the 32 lab cases easy to review in one place;
cases.csv remains the submitted deliverable.
"""
import csv
import os
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
SHOW = os.path.join(DATA, "show_outputs")

# case_id, topology_note, symptom, show_output, expected_fault, osi_layer,
# concept_tag, severity, next_command, fix_steps
CASES = [
("C01",
 "PC1 (VLAN 10) -> SW1 Fa0/1 -> R1 Gi0/0.10 router-on-a-stick",
 "PC1 has a static IP 192.168.10.5/24 but cannot ping its gateway 192.168.10.1.",
 """SW1# show vlan brief
VLAN Name      Status    Ports
---- --------- --------- -----------------------------
1    default   active    Fa0/2, Fa0/3
10   SALES     active    Fa0/5
SW1# show run interface fa0/1
interface FastEthernet0/1
 switchport mode access
 switchport access vlan 1""",
 "Access port Fa0/1 is in VLAN 1 instead of VLAN 10",
 "L2", "VLAN", "High",
 "show vlan brief | show run interface fa0/1",
 "SW1(config-if)# switchport access vlan 10 on Fa0/1, then re-test ping to gateway."),

("C02",
 "PC2 -> SW1 -> R1 Gi0/0 (192.168.20.1/24)",
 "PC2 can ping other PCs in its own subnet but cannot reach anything outside.",
 """PC2> ipconfig
IPv4 Address. . . : 192.168.20.50
Subnet Mask . . . : 255.255.255.0
Default Gateway . : 192.168.20.254
R1# show ip interface brief
GigabitEthernet0/0  192.168.20.1  YES manual up  up""",
 "Default gateway on PC2 is wrong (.254 configured, router is .1)",
 "L3", "Gateway", "High",
 "ipconfig on host | show ip interface brief on router",
 "Set PC2 default gateway to 192.168.20.1 (or add a secondary address on R1)."),

("C03",
 "PC3 -> SW2 -> R2 DHCP server (pool LAN30)",
 "PC3 set to DHCP receives 169.254.14.22 (APIPA) and has no connectivity.",
 """R2# show run | section dhcp
ip dhcp pool LAN30
 network 192.168.30.0 255.255.255.0
 default-router 192.168.30.1
SW2# show interfaces trunk
(no trunk interfaces)
SW2# show vlan brief
VLAN Name    Status  Ports
30   ENG     active  Fa0/10""",
 "No trunk uplink carrying VLAN 30 to the DHCP server, so DISCOVER never reaches R2",
 "L2", "DHCP", "High",
 "show interfaces trunk | debug ip dhcp server packet",
 "Configure the SW2 uplink as a trunk allowing VLAN 30, or add ip helper-address on the SVI."),

("C04",
 "Branch PC -> SW3 -> R3 -> WAN -> R1 -> Server 10.1.1.10",
 "Branch PC can ping its gateway and the WAN link, but not the server 10.1.1.10.",
 """R3# show ip route
C  192.168.40.0/24 is directly connected, Gi0/1
C  10.10.10.0/30  is directly connected, Se0/0/0
(no route to 10.1.1.0/24)
R3# ping 10.1.1.10
.....  Success rate is 0 percent (0/5)""",
 "Missing static or dynamic route to 10.1.1.0/24 on R3",
 "L3", "Routing", "High",
 "show ip route | show ip protocols",
 "Add: ip route 10.1.1.0 255.255.255.0 10.10.10.1 (or advertise the network in OSPF)."),

("C05",
 "PC4 -> SW1 -> R1 -> DNS server 8.8.8.8 reachable via ISP",
 "PC4 can ping 8.8.8.8 by IP but ping www.lab.local fails with could not resolve.",
 """PC4> ipconfig /all
IPv4 Address . . : 192.168.10.25
DNS Servers  . . : 192.168.10.250
PC4> ping 192.168.10.250
Request timed out.
SW1# show ip int brief | include 250
(no entry)""",
 "Configured DNS server 192.168.10.250 is offline or nonexistent",
 "L7", "DNS", "Medium",
 "ipconfig /all | nslookup | ping <dns-server>",
 "Point PC4 at a reachable DNS server (192.168.10.10) or bring the DNS host online."),

("C06",
 "PC5 and PC6 both in VLAN 10 on SW1",
 "Both PCs report intermittent connectivity and Windows shows an IP conflict warning.",
 """PC5> ipconfig
IPv4 Address . . : 192.168.10.20
PC6> ipconfig
IPv4 Address . . : 192.168.10.20
SW1# show mac address-table | include 192
(two ports flapping for the same host entry)""",
 "Duplicate IPv4 address 192.168.10.20 assigned to two hosts",
 "L3", "Duplicate-IP", "High",
 "arp -a | show mac address-table",
 "Change PC6 to an unused address or move both hosts to DHCP with a reservation."),

("C07",
 "PC7 (VLAN 10) -> R1 -> VLAN 30 Server 192.168.30.10",
 "PC7 pings its gateway fine but cannot reach the VLAN 30 server; ping to the VLAN 30 gateway works.",
 """R1# show access-lists
Extended IP access list BLOCK_SALES
 10 deny ip 192.168.10.0 0.0.0.255 192.168.30.0 0.0.0.255 (48 matches)
 20 permit ip any any
R1# show ip interface gi0/0.30
Outgoing access list is not set
Inbound access list is BLOCK_SALES""",
 "Inbound ACL BLOCK_SALES denies VLAN 10 to VLAN 30 traffic",
 "L3/L4", "ACL", "High",
 "show access-lists | show ip interface <subif>",
 "Remove or scope ACE 10, or reorder the ACL to permit the required flow, then clear counters."),

("C08",
 "Inside LAN 192.168.1.0/24 -> R1 (NAT) -> ISP 203.0.113.2",
 "Inside hosts cannot reach the internet; the router itself can ping 203.0.113.2.",
 """R1# show ip nat translations
(empty)
R1# show run | include ip nat
 ip nat inside source list 1 interface Se0/0/0 overload
R1# show run interface gi0/0
interface GigabitEthernet0/0
 ip address 192.168.1.1 255.255.255.0
(no ip nat inside)""",
 "Missing ip nat inside on the LAN interface, so no translations are built",
 "L3", "NAT", "High",
 "show ip nat translations | show ip nat statistics",
 "R1(config-if)# ip nat inside on Gi0/0 and ip nat outside on Se0/0/0."),

("C09",
 "Laptop -> WAP-Guest (SSID LAB-GUEST) -> SW4 -> R4",
 "Guest Wi-Fi client can reach the internal file server 10.20.0.5, which policy forbids.",
 """SW4# show run interface fa0/24
interface FastEthernet0/24
 switchport mode trunk
 switchport trunk allowed vlan 1-999
R4# show access-lists
(none configured)""",
 "Guest VLAN is not isolated: the trunk allows all VLANs and no ACL enforces separation",
 "L2/L3", "Wireless-Security", "Critical",
 "show run interface <trunk> | show access-lists",
 "Restrict trunk allowed VLANs to the guest VLAN and apply an ACL denying guest to internal subnets."),

("C10",
 "PC8 -> SW1 Fa0/8",
 "PC8 has no link light and ipconfig shows Media disconnected.",
 """SW1# show ip interface brief | include Fa0/8
FastEthernet0/8   unassigned  YES unset  administratively down  down
SW1# show run interface fa0/8
interface FastEthernet0/8
 shutdown""",
 "Switchport Fa0/8 is administratively shut down",
 "L1", "Interface-Down", "Medium",
 "show ip interface brief | show interfaces status",
 "SW1(config-if)# no shutdown on Fa0/8 and confirm the port moves to up/up."),

("C11",
 "SW1 Fa0/24 <-> SW2 Fa0/24 inter-switch link, VLANs 10/20/30",
 "Hosts in VLAN 20 on SW1 cannot reach VLAN 20 hosts on SW2.",
 """SW1# show interfaces trunk
Port   Mode  Encapsulation  Status    Native vlan
Fa0/24 on    802.1q         trunking  1
Port   Vlans allowed on trunk
Fa0/24 10,30""",
 "VLAN 20 is not in the trunk allowed-VLAN list",
 "L2", "Trunking", "High",
 "show interfaces trunk",
 "SW1(config-if)# switchport trunk allowed vlan add 20 (mirror the change on SW2)."),

("C12",
 "PC9 192.168.50.10/26 -> R5 Gi0/1 192.168.50.65/26",
 "PC9 cannot ping its configured gateway even though both look like 192.168.50.x.",
 """PC9> ipconfig
IPv4 Address . . : 192.168.50.10
Subnet Mask  . . : 255.255.255.192
Default Gateway. : 192.168.50.65
R5# show ip interface brief
GigabitEthernet0/1  192.168.50.65  YES manual up up""",
 "Gateway 192.168.50.65 is outside the /26 subnet of PC9 (.0 to .63)",
 "L3", "Subnetting", "High",
 "ipconfig | show ip interface brief",
 "Re-address PC9 into 192.168.50.64/26, or move the R5 address into the .0/26 block."),

("C13",
 "PC10 DHCP client on VLAN 10, DHCP server across R1",
 "PC10 gets no address; the DHCP server is on a different subnet.",
 """R1# show run interface gi0/0.10
interface GigabitEthernet0/0.10
 encapsulation dot1Q 10
 ip address 192.168.10.1 255.255.255.0
(no ip helper-address)
DHCPSRV# show ip dhcp binding
(empty)""",
 "Missing ip helper-address so DHCP broadcasts are not relayed",
 "L3", "DHCP", "High",
 "show run interface <subif> | debug ip dhcp server events",
 "R1(config-subif)# ip helper-address 192.168.99.10 pointing at the DHCP server."),

("C14",
 "R1 <-> R2 OSPF area 0 over Se0/0/0",
 "OSPF neighbours never reach FULL; routes are missing on both routers.",
 """R1# show ip ospf neighbor
(no neighbours)
R1# show ip ospf interface se0/0/0
 Hello 10, Dead 40, Area 0
R2# show ip ospf interface se0/0/0
 Hello 30, Dead 120, Area 0""",
 "Mismatched OSPF hello and dead timers between R1 and R2",
 "L3", "Routing-OSPF", "High",
 "show ip ospf neighbor | show ip ospf interface",
 "Align timers: R2(config-if)# ip ospf hello-interval 10 and ip ospf dead-interval 40."),

("C15",
 "PC11 -> SW1 -> R1 -> Web server 10.1.1.20 (HTTP)",
 "PC11 can ping the web server but the browser times out on http://10.1.1.20.",
 """R1# show access-lists
Extended IP access list WEB_FILTER
 10 permit icmp any any
 20 deny tcp any any eq www (312 matches)
 30 permit ip any any""",
 "ACL permits ICMP but denies TCP/80, so ping works and HTTP fails",
 "L4", "ACL", "High",
 "show access-lists | telnet <ip> 80",
 "Insert a permit for tcp any host 10.1.1.20 eq www above the deny, then clear counters."),

("C16",
 "SW1 and SW2 dual-linked; VLAN 10 users report slowness",
 "Broadcast storm symptoms: high CPU on switches and MAC table instability.",
 """SW1# show spanning-tree vlan 10
Spanning tree enabled protocol ieee
(no root port elected, both links forwarding)
SW1# show run interface fa0/23
interface FastEthernet0/23
 spanning-tree bpdufilter enable""",
 "BPDU filter disabled STP on a redundant link, creating a Layer 2 loop",
 "L2", "STP", "Critical",
 "show spanning-tree vlan <id> | show interfaces counters",
 "Remove spanning-tree bpdufilter and verify one link moves to blocking state."),

("C17",
 "PC12 -> SW3 -> R3; port-security enabled on Fa0/12",
 "PC12 loses connectivity after being swapped for a new laptop.",
 """SW3# show interfaces fa0/12 status
Fa0/12  err-disabled
SW3# show port-security interface fa0/12
Port Security     : Enabled
Violation Mode    : Shutdown
Last Source Addr  : 00E0.B0AA.1234
Security Violation Count : 1""",
 "Port-security violation err-disabled the port after the MAC address changed",
 "L2", "Port-Security", "Medium",
 "show interfaces status | show port-security interface",
 "Clear the sticky MAC, then shutdown / no shutdown Fa0/12 (or enable errdisable recovery)."),

("C18",
 "R1 Gi0/1 <-> SW1 Fa0/1 uplink",
 "Uplink shows up/up but throughput is poor with rising error counters.",
 """SW1# show interfaces fa0/1
 Full-duplex, 100Mb/s
 1043 late collisions, 217 runts
R1# show interfaces gi0/1
 Half-duplex, 100Mb/s""",
 "Duplex mismatch: full-duplex on the switch, half-duplex on the router",
 "L1/L2", "Duplex-Mismatch", "Medium",
 "show interfaces | show interfaces counters errors",
 "Set both ends to duplex full (or both to auto) and confirm late collisions stop."),

("C19",
 "Remote PC -> R6 -> internal server 172.16.5.10 via static NAT",
 "External users cannot reach the published server; internal users can.",
 """R6# show ip nat translations
Pro Inside global  Inside local  Outside local Outside global
--- 203.0.113.50   172.16.5.10   ---           ---
R6# show access-lists
Extended IP access list OUTSIDE_IN
 10 deny ip any any (2044 matches)""",
 "Inbound ACL on the outside interface drops all traffic to the translated server",
 "L3/L4", "NAT", "High",
 "show ip nat translations | show access-lists | show ip interface <wan>",
 "Permit tcp any host 203.0.113.50 eq <port> before the deny, then re-test from outside."),

("C20",
 "Wireless clients on WLAN LAB-CORP, WAP + SW4 + R4",
 "Clients associate to the SSID but never receive an IP address.",
 """SW4# show run interface fa0/20
interface FastEthernet0/20
 switchport mode access
 switchport access vlan 1
WAP: management VLAN 1, client VLAN 60
R4# show ip dhcp pool WLAN60
 Pool WLAN60 : 0 leases""",
 "AP port is an access port in VLAN 1 instead of a trunk carrying client VLAN 60",
 "L2", "Wireless", "High",
 "show run interface <ap-port> | show ip dhcp binding",
 "Convert Fa0/20 to a trunk with native VLAN 1 and allowed VLAN 60."),

("C21",
 "PC13 -> SW1 -> R1 -> R2 -> PC14 (RIPv2 domain)",
 "PC13 reaches the R2 LAN but replies from PC14 never come back.",
 """R2# show ip route
R  192.168.10.0/24 [120/1] via 10.0.0.1
R1# show ip route
(no route to 192.168.70.0/24)
R2# show run | section rip
router rip
 version 2
 network 10.0.0.0
(192.168.70.0 not advertised)""",
 "R2 is not advertising 192.168.70.0/24 into RIP, giving asymmetric reachability",
 "L3", "Routing-RIP", "High",
 "show ip route | show ip protocols",
 "R2(config-router)# network 192.168.70.0, then verify the route appears on R1."),

("C22",
 "PC15 -> SW2 -> R2; VLAN 40 SVI used as gateway",
 "All VLAN 40 hosts lose their gateway after a switch reload.",
 """SW2# show ip interface brief | include Vlan40
Vlan40  192.168.40.1  YES manual administratively down down
SW2# show vlan brief | include 40
40  FINANCE  active  Fa0/14, Fa0/15""",
 "SVI Vlan40 is administratively down",
 "L3", "SVI", "High",
 "show ip interface brief | show vlan brief",
 "SW2(config)# interface vlan 40 then no shutdown; save with copy run start."),

("C23",
 "PC16 -> SW1 -> R1 -> DNS 192.168.99.53",
 "Name resolution is slow and half the lookups fail.",
 """PC16> ipconfig /all
DNS Servers . . : 192.168.99.53
                  192.168.99.54
PC16> nslookup srv1.lab.local 192.168.99.54
DNS request timed out.
R1# ping 192.168.99.54
.....  Success rate is 0 percent""",
 "Secondary DNS server 192.168.99.54 is unreachable, causing timeouts on alternate queries",
 "L7", "DNS", "Low",
 "nslookup <name> <server> | ping <dns>",
 "Remove or repair the dead secondary DNS entry in the DHCP scope and on clients."),

("C24",
 "R1 Se0/0/0 <-> R2 Se0/0/1 serial WAN",
 "The serial link stays down/down after cabling.",
 """R1# show controllers serial 0/0/0
DCE V.35 cable, no clock rate set
R1# show ip interface brief
Serial0/0/0  10.0.0.1  YES manual down down""",
 "DCE end is missing clock rate, so the serial link never comes up",
 "L1", "WAN-Serial", "Medium",
 "show controllers serial | show ip interface brief",
 "R1(config-if)# clock rate 64000 on the DCE end, then no shutdown on both sides."),

("C25",
 "PC17 (VLAN 10) -> SW1 -> R1 router-on-a-stick",
 "Only VLAN 10 works; VLAN 20 hosts cannot reach anything off-subnet.",
 """R1# show run | section GigabitEthernet0/0
interface GigabitEthernet0/0.10
 encapsulation dot1Q 10
 ip address 192.168.10.1 255.255.255.0
interface GigabitEthernet0/0.20
 ip address 192.168.20.1 255.255.255.0
(no encapsulation dot1Q 20)""",
 "Subinterface Gi0/0.20 is missing its encapsulation dot1Q 20 statement",
 "L2/L3", "Inter-VLAN", "High",
 "show run | section <interface> | show vlans",
 "R1(config-subif)# encapsulation dot1Q 20 before the IP address, then verify with show vlans."),

("C26",
 "PC18 -> SW1 -> R1 -> ISP; PAT configured",
 "Internet works for a few hosts then stops for everyone else.",
 """R1# show ip nat statistics
Total active translations: 4095 (1 static, 4094 dynamic)
Pool NATPOOL: netmask 255.255.255.248
 start 203.0.113.8 end 203.0.113.10
 allocated 3 (100%) misses 1877""",
 "NAT pool exhausted: pool too small and overload (PAT) not applied",
 "L3", "NAT", "Medium",
 "show ip nat statistics | show ip nat translations",
 "Add the overload keyword to the NAT statement or widen the pool; clear ip nat translation *."),

("C27",
 "PC19 -> SW3; VLAN 50 newly created on SW3 only",
 "VLAN 50 hosts on SW3 cannot reach VLAN 50 hosts on SW1.",
 """SW3# show vlan brief | include 50
50  LAB50  active  Fa0/18
SW1# show vlan brief | include 50
(no VLAN 50)
SW1# show vtp status
VTP Mode: Transparent""",
 "VLAN 50 does not exist on SW1 (VTP transparent, VLAN never created there)",
 "L2", "VLAN", "Medium",
 "show vlan brief | show vtp status",
 "Create VLAN 50 on SW1 and allow it on the interconnecting trunks."),

("C28",
 "PC20 -> SW1 -> R1; management access to SW1",
 "Admin cannot SSH to SW1 from the management PC; console access works.",
 """SW1# show ip interface brief | include Vlan1
Vlan1  unassigned  YES unset  administratively down  down
SW1# show ip ssh
SSH Enabled - version 2""",
 "Management SVI has no IP address and is shut down",
 "L3", "Management", "Low",
 "show ip interface brief | show ip ssh",
 "Assign an IP to the management SVI, no shutdown, and set ip default-gateway."),

("C29",
 "PC21 -> SW2 -> R2 -> internet; MTU-sensitive tunnel path",
 "Small pings succeed, large file transfers and HTTPS pages hang.",
 """PC21> ping 8.8.8.8 -l 1472 -f
Packet needs to be fragmented but DF set.
R2# show interfaces tunnel0
 MTU 1514 bytes
R2# show run interface tunnel0
(no ip mtu / no tcp adjust-mss)""",
 "MTU and MSS mismatch on the tunnel black-holes large packets",
 "L3/L4", "MTU", "Medium",
 "ping -f -l <size> | show interfaces tunnel0",
 "Set ip mtu 1400 and ip tcp adjust-mss 1360 on the tunnel interface."),

("C30",
 "PC22 -> SW1 Fa0/22 with a daisy-chained IP phone",
 "IP phone gets no voice VLAN and the PC behind it works only intermittently.",
 """SW1# show run interface fa0/22
interface FastEthernet0/22
 switchport mode access
 switchport access vlan 10
(no switchport voice vlan)
SW1# show vlan brief | include VOICE
150  VOICE  active""",
 "Voice VLAN not configured on the access port",
 "L2", "VoIP-VLAN", "Medium",
 "show run interface <port> | show interfaces switchport",
 "SW1(config-if)# switchport voice vlan 150 and confirm with show interfaces fa0/22 switchport."),

("C31",
 "PC23 -> SW4 -> R4 -> R5 (default route path)",
 "Traffic to the internet loops and traceroute shows R4 and R5 alternating.",
 """R4# show ip route static
S* 0.0.0.0/0 [1/0] via 10.0.45.5
R5# show ip route static
S* 0.0.0.0/0 [1/0] via 10.0.45.4
PC23> tracert 8.8.8.8
 1 10.0.45.4  2 10.0.45.5  3 10.0.45.4 ...""",
 "Mutual default routes between R4 and R5 create a routing loop",
 "L3", "Routing", "High",
 "show ip route | traceroute",
 "Point only the edge router default route at the ISP; remove the return default on R4."),

("C32",
 "PC24 -> SW1 -> R1; NTP and logging for the troubleshooting workflow",
 "Log timestamps across devices disagree, making incident correlation impossible.",
 """R1# show ntp status
Clock is unsynchronized, stratum 16
SW1# show ntp associations
(no associations)
R1# show logging
Log Buffer (4096 bytes): timestamps uptime""",
 "No NTP source configured; devices use uptime timestamps",
 "L7", "Observability", "Low",
 "show ntp status | show logging",
 "Configure ntp server <ip> on all devices and service timestamps log datetime msec."),
]

HEADERS = ["case_id", "topology_note", "symptom", "show_output_file", "expected_fault",
           "osi_layer", "concept_tag", "severity", "next_command", "fix_steps"]


def main():
    os.makedirs(SHOW, exist_ok=True)
    rows = []
    for (cid, topo, symptom, show, fault, layer, concept, sev, nxt, fix) in CASES:
        fname = cid + ".txt"
        with open(os.path.join(SHOW, fname), "w", encoding="utf-8") as fh:
            fh.write("# " + cid + " -- show-command evidence\n")
            fh.write("# Topology: " + topo + "\n\n")
            fh.write(textwrap.dedent(show).strip() + "\n")
        rows.append([cid, topo, symptom, "show_outputs/" + fname, fault,
                     layer, concept, sev, nxt, fix])

    out = os.path.join(DATA, "cases.csv")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(HEADERS)
        w.writerows(rows)
    print("Wrote " + str(len(rows)) + " cases -> " + out)
    print("Wrote " + str(len(rows)) + " evidence files -> " + SHOW)


if __name__ == "__main__":
    main()
