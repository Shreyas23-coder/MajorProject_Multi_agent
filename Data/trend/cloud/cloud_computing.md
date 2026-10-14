---
topic: Cloud Computing and AWS Cloud Architecture
subjects: [Cloud Computing]
modules: [Cloud Computing Models, AWS Cloud Architecture, Well-Architected Framework]
tags: [Cloud Computing, AWS, Cloud Architecture, SaaS, PaaS, IaaS]
last_reviewed: 2026-10-08
---

## What it is in industry

Cloud computing is a model that gives users convenient, on-demand network access to a shared pool of configurable computing resources such as networks, servers, storage, applications, and services. These resources can be provisioned and released rapidly with minimal management effort or interaction with the cloud service provider.

In industry, this means organizations can obtain computing resources when they need them instead of having to plan and procure all infrastructure in advance. AWS describes cloud computing as a way to replace large upfront infrastructure expenses with lower variable costs that can scale with business requirements. AWS also states that organizations can rapidly provision large numbers of servers and deliver results faster.

The cloud model is built around five essential characteristics:

- **On-demand self-service:** Consumers can provision capabilities such as server time and storage as needed without requiring human interaction with each provider.
- **Broad network access:** Cloud capabilities are available through networks using standard mechanisms and can be accessed by different types of client devices.
- **Resource pooling:** Provider resources are shared among multiple consumers, with physical and virtual resources dynamically assigned according to demand.
- **Rapid elasticity:** Resources can be rapidly increased or reduced as demand changes.
- **Measured service:** Resource usage is monitored, controlled, and reported through metering capabilities, supporting transparency and usage-based charging.

Cloud services are also commonly divided into three service models:

**Software as a Service (SaaS)** provides applications running on cloud infrastructure. Users access the applications through interfaces such as web browsers or program interfaces while having limited control over the underlying infrastructure.

**Platform as a Service (PaaS)** allows consumers to deploy applications created using programming languages, libraries, services, and tools supported by the provider. The provider manages the underlying infrastructure while the consumer controls the deployed applications and relevant configuration.

**Infrastructure as a Service (IaaS)** provides fundamental computing resources such as processing, storage, and networks. Users can deploy operating systems and applications and have greater control over those resources.

Cloud deployment can be organized as **private, community, public, or hybrid cloud**. A private cloud is for the exclusive use of one organization. A community cloud serves a specific group of organizations with shared concerns. A public cloud is provisioned for general public use. A hybrid cloud combines two or more distinct cloud infrastructures and allows them to work together through technology that supports portability.

## How it works in a real system

A practical cloud system starts by identifying the computing resources required by an application or organization. These resources may include processing, storage, networking, and applications.

The cloud provider maintains a pool of physical and virtual resources. According to demand, resources are assigned and reassigned among consumers. Because the resources are available through the network, users can access cloud capabilities from different client platforms.

The next step is provisioning. Instead of waiting weeks or months to acquire physical infrastructure, organizations can provision cloud resources rapidly. AWS explains that this allows businesses to respond more quickly to changing requirements.

Once resources are running, their utilization can be measured. Storage, processing, bandwidth, and other relevant resources can be monitored and reported. This supports the measured-service characteristic of cloud computing.

In an AWS environment, architecture also requires organizations to balance security, availability, performance, efficiency, and cost. The AWS Cloud Adoption Framework helps organizations identify transformation opportunities, evaluate cloud readiness, and build a transformation roadmap.

The AWS Well-Architected Framework provides guidance for building secure, high-performing, resilient, efficient, and sustainable cloud infrastructure. It uses six pillars: **Operational Excellence, Security, Reliability, Performance Efficiency, Cost Optimization, and Sustainability**. Organizations can evaluate their workloads against these practices and improve identified issues.

The framework emphasizes continuous review because the cloud environment is dynamic. A risk that is considered low at one point can become more important when architecture, applications, or the threat landscape changes.

## Real-world examples

**Amazon Web Services (AWS):**  
The provided sources describe AWS as a global cloud platform offering more than 200 cloud services across computing, storage, databases, analytics, networking, developer tools, management, IoT, security, and enterprise applications.

**Organizations using cloud infrastructure:**  
The AWS material states that enterprises, start-ups, small and medium-sized businesses, and public-sector customers can use cloud building blocks to respond quickly to changing business requirements.

**Organizations adopting generative AI on AWS:**  
The source explains that AWS provides a Generative AI Lens within the Well-Architected guidance to support organizations designing and operating generative AI workloads on AWS. It focuses on secure, compliant, and cost-effective production architectures.

## Tools and technologies

**AWS Cloud** — Provides on-demand cloud infrastructure and services across areas such as compute, storage, databases, analytics, networking, security, and enterprise applications.

**AWS Cloud Adoption Framework (AWS CAF)** — Helps identify transformation opportunities, assess cloud readiness, and create a cloud transformation roadmap.

**AWS Well-Architected Framework** — Provides architectural guidance organized around six pillars and helps organizations evaluate and improve workloads.

**AWS Well-Architected Tool** — Used to evaluate workloads against AWS best practices and identify high-, medium-, and low-risk issues.

**AWS Well-Architected Lenses** — Extend Well-Architected guidance to specific technology and industry domains, including generative AI.

**AWS Health** — Provides visibility into AWS resource performance and availability of AWS services and accounts.

**AWS Trusted Advisor** — Supports cost optimization, performance improvement, and identification of security gaps.

**AWS Well-Architected IaC Analyzer** — Automatically assesses Infrastructure as Code templates such as AWS CloudFormation and Terraform against the Well-Architected Framework.

**AWS CloudFormation** — Mentioned as an Infrastructure as Code template technology assessed by the IaC Analyzer.

**Terraform** — Mentioned as another Infrastructure as Code template technology assessed against Well-Architected guidance.

## Case study

The provided AWS material describes cloud adoption at significant scale. It states that AWS can allow organizations to provision hundreds or thousands of servers within minutes rather than planning for and procuring infrastructure weeks or months in advance.

The material also states that AWS provides a highly reliable, scalable, low-cost cloud infrastructure platform serving hundreds of thousands of businesses in **190 countries**.

Another important practical example concerns inefficient resource allocation. Different workloads may have different usage patterns: some may be dormant on weekends, some may operate only a few days each month, and others may have seasonal demand. Over-provisioning resources to avoid performance problems can therefore create unnecessary costs.

The Well-Architected Framework addresses this through practices such as right-sizing, consolidation, cost monitoring, and choosing appropriate cloud pricing models. The source identifies **On-Demand, Reserved Instances, Savings Plans, and Spot Instances** as pricing models that can be considered for cost optimization.

## Common problems in practice

Poorly designed cloud architecture can create hidden costs and operational risks. The source identifies three important areas: **security, availability, and resource efficiency**.

Security problems can affect data, intellectual property, compliance, business goals, revenue, and reputation. Recommended practices include least-privilege access, multi-factor authentication, regular auditing of access policies, encryption of data at rest and in transit, network segmentation, intrusion detection and prevention, automated patch management, continuous monitoring, security alerts, and incident-response planning.

Availability problems can result in downtime, lost productivity, lost revenue, customer dissatisfaction, and possible costs related to failure to meet Service Level Agreements. The framework therefore emphasizes redundancy, automatic failover, distributed systems, automatic scaling, backups, disaster recovery, monitoring, and proactive performance management.

Cost problems can result from allocating more resources than workloads actually require. The framework recommends right-sizing, consolidation, cost-aware architecture, spending analysis, and selecting appropriate pricing models.

## Career roles that use this

The provided sources directly mention **cloud architects** and **Solutions Architects**. The AWS material also refers to technical account managers and AWS Well-Architected Partners in the context of helping organizations conduct AWS CAF and Well-Architected reviews.

Other career roles are **Not stated in the provided sources.**

## Project idea for students

**AWS Well-Architected Cloud Workload Review Project**

Create a small cloud workload and evaluate its architecture using the concepts presented in the sources. The project can focus on the six Well-Architected pillars, especially security, reliability, and cost optimization.

Students can document how resources are provisioned, how demand could require scaling, how access can follow least-privilege principles, how data can be protected, how backups and recovery could be considered, and how resource usage can be monitored. The architecture can then be reviewed using the AWS Well-Architected Tool, with identified risks documented and possible improvements recorded.

This project stays within the concepts explicitly covered in the provided material and gives students practice thinking about cloud architecture as a balance between technical requirements, security, reliability, and cost.

## Sources

* AWS Cloud overview and AWS Cloud Adoption Framework / Well-Architected Framework source text — URL not provided in the supplied source material.
* Cloud computing definition and characteristics source text — URL not provided in the supplied source material.
* https://huggingface.co/chat/settings — This URL appears in the pasted material as a settings link and is not a source for the cloud-computing content.
