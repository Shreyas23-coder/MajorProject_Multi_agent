topic: Enterprise LAN and WAN in practice
subjects: [Computer Networks, Cloud Computing, Information Technology]
modules: [Network Fundamentals, Enterprise Networking, Hybrid Cloud]
tags: [LAN, WAN, campus network, branch office, SD-WAN, VPN, hybrid cloud, Direct Connect]
last_reviewed: 2026-10-13

## What it is in industry

Organizations use LANs to connect devices at a local site such as an office or campus. They use WAN links and WAN routing to connect separate branches, central offices, data centers, and cloud networks. A business commonly uses both: local traffic stays on the site LAN, while traffic for another site or cloud service crosses a WAN or an internet-based secure connection.

## How it works in a real system

- At a branch office, user devices connect through the local LAN. A WAN edge device routes traffic for other sites or services outside that LAN.
- A company can connect an on-premises network to a cloud VPC with a site-to-site IPsec VPN over the internet, or use a dedicated connection such as AWS Direct Connect when it needs a private, more consistent network path.
- A transit gateway can act as a central routing hub between on-premises networks and multiple cloud VPCs.
- For cloud services, an enterprise may use SD-WAN at branch offices to send selected traffic toward a nearby cloud service entry point instead of routing every request through a central office.

## Real-world examples

- Microsoft documents a traditional enterprise design where branch offices connect to a central office using WAN devices and a WAN backbone. Its optimized Microsoft 365 design uses SD-WAN devices and local branch internet access to route trusted service traffic to a nearby Microsoft network front door.
- AWS documents site-to-site VPN and Direct Connect as ways to connect on-premises sites to VPCs. Transit Gateway can centralize routing between connected networks.

## Tools and technologies

LAN switches, WAN edge routers, SD-WAN devices, IPsec site-to-site VPN, AWS Direct Connect, and transit gateways are examples of equipment and services used in these designs. The appropriate choice depends on connectivity, security, latency, availability, and cost requirements.

## Project idea for students

Draw a small enterprise network with two office LANs and one cloud VPC. Label the LAN switches, WAN edge routers, an IPsec VPN or dedicated cloud link, and the routes between sites. Explain which traffic stays local and which traffic crosses the WAN.

## Sources

- Microsoft Learn — Optimal networking for Microsoft 365 for enterprise tenants — https://learn.microsoft.com/en-us/previous-versions/microsoft-365/solutions/tenant-management-networking?view=o365-worldwide — Reviewed: 2026-10-13
- AWS — Hybrid network connections — https://docs.aws.amazon.com/whitepapers/latest/hybrid-connectivity/hybrid-network-connections.html — Reviewed: 2026-10-13
- AWS Prescriptive Guidance — Networking integration — https://docs.aws.amazon.com/prescriptive-guidance/latest/designing-control-tower-landing-zone/networking.html — Reviewed: 2026-10-13
- Cisco — Design Zone for Branch/WAN — https://www.cisco.com/c/en/us/solutions/enterprise/design-zone-branch-wan/design-guide-listing.html — Reviewed: 2026-10-13
