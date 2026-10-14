topic: database_scaling
subjects: ["Computer Science", "Database Management"]
modules: ["System Design", "Database Administration"]
tags: ["database", "scaling", "sharding", "replication", "system-design", "cloud-computing"]
last_reviewed: 2026-10-08

---

## What it is in industry

Database scaling is the process of increasing a database's capacity to handle more data, more users, and higher traffic without slowing down or crashing. As applications grow, a single database server eventually reaches its limits. 

In the industry, there are two main ways to solve this:
1. **Vertical Scaling (Scaling Up):** Adding more power (like CPU, RAM, or storage) to a single existing server. It is simple to do but has a physical limit, as there is a maximum size for any single machine.
2. **Horizontal Scaling (Scaling Out):** Adding more machines (servers) to share the workload. This is considered "infinitely scalable" because you can keep adding servers as needed, though it introduces more complexity to the system.

## How it works in a real system

When a company scales a database in production, it typically follows these practical steps:

1. **Start with Vertical Scaling:** For early-stage applications, engineers simply upgrade the server's hardware. The application does not need to change, making this a low-risk first step.
2. **Add Read Replicas:** As read traffic (like users viewing profiles) grows faster than write traffic (like users creating posts), engineers create read-only copies of the main database. The primary database handles all updates, while the replicas handle the heavy reading workload.
3. **Implement Sharding:** When the total amount of data becomes too large for one server, the database is split into smaller, manageable pieces called "shards." For example, user data might be split by geographic region. Each shard lives on a different server, spreading the storage and processing load.
4. **Use Connection Pooling:** To prevent the database from being overwhelmed by too many simultaneous connections, a proxy server is placed between the application and the database. It reuses existing connections instead of creating a new one for every request.

## Real-world examples

**Amazon Web Services (AWS):**
AWS allows developers to vertically scale Amazon RDS instances by simply selecting a larger instance type with more CPU and memory. For horizontal scaling, AWS provides "read replicas" to offload read traffic and "RDS Proxy" to manage and pool hundreds of thousands of database connections efficiently.

**MongoDB:**
MongoDB handles horizontal scaling through a built-in method called sharding. It automatically divides large datasets into smaller chunks and distributes them across multiple machines. It also uses replication by default, keeping backup copies of data to ensure the system stays online if a machine fails.

**Meta (Facebook):**
Meta uses a custom internal platform called "Shard Manager" to scale its services. Because hashing data across servers can be inflexible, Meta explicitly partitions data into shards. Shard Manager automates failover, load balancing, and shard scaling across hundreds of thousands of servers for products like Facebook, Messenger, and Instagram.

## Tools and technologies

* **Read Replicas:** Read-only copies of a primary database. They are used to handle heavy read traffic and improve application performance.
* **Sharding:** The practice of splitting a large database into smaller pieces (shards) distributed across multiple servers to increase total storage and processing capacity.
* **Replica Sets:** A group of database instances that maintain the same data set. If the primary instance fails, a replica can automatically take over, ensuring high availability.
* **Database Proxy (e.g., AWS RDS Proxy):** A tool that sits between the application and the database to pool and share connections, reducing stress on database memory and CPU.
* **Shard Manager:** An orchestration platform that automates the complex tasks of moving shards, balancing loads, and handling server failures in a sharded environment.

## Case study

**Meta’s Massively Sharded MySQL Deployment**
Meta runs one of the largest MySQL database deployments in the world, powering the social graph, Messaging, Ads, and Feed. To handle petabytes of data, the system is massively sharded and geo-replicated across multiple continents, containing millions of shards. 

Previously, Meta relied on a semisynchronous replication protocol, which required complex external automation scripts to handle failovers and membership changes. To improve reliability, Meta developed and integrated "MySQL Raft," a consensus engine that makes MySQL a true distributed system. This change moved the control plane directly inside the database server. The result was provable safety, significantly faster failover times, and operational simplicity, all while maintaining high write performance.

## Common problems in practice

* **Hardware Limits:** Vertical scaling eventually hits a ceiling. You cannot upgrade a server beyond the largest machine a cloud provider offers, and migrating to a larger machine can cause service downtime.
* **Application Complexity:** Horizontal scaling often requires rewriting application code. Developers must add logic to route queries to the correct shard or direct reads to replicas.
* **Uneven Data Distribution:** If data is not split evenly across shards (a problem known as "hotspotting"), one server might become overloaded while others sit idle.
* **Operational Overhead:** Managing hundreds of database servers requires robust automation. Without tools to handle load balancing and automatic failover, maintenance becomes a major burden for engineering teams.

## Career roles that use this

* **Database Administrator (DBA):** Monitors database performance, plans scaling strategies, and manages backups, replication, and failover procedures.
* **Backend Engineer:** Designs the application architecture to ensure it can correctly route traffic to read replicas and interact with sharded databases.
* **Site Reliability Engineer (SRE):** Builds and maintains automation tools (like Meta's Shard Manager) to ensure databases remain stable, balanced, and available during traffic spikes or hardware failures.

## Project idea for students

**Build a Simple Read-Replica Router Simulation**
Create a basic application with one primary database (for writing data, like adding a new user) and two read-only replica databases (for reading data, like viewing a user profile). Write a simple script or API that sends all "write" requests strictly to the primary database, but randomly distributes "read" requests across the two replicas. This hands-on project demonstrates how horizontal scaling reduces the load on a single database and improves overall system responsiveness.

## Sources

* MongoDB — A Guide To Horizontal Vs Vertical Scaling — https://www.mongodb.com/resources/basics/horizontal-vs-vertical-scaling — Reviewed: 2026-10-08
* AWS — Scaling Your Amazon RDS Instance Vertically and Horizontally — https://aws.amazon.com/blogs/database/scaling-your-amazon-rds-instance-vertically-and-horizontally/ — Reviewed: 2026-10-08
* Meta Engineering — Scaling services with Shard Manager — https://engineering.fb.com/2020/08/24/production-engineering/scaling-services-with-shard-manager/ — Reviewed: 2026-10-08
* Meta Engineering — Building and deploying MySQL Raft at Meta — https://engineering.fb.com/2023/05/16/data-infrastructure/mysql-raft-meta/ — Reviewed: 2026-10-08