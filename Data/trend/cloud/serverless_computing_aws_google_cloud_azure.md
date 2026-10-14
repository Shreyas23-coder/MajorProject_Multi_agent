---
topic: AWS, Google Cloud, and Microsoft Azure Serverless Computing Services
subjects: [Cloud Computing, Serverless Computing]
modules: [Serverless Computing]
tags: [serverless, AWS, Google Cloud, Azure, cloud computing, cloud services]
last_reviewed: 2026-10-08
---

## What it is in industry

**Serverless computing** is a cloud model in which developers use managed services without directly managing the servers underneath them. The servers still exist, but the cloud provider handles infrastructure work such as capacity, scaling, and patching. Serverless services commonly provide automatic scaling and usage-based billing, allowing teams to focus more on application logic. [1][12][23]

AWS, Google Cloud, and Microsoft Azure all provide serverless computing. Their service names differ, but the basic idea is similar: combine managed compute, APIs, events, messaging, workflows, and storage without running traditional servers. [1][12][23]

| Area | AWS | Google Cloud | Microsoft Azure |
|---|---|---|---|
| Function compute | AWS Lambda | Cloud Run functions | Azure Functions |
| Serverless containers | AWS Fargate | Cloud Run | Azure Container Apps |
| API layer | Amazon API Gateway | API Gateway | Azure API Management |
| Queue / messaging | Amazon SQS | Pub/Sub | Azure Service Bus |
| Event routing | Amazon EventBridge | Eventarc | Azure Event Grid |
| Streaming | Amazon Kinesis | Pub/Sub and related services | Azure Event Hubs |
| Workflow orchestration | AWS Step Functions | Workflows | Durable Functions / Logic Apps |
| Object storage | Amazon S3 | Cloud Storage | Azure Blob Storage |
| Managed databases | DynamoDB / Aurora Serverless v2 | Spanner | Azure Cosmos DB |

## How it works in a real system

A typical serverless system can be understood as a sequence:

1. **A request or event arrives.** A user may call an API, upload a file, or produce an event.
2. **The request is routed.** An API gateway, event bus, queue, or messaging service receives and directs the work.
3. **Serverless compute runs the logic.** A function or serverless container performs the required task.
4. **Data is stored or retrieved.** The application uses managed object storage or a managed database.
5. **Multi-step work is orchestrated.** A workflow service can control steps, retries, branching, and long-running processes.
6. **The cloud platform manages capacity.** Services can scale as demand changes; suitable services can also scale down to zero when idle. [1][12][24]

The main benefit is **decoupling**. A component such as an API does not have to perform every task itself. Background work can be placed on a queue or triggered by an event, allowing separate components to process it independently. [6][7][8]

## Real-world examples

**AWS:** AWS Lambda provides event-driven compute, while Lambda MicroVMs provide isolated compute environments. AWS Fargate provides serverless container compute. API Gateway, SQS, EventBridge, SNS, Kinesis, Step Functions, S3, and DynamoDB provide supporting building blocks for APIs, messaging, events, streaming, workflows, storage, and databases. [2][3][4][6][7][8][9]

**Google Cloud:** Cloud Run is a fully managed serverless application platform for containers, and Cloud Run functions provides function-based compute for HTTP requests or CloudEvents. Pub/Sub, Eventarc, Workflows, API Gateway, Cloud Storage, and Spanner provide messaging, event routing, orchestration, APIs, storage, and databases. [13][14][15][16][17][18][19][20]

**Microsoft Azure:** Azure Functions provides event-driven and scheduled serverless compute. Azure Container Apps provides serverless container hosting with on-demand scaling and scale-to-zero support in its serverless-oriented configuration. API Management, Service Bus, Event Grid, Event Hubs, Logic Apps, Durable Functions, Blob Storage, and Cosmos DB extend the platform for APIs, messaging, events, streaming, workflows, and data storage. [23][24][27][28][29][30][31][32][33][34]

## Tools and technologies

### AWS

- **AWS Lambda:** Runs event- or API-triggered code without server provisioning; AWS also documents Lambda MicroVMs for isolated environments. [2]
- **AWS Fargate:** Serverless compute for containers with Amazon ECS and EKS. [3]
- **API Gateway / SQS / EventBridge / SNS / Kinesis:** Managed API, queue, event, publish/subscribe, and streaming services. [4][6][7][8][9]
- **Step Functions / S3 / DynamoDB:** Workflow orchestration, object storage, and serverless NoSQL database services. [5][10][11]

### Google Cloud

- **Cloud Run / Cloud Run functions:** Managed serverless containers and function-based compute. [13][14]
- **Pub/Sub / Eventarc:** Asynchronous messaging and event routing for loosely coupled systems. [15][16]
- **Workflows / API Gateway:** Multi-step orchestration and secure REST APIs. [17][18]
- **Cloud Storage / Spanner:** Managed object storage and database services. [19][20]

### Microsoft Azure

- **Azure Functions / Azure Container Apps:** Serverless function and container compute. [23][24]
- **API Management / Service Bus / Event Grid:** APIs, messaging, and event-driven application support. [27][28][29]
- **Event Hubs:** Managed real-time event streaming. [30]
- **Logic Apps / Durable Functions:** Workflow and stateful orchestration. [31][32]
- **Blob Storage / Cosmos DB:** Managed object storage and distributed database services. [33][34]

## Case study

**Not stated in the provided sources.**

The sources describe platform capabilities and industry architecture patterns, but they do not provide one complete implementation case study with enough detail to summarize safely without adding unsupported information.

## Common problems in practice

- **Cold starts:** A service that has scaled down may need to start an execution environment when new work arrives. Google Cloud documents minimum or pre-warmed instances as one way to reduce cold-start effects for relevant workloads. [22]
- **Choosing the right compute model:** Function services are suited to focused event-driven tasks, while serverless container services are useful when the application needs a container-based model. [13][14][3][24]
- **Scaling and cost choices:** Serverless removes much of the infrastructure work, but usage still affects cost. Minimum and maximum instance or replica settings can affect both responsiveness and spending. [1][24]
- **Distributed-system complexity:** Splitting an application into functions, queues, events, workflows, and data services makes the architecture flexible, but developers must understand how components communicate and recover from failures. [6][7][5][28][32]

## Career roles that use this

Not stated in the provided sources.

## Project idea for students

**Build an event-driven file-processing application.**

Create a small system in one cloud platform where a file is uploaded to object storage, an event triggers a serverless function, the function performs a simple processing task, and the result is stored again. Add a queue or event-routing service so the background work is processed asynchronously.

This project demonstrates the central ideas of serverless computing: **events, functions, serverless containers, managed storage, asynchronous communication, orchestration, scaling, and reduced server administration**. [10][2][14][15][23][33]

## Sources

### AWS

1. AWS — *Serverless on AWS* — https://aws.amazon.com/serverless/ — Reviewed: 2026-10-08
2. AWS — *What is AWS Lambda?* — https://docs.aws.amazon.com/lambda/latest/dg/ — Reviewed: 2026-10-08
3. AWS — *AWS Fargate Documentation* — https://aws.amazon.com/documentation-overview/fargate/ — Reviewed: 2026-10-08
4. AWS — *Amazon API Gateway Documentation* — https://aws.amazon.com/documentation-overview/api-gateway/ — Reviewed: 2026-10-08
5. AWS — *AWS Step Functions Documentation* — https://aws.amazon.com/documentation-overview/step-functions/ — Reviewed: 2026-10-08
6. AWS — *Amazon SQS Documentation* — https://docs.aws.amazon.com/sqs/ — Reviewed: 2026-10-08
7. AWS — *Amazon EventBridge Documentation* — https://docs.aws.amazon.com/eventbridge/ — Reviewed: 2026-10-08
8. AWS — *What is Amazon SNS?* — https://docs.aws.amazon.com/sns/latest/dg/welcome.html — Reviewed: 2026-10-08
9. AWS — *Amazon Kinesis* — https://aws.amazon.com/kinesis/ — Reviewed: 2026-10-08
10. AWS — *Getting Started with Amazon S3* — https://aws.amazon.com/s3/getting-started/ — Reviewed: 2026-10-08
11. AWS — *Amazon DynamoDB* — https://aws.amazon.com/dynamodb/ — Reviewed: 2026-10-08

### Google Cloud

12. Google Cloud — *What is serverless computing? Benefits and use cases* — https://cloud.google.com/discover/what-is-serverless-computing — Reviewed: 2026-10-08
13. Google Cloud — *What is Cloud Run* — https://docs.cloud.google.com/run/docs/overview/what-is-cloud-run — Reviewed: 2026-10-08
14. Google Cloud — *Cloud Run functions documentation* — https://docs.cloud.google.com/functions/docs — Reviewed: 2026-10-08
15. Google Cloud — *Overview of the Pub/Sub service* — https://docs.cloud.google.com/pubsub/docs/pubsub-basics — Reviewed: 2026-10-08
16. Google Cloud — *Eventarc documentation* — https://docs.cloud.google.com/eventarc/docs/ — Reviewed: 2026-10-08
17. Google Cloud — *Workflows overview* — https://docs.cloud.google.com/workflows/docs/overview — Reviewed: 2026-10-08
18. Google Cloud — *API Gateway documentation* — https://docs.cloud.google.com/api-gateway/docs — Reviewed: 2026-10-08
19. Google Cloud — *Cloud Storage overview* — https://docs.cloud.google.com/storage/docs/introduction — Reviewed: 2026-10-08
20. Google Cloud — *Spanner documentation* — https://docs.cloud.google.com/spanner/docs — Reviewed: 2026-10-08
21. Google Cloud — *Cloud Run functions overview* — https://docs.cloud.google.com/run/docs/functions/overview — Reviewed: 2026-10-08
22. Google Cloud — *Cloud Run functions release notes* — https://docs.cloud.google.com/functions/docs/release-notes — Reviewed: 2026-10-08

### Microsoft Azure

23. Microsoft Learn — *Azure Functions Overview* — https://learn.microsoft.com/en-us/azure/azure-functions/functions-overview — Reviewed: 2026-10-08
24. Microsoft Learn — *Azure Container Apps Plan Types* — https://learn.microsoft.com/en-us/azure/container-apps/plans — Reviewed: 2026-10-08
25. Microsoft Learn — *Scaling in Azure Container Apps* — https://learn.microsoft.com/en-us/azure/container-apps/scale-app — Reviewed: 2026-10-08
26. Microsoft Learn — *Azure Functions on Azure Container Apps overview* — https://learn.microsoft.com/en-us/azure/container-apps/functions-overview — Reviewed: 2026-10-08
27. Microsoft Learn — *API Management documentation* — https://learn.microsoft.com/en-us/azure/api-management/ — Reviewed: 2026-10-08
28. Microsoft Learn — *Azure Service Bus queues, topics, and subscriptions* — https://learn.microsoft.com/en-us/azure/service-bus-messaging/service-bus-queues-topics-subscriptions — Reviewed: 2026-10-08
29. Microsoft Learn — *Architecture best practices for Azure Event Grid* — https://learn.microsoft.com/en-us/azure/well-architected/service-guides/azure-event-grid — Reviewed: 2026-10-08
30. Microsoft Learn — *What is Azure Event Hubs?* — https://learn.microsoft.com/en-in/azure/event-hubs/event-hubs-about — Reviewed: 2026-10-08
31. Microsoft Learn — *Examples & common scenarios - Azure Logic Apps* — https://learn.microsoft.com/en-us/azure/logic-apps/logic-apps-examples-and-scenarios — Reviewed: 2026-10-08
32. Microsoft Learn — *Durable Functions overview* — https://learn.microsoft.com/en-us/azure/durable-task/durable-functions/durable-functions-overview — Reviewed: 2026-10-08
33. Microsoft Learn — *Introduction to Blob (object) Storage* — https://learn.microsoft.com/en-us/azure/storage/blobs/storage-blobs-introduction — Reviewed: 2026-10-08
34. Microsoft Learn — *Azure Cosmos DB documentation* — https://learn.microsoft.com/en-us/azure/cosmos-db/ — Reviewed: 2026-10-08

### User-provided source

35. User-provided source — *AWS Serverless Computing Services* — URL: Not provided in the supplied text — Reviewed: 2026-10-08
