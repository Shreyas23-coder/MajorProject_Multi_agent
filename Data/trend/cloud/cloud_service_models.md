---
topic: Cloud Service Models
subjects: [Cloud Computing]
modules: [Cloud Service Models]
tags: [IaaS, PaaS, SaaS, cloud-computing, AWS]
last_reviewed: 2026-10-08
---

## What it is in industry

Cloud service models describe **how much of the computing environment the cloud provider manages and how much the customer manages**.

For students, the easiest way to understand the three main models is:

| Model | Simple meaning | What you mainly do |
|---|---|---|
| **IaaS** | Rent cloud infrastructure | Configure infrastructure and manage the operating system, applications, and data. |
| **PaaS** | Use a ready-made cloud platform for building and running applications | Write, deploy, and manage your application and its data without managing the underlying infrastructure. |
| **SaaS** | Use a complete cloud application | Use the software; the provider manages the application and underlying environment. |

A simple way to remember them is:

- **IaaS:** You manage more.
- **PaaS:** The provider manages the platform, so you focus on your application.
- **SaaS:** The provider manages almost the entire application stack, so you mainly use the software.

### Infrastructure as a Service (IaaS)

IaaS delivers IT infrastructure such as **compute, storage, and network resources over the internet**, generally on a pay-as-you-go basis.

Customers request and configure the resources needed for applications and IT systems. The customer is responsible for deploying, maintaining, and supporting applications, while the IaaS provider maintains the physical infrastructure.

This gives organizations flexibility and control over IT resources without requiring them to maintain the physical infrastructure themselves.

The IaaS example describes an e-commerce application whose traffic becomes **three times higher during the holiday season**. Instead of purchasing additional physical servers that could remain unused after the peak period, IaaS allows the organization to obtain infrastructure on a pay-as-you-go basis.

### Platform as a Service (PaaS)

PaaS provides a **cloud platform for developing, deploying, running, and managing applications**. The provider manages the underlying infrastructure and the software platform needed for application development, while the developer focuses mainly on application code and application data.

Think of PaaS as the middle layer between IaaS and SaaS:

- With **IaaS**, you get the infrastructure building blocks and take responsibility for much of the software stack.
- With **PaaS**, the provider manages the infrastructure and development platform, allowing you to concentrate on building and deploying the application.
- With **SaaS**, the provider delivers the complete application for end users.

A PaaS environment can include the cloud infrastructure plus software such as **operating systems, frameworks, software development kits, libraries, and development tools**. PaaS environments can be accessed through graphical interfaces, command-line interfaces, APIs, or combinations of these.

### Why organizations use PaaS

PaaS reduces the amount of infrastructure work that developers need to perform. Developers do not need to build and maintain the underlying hardware and operating-system environment before they can start working on an application. This can make application development and deployment faster and lets teams spend more time on application code.

PaaS is especially useful when a team wants to **build, test, deploy, run, and scale applications** without directly managing the underlying infrastructure.

Examples of PaaS offerings include **AWS Elastic Beanstalk, Google App Engine, Google Cloud Run, and Azure App Service**.

### Software as a Service (SaaS)

SaaS delivers applications directly to end users, commonly through an internet browser.

The SaaS vendor hosts and maintains the application and its underlying infrastructure, so customers mainly focus on using the software. SaaS commonly uses subscription or pay-as-you-use pricing.

The vendor can host applications and data on its own servers and databases or use a third-party cloud provider. The vendor also manages platforms, operating systems, and middleware.

After subscribing, users receive application access through registration and login, commonly using a web browser.

SaaS commonly uses a **multi-tenant model**, where a single version of the SaaS solution is hosted and provided to individual subscribers.

A **Service Level Agreement (SLA)** defines the terms and conditions of the SaaS service. It can cover uptime, security, support, automatic updates, and customer responsibilities. An SLA can also confirm data ownership and the customer's right to retrieve data.

## How it works in a real system

### IaaS

IaaS works using **virtualization**. The customer selects the required infrastructure type and configuration, and the provider creates virtualized versions of the underlying infrastructure.

IaaS resources are grouped into three broad areas:

**Compute**
Compute resources include **CPUs, GPUs, and RAM**, provided through virtual machines or cloud instances.

**Storage**
Storage is typically categorized into:
- **Block storage** - stores data in blocks.
- **File storage** - stores data as files.
- **Object storage** - stores data as objects.

**Networking**
Networking resources include **routers, switches, and load balancers**, with networking functions virtualized in software.

IaaS providers can also provide capabilities for viewing logs, monitoring performance, applying consistent security measures, and automating tasks such as backup and load balancing.

### PaaS

A typical PaaS workflow can be understood in five steps:

1. **Create the application:** The developer writes application code using the supported development tools, frameworks, or libraries.
2. **Connect required services:** The application can use the platform's supported runtime, storage, databases, networking, or other services as provided by the PaaS environment.
3. **Deploy the application:** The developer sends the application to the PaaS platform rather than manually setting up the underlying servers and operating systems.
4. **Run the application:** The PaaS provider operates the underlying infrastructure and platform required to run the application.
5. **Scale and maintain the application environment:** Depending on the PaaS service, the platform can handle infrastructure-related operational work so developers can focus more on the application itself.

The important responsibility boundary is:

| Area | IaaS | PaaS | SaaS |
|---|---|---|---|
| Physical infrastructure | Provider | Provider | Provider |
| Basic infrastructure | Provider | Provider | Provider |
| Operating system | Customer | Provider | Provider |
| Development platform/runtime | Customer | Provider | Provider |
| Application | Customer | Customer | Provider |
| Application data | Customer | Customer | Provider-managed service |
| Main customer activity | Manage infrastructure and software | Build and deploy applications | Use the application |

The exact responsibility boundary can vary by service, but this table gives students the central idea behind the three models. The IaaS, PaaS, and SaaS distinction is fundamentally about **which parts of the computing stack the customer manages versus the service provider**.

### SaaS

A typical SaaS flow includes:

1. The vendor hosts the application and underlying infrastructure.
2. The customer subscribes to the service.
3. The user registers and logs in.
4. The application is accessed, commonly through a web browser.
5. The vendor manages the platform, operating system, middleware, application infrastructure, and application.
6. The SLA defines service expectations and responsibilities.

## Real-world examples

**Amazon Web Services (AWS):**  
AWS serves as a prominent provider context for IaaS and SaaS. AWS also describes PaaS as a model where the provider manages the underlying infrastructure while customers focus on deploying and managing applications, highlighting **Elastic Beanstalk** as a PaaS-oriented service.

**Google Cloud:**  
Google Cloud describes PaaS as a cloud environment containing the infrastructure, software features, and tools needed for application development. Its examples include **Cloud Run** and **App Engine**.

**Microsoft Azure:**  
Azure App Service is described by Microsoft as a **fully managed platform as a service (PaaS)** for building, deploying, and scaling web applications and APIs.

**E-commerce company:**  
An e-commerce application whose traffic becomes **three times higher during the holiday season** illustrates the need for infrastructure that can dynamically respond to changing demand via IaaS.

**SaaS applications:**  
Common SaaS application types include CRM, ERP, email marketing, accounting, human resources, security, collaboration, document editing, communication, and contact center software.

## Tools and technologies

| Technology / service | Role |
|---|---|
| **AWS** | Cloud provider context for IaaS, PaaS, and SaaS solutions. |
| **Virtualization** | Used to create virtualized IaaS resources. |
| **Virtual machines / cloud instances** | Used for IaaS compute. |
| **CPUs, GPUs, and RAM** | Compute resources provided through IaaS. |
| **Block storage** | IaaS storage that stores data in blocks. |
| **File storage** | IaaS storage that stores data as files. |
| **Object storage** | IaaS storage that stores data as objects. |
| **Routers, switches, and load balancers** | Networking resources described for IaaS. |
| **Operating systems** | Part of the platform managed by the provider in PaaS and SaaS models. |
| **Frameworks, SDKs, and libraries** | Development-platform components supplied by PaaS. |
| **APIs / CLI / GUI** | Interfaces used to work with a PaaS environment. |
| **AWS Elastic Beanstalk** | AWS PaaS-oriented service. |
| **Google App Engine** | Google Cloud PaaS example. |
| **Google Cloud Run** | Google Cloud managed PaaS example for application development and execution. |
| **Azure App Service** | Microsoft Azure fully managed PaaS for web applications and APIs. |
| **Service Level Agreement (SLA)** | Defines SaaS service expectations, terms, and responsibilities. |
| **Web browser** | Common method for accessing SaaS applications. |
| **Multi-tenant model** | SaaS model where a single hosted solution is provided to individual subscribers. |

## Case study

### Seasonal e-commerce demand with IaaS

An e-commerce application experiences traffic that becomes **three times higher during the holiday season**. With traditional infrastructure, the company would need to purchase additional physical servers to handle the peak period, which could remain idle after demand falls. 

IaaS provides infrastructure capacity on a **pay-as-you-go** basis, allowing the organization to scale resources dynamically without maintaining the underlying physical hardware.

### Application development with PaaS

Consider a development team building a web application. With traditional infrastructure, the team would need to prepare servers, operating systems, and environments manually. 

With PaaS, the provider supplies the infrastructure and development platform so developers can concentrate on **writing code, deploying applications, and managing data**. This makes PaaS a useful middle ground: more control than SaaS, with less infrastructure management than IaaS.

### SaaS application delivery

In a SaaS model, a vendor hosts the application and underlying infrastructure while users access it securely via login. The vendor manages the complete stack, and an SLA governs uptime, security, support, and updates.

## Common problems in practice

- **Changing infrastructure demand:** Traditional hardware can require purchasing surplus physical servers for peak workloads that later remain unused.
- **Customer responsibility in IaaS:** Customers retain full responsibility for deploying, maintaining, and supporting their workloads.
- **Less infrastructure control in PaaS:** Because the provider manages the underlying platform, developers do not have raw infrastructure-level control.
- **Platform dependence in PaaS:** Applications are built around the specific platform environment, tools, and runtimes provided.
- **Provider dependence in SaaS:** Customers rely entirely on the provider for uptime, performance, and application maintenance.
- **Service expectations:** SaaS users require clearly defined terms, making robust SLAs essential.
- **Data ownership and retrieval:** SLAs must explicitly confirm data ownership and the right to retrieve data upon exit.

## Career roles that use this

Cloud service models intersect with various roles across organizations, most notably:
- **Cloud Architects & Engineers:** Design and manage IaaS topologies.
- **Developers & Development Teams:** Leverage PaaS environments to build, deploy, and scale applications rapidly.
- **End Users & IT Administrators:** Utilize and configure SaaS products for daily operational productivity.

## Project idea for students

### Student project: Build and compare IaaS, PaaS, and SaaS

Create a small application scenario and explain how it would be delivered using all three cloud service models.

**IaaS version**
Design the infrastructure using virtual compute, storage, networking, a load balancer, and monitoring capabilities. Document division of responsibilities.

**PaaS version**
Deploy the same application using a PaaS environment, focusing on code, platform deployment, and reduced administrative overhead.

**SaaS version**
Represent the application as a complete software product, focusing on user access, provider management, and SLA expectations.

The final project should help answer one key question: **"How much do I have to manage?"**
- **IaaS:** More control, more management.
- **PaaS:** Focus on building and deploying the application.
- **SaaS:** Focus on using the finished application.

## Sources

* https://aws.amazon.com/what-is/iaas/
* https://aws.amazon.com/what-is/saas/
* https://aws.amazon.com/what-is/compute/
* https://aws.amazon.com/what-is/cloud-storage/
* https://aws.amazon.com/what-is/web-hosting/
* https://aws.amazon.com/what-is/service-level-agreement/
* https://aws.amazon.com/what-is/cloud-computing/
* https://aws.amazon.com/getting-started/cloud-essentials/
* https://aws.amazon.com/types-of-cloud-computing/
* https://cloud.google.com/learn/what-is-paas
* https://cloud.google.com/learn/what-is-iaas
* https://azure.microsoft.com/en-us/products/app-service