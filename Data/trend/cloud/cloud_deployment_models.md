---
topic: Cloud deployment models and deployment archetypes
subjects: [Cloud Computing]
modules: [Cloud Deployment Models, Cloud Deployment Archetypes]
tags: [cloud-computing, private-cloud, public-cloud, hybrid-cloud, Google-Cloud, high-availability]
last_reviewed: 2026-10-08
--------------

## What it is in industry

Cloud deployment is about **where cloud infrastructure runs, who can use it, and how application components are distributed**.

For students, the easiest way to start is with the four deployment models described in the source:

| Deployment model | Simple meaning | Main idea |
|---|---|---|
| **Private cloud** | Cloud infrastructure for one organization | Used exclusively by a single organization and may support multiple business units. |
| **Public cloud** | Cloud infrastructure available for general public use | The infrastructure is provisioned for open use by the general public. |
| **Community cloud** | Cloud infrastructure shared by a specific group of organizations | Designed for organizations with shared concerns such as security, policies, mission, or compliance. |
| **Hybrid cloud** | A combination of different cloud environments | Two or more distinct cloud infrastructures are connected so that data and applications can be moved or used across them. |

A useful student distinction is:

- **Private = one organization**
- **Public = open use**
- **Community = a specific group with shared concerns**
- **Hybrid = a combination of separate cloud environments**

The provided Google Cloud sources then go one step further. They describe **deployment archetypes**, which explain how an application is placed across cloud zones, regions, multiple regions, or a cloud-and-on-premises environment.

These choices affect practical concerns such as **availability, recovery from outages, latency, data residency, cost, and operational complexity**.

## How it works in a real system

### 1. Start with the deployment model

The deployment model describes the broad environment in which the infrastructure exists.

A **private cloud** is dedicated to one organization. It can be owned, managed, and operated by that organization, a third party, or a combination, and it can exist on-premises or off-premises.

A **public cloud** is intended for open use by the general public. The source states that it is operated by a business, academic organization, government organization, or combination of these and exists on the cloud provider's premises.

A **community cloud** is dedicated to a particular community of consumers from organizations that share concerns such as mission, security requirements, policy, or compliance considerations.

A **hybrid cloud** connects two or more distinct cloud infrastructures. The environments remain separate but are connected using standardized or proprietary technology that enables capabilities such as **data and application portability**.

### 2. Choose how the application is distributed

The Google Cloud source describes several deployment archetypes.

#### Zonal deployment

The application runs in **one Google Cloud zone**.

This can be useful for:

- Development and test environments.
- Applications that can tolerate downtime.
- Applications that need low-latency and high-bandwidth communication between components.
- Migration of commodity on-premises workloads.
- License-restricted software where running multiple instances is too expensive or not permitted.

The main weakness is availability. If the zone becomes unavailable and there is no failover zone, the application cannot serve requests.

A dual-zone design can add a **passive replica** in another zone. During an outage, the standby database can be promoted and traffic can be redirected to the frontend in the failover zone.

#### Regional deployment

The application runs in **two or more zones within one Google Cloud region**.

The source describes frontend and backend components running independently across zones, with application data replicated across the zones. Load balancers distribute traffic between application components.

If one zone fails, the application can continue running in the remaining zones when enough capacity is available. The database can fail over to a replica in another zone.

This model is suitable when an application needs protection from zone outages but can tolerate some downtime from a full region outage.

It can also help with:

- Low latency for users concentrated in one geographic area.
- Low-latency networking between application components in the same region.
- Data residency and operational sovereignty requirements.

#### Multi-regional deployment

The application runs in **two or more Google Cloud regions**, and application data is replicated between regions.

User traffic is directed using **DNS routing policies**. If one region becomes unavailable, traffic can be sent to another region.

The source says:

- **Synchronous replication** can be required when a workload needs a low recovery point objective or strong cross-region consistency.
- **Asynchronous replication** can be used otherwise.

This architecture is appropriate for business-critical applications where high availability and protection against regional outages are important.

Its disadvantages include increased resource costs, cross-location network traffic, and greater operational complexity.

#### Global deployment

A global deployment spreads an application across multiple Google Cloud regions around the world.

A **global anycast load balancer** distributes traffic to an appropriate region. The source describes a synchronously replicated database that is available across regions. Other components, such as a cache and object store, can also be global.

Traffic can be distributed according to factors such as:

- Availability.
- Capacity.
- Geographical proximity to the user.

This model is intended for applications serving a global audience that need high availability and robustness against outages in multiple regions.

The trade-off is that globally distributed systems can have higher storage and networking costs and can be more complex to operate.

#### Hybrid deployment

In the Google Cloud hybrid archetype, **some parts of the application run in Google Cloud and other parts run on-premises**.

The source gives several patterns:

1. **Disaster recovery:** Back up an on-premises application to Google Cloud and maintain a cloud replica.
2. **On-premises development:** Keep development environments on-premises and use a CI/CD pipeline to send updates to the cloud.
3. **Cloud capabilities for on-premises applications:** Use cloud storage, AI and ML, big data, analytics, BigQuery, or cloud bursting with an on-premises application.
4. **Tiered hybrid topology:** Put the frontend in Google Cloud and keep the backend on-premises, or use the reverse arrangement.

The network connection between on-premises infrastructure and Google Cloud needs to be **reliable and secure**.

## Real-world examples

**Google Cloud:**

The provided sources describe Google Cloud deployment architectures for applications that need different levels of availability, geographic distribution, latency, compliance support, and disaster recovery.

**On-premises applications using Google Cloud:**

The sources describe using Google Cloud as a disaster recovery location, as a place for development-to-cloud deployment, and as an extension for storage, AI and ML, big data, analytics, and cloud bursting.

**Company/Organization examples from the provided source:**

Not stated beyond the Google Cloud platform and the organizations/applications described in the architecture examples.

## Tools and technologies

Only technologies explicitly mentioned in the provided sources are included.

| Technology | Role described in the sources |
|---|---|
| **Google Cloud** | Cloud platform used in the deployment archetypes. |
| **Compute Engine VMs** | Used in the cited reference architectures for zonal, regional, multi-regional, and global deployments. |
| **Load balancer** | Routes user or application traffic to appropriate components. |
| **Internal load balancer** | Sends traffic from frontend components to backend components in the regional architecture. |
| **DNS routing policies** | Used to route traffic to the appropriate region or failover location. |
| **Global anycast load balancer** | Distributes incoming traffic to an appropriate region in the global architecture. |
| **BigQuery** | Used for cloud-based data warehouse and analytics processing on data ingested from on-premises sources. |
| **CI/CD pipeline** | Used to push updates from an on-premises development environment to the cloud. |
| **Spanner with multi-region configuration** | Given as an example of a database that can be synchronously replicated and available across regions. |
| **Cloud storage** | Mentioned as a cloud capability that can be used by on-premises applications. |
| **AI and ML** | Mentioned as cloud capabilities that can process data generated by on-premises applications. |
| **CDN** | Mentioned as a possible frontend capability in a tiered hybrid topology. |
| **DDoS protection** | Mentioned as a possible frontend capability in a tiered hybrid topology. |
| **Anycast** | Used as part of the global traffic-distribution approach described by the source. |
| **Cloud bursting** | Used to handle overflow traffic when on-premises application load reaches peak capacity. |

## Case study

### Example: Regional deployment

A regional application can run across multiple zones in one Google Cloud region.

The source describes a topology where:

1. Frontend and backend components run independently in multiple zones.
2. An external load balancer sends user requests to a frontend.
3. An internal load balancer sends traffic from the frontend to backend components.
4. Application data is replicated across zones.
5. If a zone outage occurs, the database can fail over to another zone.

This design is therefore more robust against **zone outages** than a single-zone design.

However, the same regional architecture is not automatically protected against a complete **region outage**. For that level of recovery, the source describes maintaining a passive replica in another region and using DNS routing policies to direct traffic to it during an outage.

### Example: Hybrid disaster recovery

For a mission-critical application running on-premises, the source describes backing up data to Google Cloud and maintaining a cloud replica.

The required backup frequency and whether the replica should be active or passive depend on the application's **RTO** and **RPO**. When the on-premises application becomes unavailable because of a planned or unplanned event, the cloud replica can be activated to restore production service.

## Common problems in practice

The sources identify several challenges that students should understand:

- **Single-zone failure:** A single-zone application cannot serve requests during a zone outage if no failover exists.
- **Regional outage:** A regional deployment protects against zone outages but not against a full regional outage.
- **Higher resource cost:** Multi-zone and multi-regional architectures usually require additional resources.
- **Network costs:** Multi-regional and global systems can generate significant cross-location network traffic.
- **Operational complexity:** The more locations and redundant resources an architecture uses, the more complex it can be to manage.
- **Hybrid connectivity:** The connection between on-premises systems and the cloud must be reliable and secure.
- **Hybrid setup effort:** Hybrid systems require resources to be managed consistently in both environments.
- **Redundant storage and resources:** Hybrid deployments can cost more when data or resources are maintained both on-premises and in the cloud.
- **Global configuration risk:** Global resources must be carefully managed so they do not become single points of failure.
- **Region-specific limitations:** An architecture should consider the downtime that may occur during region outages and the requirements for data residency or operational sovereignty.

## Career roles that use this

Not stated in the provided sources.

## Project idea for students

### Student project: Compare cloud deployment architectures

Build a small application deployment design and compare how it would work as:

**1. Zonal → 2. Regional → 3. Multi-regional → 4. Global → 5. Hybrid**

For each design, document:

- Where the application runs.
- How traffic is routed.
- What happens during a zone or region outage.
- How data is replicated.
- What the main cost or complexity trade-off is.
- Why the architecture would or would not be appropriate for the stated use cases in the sources.

For the hybrid version, place part of the application on-premises and part in Google Cloud, following the hybrid patterns described in the source.

This keeps the project focused on the deployment concepts and technologies explicitly described in the provided material.

## AWS Cloud Deployments and Microsoft Azure

Not stated in the provided sources.

To add **AWS Cloud deployment models/archetypes** and **Microsoft Azure deployment models/archetypes** while following the source-only rule, their source text and URLs would need to be provided. Adding facts about AWS or Azure from outside these supplied sources would violate the requirement to use only the provided material.

## Sources

* https://docs.cloud.google.com/architecture/deployment-archetypes
* https://docs.cloud.google.com/docs/geography-and-regions
* https://docs.cloud.google.com/architecture/single-zone-deployment-compute-engine
* https://docs.cloud.google.com/architecture/regional-deployment-compute-engine
* https://docs.cloud.google.com/architecture/multiregional-vms
* https://docs.cloud.google.com/architecture/global-deployment-compute-engine-spanner
* https://docs.cloud.google.com/architecture/hybrid-multicloud-patterns
* https://docs.cloud.google.com/network-connectivity/docs/how-to/choose-product
* https://docs.cloud.google.com/bigquery/docs/introduction
* https://docs.cloud.google.com/dns/docs/policies-overview
* https://cloudsovereignty.withgoogle.com/
* https://cloud.google.com/products/ai
