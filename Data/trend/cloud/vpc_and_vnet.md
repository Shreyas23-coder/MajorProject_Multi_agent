topic: VPC and VNet
subjects: [Cloud Computing, Computer Networks]
modules: [Cloud Networking]
tags: [VPC, VNet, cloud networking, subnets, routing, network security]
last_reviewed: 2026-10-08

## What it is in industry

A **Virtual Private Cloud (VPC)** or **Virtual Network (VNet)** is a private, logically isolated network created inside a cloud platform. It gives an organization a controlled networking space where cloud resources can communicate with each other, with the internet, and, when configured, with on-premises networks.[1][2][3]

Cloud networks are important in industry because applications usually contain different components that should not all be exposed directly to the public internet. A network can be divided into **subnets**, traffic can be controlled with **firewall or security rules**, and routing can determine where packets should go.[1][2][3]

One important difference is the network scope. In AWS, a subnet must stay inside one Availability Zone.[4] In Google Cloud, the VPC network itself is global while its subnets are regional.[5] In Azure, a virtual network is scoped to a region/location, and its subnets span the availability zones in that region.[3][6]

## How it works in a real system

A typical cloud network can be understood as a sequence:

1. **Create the virtual network**
   - In AWS, create an Amazon VPC.
   - In Google Cloud, create a VPC network.
   - In Azure, create a VNet.[1][2][3]

2. **Choose an IP address range**
   - The network and its subnets use IP address ranges, normally expressed with CIDR notation such as `10.0.0.0/16`.
   - Address planning matters because networks that need to communicate should not use overlapping ranges. AWS specifically recommends avoiding overlap with existing networks.[7]

3. **Create subnets**
   - A subnet is a smaller IP range inside the virtual network.
   - Organizations can use different subnets for different parts of an application, such as web-facing resources and application or database resources.[4][8]
   - AWS examples commonly place public and private subnets across multiple Availability Zones for resilience.[9]

4. **Control routing**
   - A **route table** contains rules that tell network traffic where to go.
   - In AWS, each subnet is associated with a route table.[10]
   - Google Cloud uses routes to define paths to destinations inside or outside the VPC.[11]
   - Azure can use route tables to control traffic from subnets to other networks.[8]

5. **Provide connectivity**
   - An internet gateway can connect an AWS VPC to the internet.[1]
   - AWS NAT gateways can allow resources in private subnets to make outbound connections without accepting unsolicited inbound connections.[12]
   - Google Cloud can provide internet access through routes plus an external IP address or Cloud NAT.[2]
   - Azure supports internet connectivity and private connectivity options such as Private Link and VPN-based connectivity.[3][13]

6. **Apply security controls**
   - AWS uses **security groups** for resource-level traffic control and **network ACLs** for subnet-level control.[14]
   - Google Cloud provides distributed VPC firewall rules that can allow or deny traffic to and from VM instances.[15]
   - Azure uses **Network Security Groups (NSGs)** to allow or deny inbound and outbound traffic for subnets or network interfaces.[16]

7. **Connect other networks when required**
   - AWS supports VPC peering and VPN connectivity to other VPCs or on-premises networks.[17][18]
   - Google Cloud supports VPC Network Peering, Cloud VPN, and Cloud Interconnect.[2]
   - Azure supports VNet peering and VPN Gateway/ExpressRoute connectivity for broader network designs.[19]


## Real-world examples

**Amazon Web Services (AWS):** Amazon VPC provides a logically isolated network for AWS resources, using subnets, routes, gateways, and security controls.[1][9][14]

**Google Cloud:** Google Cloud VPC provides networking for Compute Engine, Google Kubernetes Engine, and serverless workloads. VPC networks are global and subnets are regional.[2][5]

**Microsoft Azure:** Azure Virtual Network provides private networking for Azure resources and supports internet, on-premises, peering, VPN, and private connectivity scenarios.[3][19]

## Tools and technologies

| Tool / technology | Provider | Role |
|---|---|---|
| Amazon VPC | AWS | Creates the isolated virtual network.[1] |
| Subnets | AWS / Google Cloud / Azure | Divide a virtual network into smaller IP ranges for resource placement and segmentation.[4][5][8] |
| Route tables / routes | All three | Decide where network traffic should be sent.[10][11][8] |
| Internet Gateway | AWS | Provides internet connectivity for supported VPC traffic.[1] |
| NAT Gateway / Cloud NAT / NAT | AWS / Google Cloud / Azure | Supports outbound connectivity without requiring direct public access to every private resource.[12][2][13] |
| Security Groups | AWS | Resource-level inbound and outbound traffic control.[14] |
| Network ACLs | AWS | Subnet-level allow/deny traffic control.[14] |
| VPC Firewall Rules | Google Cloud | Distributed firewall controls for VM traffic.[15] |
| Network Security Groups (NSGs) | Azure | Allow or deny inbound and outbound traffic for selected resources, subnets, or network interfaces.[16] |
| VPC Peering | AWS / Google Cloud | Connects separate VPC networks privately.[17][2] |
| VNet Peering | Azure | Connects Azure virtual networks privately over the Azure backbone.[19] |
| VPN | AWS / Google Cloud / Azure | Connects cloud networks to other networks such as on-premises environments.[18][2][19] |

## Case study

**AWS production-style VPC with public and private subnets**

AWS provides a tutorial for creating a production-oriented VPC using two Availability Zones. The design places an Application Load Balancer and NAT gateways in public subnets, while application servers run in private subnets. The servers receive requests through the load balancer and can make outbound internet connections through NAT gateways.[9]

The architecture can be understood as:

```text
Internet
   |
Load Balancer
   |
Public Subnets
   |
Private Application Subnets
   |
Application Servers
   |
NAT Gateway -> Internet
```

The main industry lesson is **segmentation**. Public-facing and internal components can use different access patterns. The example also uses two Availability Zones and a NAT gateway in each to improve resiliency.[9]

## Common problems in practice

**Overlapping IP address ranges:**  
Network address ranges must be planned carefully. Overlapping ranges can create problems when separate networks need to communicate. AWS recommends ensuring that VPC ranges do not overlap with existing networks.[7] Azure also recommends avoiding overlapping address spaces when planning virtual networks.[20]

**Incorrect routing:**  
A resource may be running correctly but still be unreachable because the route table or custom route sends traffic to the wrong destination. AWS and Google Cloud both document route tables/routes as central parts of traffic forwarding.[10][11]

**Overly open or restrictive security rules:**  
A rule that is too open can expose resources unnecessarily, while a rule that is too restrictive can break application communication. AWS security groups and network ACLs, Google Cloud firewall rules, and Azure NSGs are all used to control traffic.[14][15][16]

**Unclear subnet design:**  
Poor segmentation can make network administration harder. Cloud providers document using subnets to organize resources and control their connectivity.[4][8]

**Connectivity across networks:**  
Connecting VPCs/VNets or linking cloud environments to on-premises networks requires correct peering, VPN, dedicated connectivity, and routing configuration.[17][18][19]

## Career roles that use this

Not stated in the provided sources.

## Project idea for students

**Project: Design a three-tier cloud network**

Create a simple cloud network design with:

- One virtual network (VPC/VNet).
- Separate **public** and **private** subnets.
- A route table for traffic control.
- Security controls using AWS Security Groups, Google Cloud VPC Firewall Rules, or Azure NSGs.
- Internet connectivity for the public part.
- Outbound-only connectivity for a private subnet using the cloud provider's NAT capability where supported.

The goal is to draw the architecture, define IP ranges, show routes, and explain allowed and blocked traffic.[9][10][15][16]

## Sources

* AWS — What is Amazon VPC? — https://docs.aws.amazon.com/vpc/latest/userguide/what-is-amazon-vpc.html — Reviewed: 2026-10-08
* AWS — How Amazon VPC works — https://docs.aws.amazon.com/vpc/latest/userguide/how-it-works.html — Reviewed: 2026-10-08
* AWS — Subnets for your VPC — https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html — Reviewed: 2026-10-08
* AWS — Configure route tables — https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html — Reviewed: 2026-10-08
* AWS — Create a VPC with private subnets and NAT gateways using AWS CLI — https://docs.aws.amazon.com/vpc/latest/userguide/create-a-vpc-with-private-subnets-and-nat-gateways-using-aws-cli.html — Reviewed: 2026-10-08
* AWS — Connect VPCs using VPC peering — https://docs.aws.amazon.com/vpc/latest/userguide/vpc-peering.html — Reviewed: 2026-10-08
* AWS — Connect to the internet or other networks using NAT devices — https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat.html — Reviewed: 2026-10-08
* AWS — Ensure internetwork traffic privacy in Amazon VPC — https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Security.html — Reviewed: 2026-10-08
* AWS — Plan your VPC — https://docs.aws.amazon.com/vpc/latest/userguide/vpc-getting-started.html — Reviewed: 2026-10-08
* Google Cloud — Virtual Private Cloud documentation — https://docs.cloud.google.com/vpc/docs — Reviewed: 2026-10-08
* Google Cloud — VPC networks — https://docs.cloud.google.com/vpc/docs/vpc — Reviewed: 2026-10-08
* Google Cloud — Subnets — https://docs.cloud.google.com/vpc/docs/subnets — Reviewed: 2026-10-08
* Google Cloud — Routes — https://docs.cloud.google.com/vpc/docs/routes — Reviewed: 2026-10-08
* Google Cloud — VPC firewall rules — https://docs.cloud.google.com/firewall/docs/firewalls — Reviewed: 2026-10-08
* Microsoft Learn — What is Azure Virtual Network? — https://learn.microsoft.com/en-us/azure/virtual-network/virtual-networks-overview — Reviewed: 2026-10-08
* Microsoft Learn — Virtual networks and virtual machines in Azure — https://learn.microsoft.com/en-us/azure/virtual-network/network-overview — Reviewed: 2026-10-08
* Microsoft Learn — Add, change, or delete a subnet — https://learn.microsoft.com/en-us/azure/virtual-network/virtual-network-manage-subnet — Reviewed: 2026-10-08
* Microsoft Learn — Create, change, or delete Azure Virtual Network Peering — https://learn.microsoft.com/en-us/azure/virtual-network/virtual-network-manage-peering — Reviewed: 2026-10-08
* Microsoft Learn — Plan Azure virtual networks — https://learn.microsoft.com/en-us/azure/virtual-network/virtual-networks-nsg — Reviewed: 2026-10-08
* Microsoft Learn — Azure network security overview — https://learn.microsoft.com/en-us/azure/security/fundamentals/network-overview — Reviewed: 2026-10-08
* Microsoft Learn — Azure Virtual Network Concepts and Best Practices — https://learn.microsoft.com/en-us/azure/virtual-network/concepts-and-best-practices — Reviewed: 2026-10-08
