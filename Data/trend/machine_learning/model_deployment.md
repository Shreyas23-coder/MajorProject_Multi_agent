---
topic: Machine Learning Model Deployment
subjects: [Machine Learning]
modules: [Model Deployment]
tags: [machine-learning, model-deployment, model-serving, inference, MLOps]
last_reviewed: 2026-10-08
---

## What it is in industry

**Model deployment** is the step where a trained machine learning model is made available so that applications or users can send data to it and receive predictions, also called **inference results**.

In an industry system, deployment turns a trained model into a usable service. For example, an online endpoint can provide an interface through which a client sends input data and receives the model's result. Azure Machine Learning describes an online endpoint as an HTTPS interface for sending requests to a trained model and receiving inference results. Amazon SageMaker AI similarly provides endpoints for inference, including real-time inference for interactive, low-latency workloads. [1][2]

Deployment can be done in different ways depending on the workload. Real-time deployment is suitable when predictions are needed interactively. Batch inference is suitable when large amounts of data can be processed over a period of time. [2][3]

A deployment also needs more than the model file itself. The serving environment may include the model, its dependencies, inference code, and configuration. MLflow, for example, packages models with metadata and dependencies and can create a serving environment for deployment. [4]

## How it works in a real system

A typical deployment flow can be understood as these steps:

1. **Prepare the trained model**  
   The trained model is made ready for serving. In MLflow, a model can include model metadata, dependencies, and an inference schema. [4]

2. **Prepare the serving environment**  
   The model needs an environment in which its required code and dependencies are available. MLflow can package the model and dependencies in a Docker container. [4]

3. **Test before production**  
   Local deployment can be used to find errors before moving the model to a production service. Azure Machine Learning documents local endpoints for development and debugging, while MLflow provides local model serving for testing. [1][5]

4. **Create an endpoint or serving service**  
   An endpoint provides a way for client applications to send input data to the deployed model. For online inference, this commonly uses HTTP/HTTPS requests. [2][3]

5. **Deploy the model**  
   The model and the resources required to host it are placed behind the endpoint. Azure Machine Learning calls these resources a deployment. Amazon SageMaker AI provisions endpoint resources and deploys the model according to the endpoint configuration. [3][6]

6. **Send inference requests**  
   A client sends input data to the endpoint. The deployed model processes the input and returns the prediction or other inference result. [1][6]

7. **Monitor and update the deployment**  
   Production deployments need status checks, logs, and monitoring. Azure Machine Learning provides deployment logs and monitoring capabilities. SageMaker AI provides endpoint monitoring and also documents approaches such as shadow testing and controlled traffic shifting when changing production models. [1][7]

## Real-world examples

**Microsoft Azure Machine Learning:**  
Azure Machine Learning supports managed online endpoints for real-time inference. These endpoints provide scalable hosting and handle serving, scaling, security, and monitoring for the deployed model. Azure also supports Kubernetes online endpoints. [1][2]

**Amazon SageMaker AI:**  
Amazon SageMaker AI provides managed model hosting and endpoints for inference. It supports real-time inference and other inference options. Models can be deployed using SageMaker Studio, the SageMaker Python SDK, Boto3, or the AWS CLI. [6][8]

**MLflow:**  
MLflow provides tools for serving trained models locally and deploying them to different targets, including cloud services and Kubernetes clusters. It can package a model with its dependencies and create an inference server with REST endpoints. [4]

## Tools and technologies

- **Azure Machine Learning** — Provides online endpoints and deployments for real-time model inference. It supports Azure CLI, Python SDK, Studio, and REST-based operations. [1][2]
- **Amazon SageMaker AI** — Provides managed model hosting and inference endpoints. Deployment can be performed through Studio, SDKs, or the AWS CLI. [6]
- **MLflow** — Packages models and dependencies and provides model-serving and deployment tools for local, cloud, and Kubernetes environments. [4]
- **Docker** — MLflow uses Docker containers to package models with their dependencies for standardized deployment environments. [4]
- **Kubernetes** — MLflow lists Kubernetes clusters as a supported deployment target. [4]
- **REST / HTTP(S)** — Online inference endpoints can expose interfaces that clients use to send input and receive model results. [2][4]
- **Python SDK / AWS CLI / Azure CLI** — These are documented ways to create, deploy, invoke, and manage model endpoints in the corresponding platforms. [1][6]

## Case study

A documented Azure Machine Learning deployment flow shows how a model can move from local testing to a managed online endpoint.

First, the model is deployed locally so that errors can be found during development. The endpoint can then be invoked with sample input, and deployment logs can be checked. After testing, the model is deployed to an Azure online endpoint and invoked using a request file or REST client. Azure's documentation also describes creating multiple deployments under an endpoint and controlling traffic between deployments. [1][3]

Amazon SageMaker AI provides a similar production-oriented flow. A model can be configured with its inference code or container, deployed to an HTTPS endpoint, and then invoked with test input. SageMaker AI also documents shadow testing and deployment guardrails such as blue/green and canary traffic shifting for production model changes. [6][7]

## Common problems in practice

- **Environment and dependency problems:** A deployed model needs the correct dependencies and runtime environment. MLflow addresses this by packaging dependencies with the model and using containers where appropriate. [4]
- **Deployment errors:** Local testing and deployment logs can help identify errors before or after deployment. Azure Machine Learning specifically documents local debugging and deployment logs. [1]
- **Authentication and access:** Online endpoints need an authentication method. Azure Machine Learning supports key-based and token-based authentication for online endpoints. [2]
- **Latency requirements:** Real-time inference is intended for workloads that need interactive, low-latency responses. [2][8]
- **Scaling:** Production endpoints may need to handle changing request volumes. Azure managed online endpoints and SageMaker AI provide managed scaling capabilities for supported deployment configurations. [1][8]
- **Updating production models safely:** Replacing a production model can require controlled testing and traffic changes. SageMaker AI documents shadow testing and blue/green or canary deployment guardrails. [7]

## Career roles that use this

The provided sources describe deployment activities and tools but do not specify particular career roles.

**Not stated in the provided sources.**

## Project idea for students

### Student ML Model Deployment Service

Build a small machine learning application that trains a model, packages it with its required dependencies, and exposes it through a simple inference endpoint.

The project can follow the deployment ideas documented by MLflow and Azure Machine Learning:

1. Train and save a small ML model.
2. Package the model with its required dependencies.
3. Run the model locally as an inference service.
4. Send sample input to the service and check the prediction.
5. Deploy the model to an online endpoint using a supported ML deployment platform.
6. Test the deployed endpoint with sample requests.
7. Record deployment status and logs.

This project focuses on the complete path from a trained model to a usable inference service without introducing unrelated technologies. [1][4][5]

## Sources

* Microsoft Learn — Deploy and score a machine learning model by using an online endpoint — https://learn.microsoft.com/en-us/azure/machine-learning/how-to-deploy-online-endpoints?view=azureml-api-2 — Reviewed: 2026-10-08
* Microsoft Learn — Online endpoints for real-time inference — https://learn.microsoft.com/en-us/azure/machine-learning/concept-endpoints-online?view=azureml-api-2 — Reviewed: 2026-10-08
* Microsoft Learn — Tutorial: Deploy a model — https://learn.microsoft.com/en-us/azure/machine-learning/tutorial-deploy-model?view=azureml-api-2 — Reviewed: 2026-10-08
* Amazon Web Services — Real-time inference — https://docs.aws.amazon.com/sagemaker/latest/dg/realtime-endpoints.html — Reviewed: 2026-10-08
* Amazon Web Services — Deploy models for real-time inference — https://docs.aws.amazon.com/sagemaker/latest/dg/realtime-endpoints-deploy-models.html — Reviewed: 2026-10-08
* Amazon Web Services — Model Deployment in SageMaker AI — https://docs.aws.amazon.com/sagemaker/latest/dg/model-deploy-mlops.html — Reviewed: 2026-10-08
* MLflow — ML Model Serving — https://mlflow.org/docs/latest/ml/deployment — Reviewed: 2026-10-08
* MLflow — Deploy MLflow Model as a Local Inference Server — https://www.mlflow.org/docs/latest/ml/deployment/deploy-model-locally/ — Reviewed: 2026-10-08
