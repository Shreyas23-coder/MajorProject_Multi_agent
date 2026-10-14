---
topic: MLOps
subjects: [Machine Learning, MLOps]
modules: [Machine Learning Operations]
tags: [MLOps, Machine Learning, CI/CD, Model Deployment, Monitoring, ML Pipelines]
last_reviewed: 2026-10-08

---

## What it is in industry

**MLOps (Machine Learning Operations)** is a set of practices used to manage machine learning work from development through production. It applies DevOps principles to machine learning so that model development, testing, deployment, monitoring, and related infrastructure can be handled in a more systematic and repeatable way.

In a real organization, an ML project does not end when a model is trained. The model must be packaged, validated, deployed, monitored, and sometimes retrained. MLOps helps connect these activities into an operational lifecycle.

A useful way to understand MLOps is:

**Data → Training → Validation → Model registration → Deployment → Monitoring → Retraining**

MLOps also supports version control, reproducible workflows, experiment tracking, model lifecycle governance, and CI/CD automation. These practices help teams move models from experimentation to production more consistently.

## How it works in a real system

A typical MLOps workflow can be understood as these steps:

1. **Prepare data**  
   Data is collected and prepared for machine learning. This can include aggregation, duplicate cleaning, and feature engineering.

2. **Develop and train the model**  
   Data scientists experiment with models, train them, validate results, and tune the model when required.

3. **Track experiments and versions**  
   Machine learning projects need tracking for code, data, experiments, models, and related metadata. Version control helps teams reproduce results and return to earlier versions when necessary.

4. **Create repeatable pipelines**  
   The ML workflow can be divided into manageable steps such as data preparation, training, and scoring. Pipelines automate these steps and manage their dependencies.

5. **Register and package the model**  
   A model that is ready for production can be registered with its related metadata and packaged with the environment and dependencies needed to use it.

6. **Test and deploy**  
   CI/CD pipelines can automatically build, test, and promote ML solutions. Deployment can make the trained model available as a prediction service or endpoint.

7. **Monitor production**  
   After deployment, teams monitor model performance, inputs, infrastructure, and other operational signals. Monitoring can identify model degradation and changes in input data.

8. **Retrain and update**  
   When a model needs improvement, the workflow can return to training. Automated pipelines can support repeated training, testing, and rollout of updated models.

Microsoft's MLOps architecture describes an **inner loop** for iterative model development and an **outer loop** for packaging, validation, deployment, and monitoring. The workflow can move between these loops when a model needs further development or retraining.

## Real-world examples

**Microsoft / Azure:**
Azure Machine Learning provides MLOps capabilities for reproducible pipelines, reusable software environments, model registration and deployment, lifecycle metadata, alerts, monitoring, and automation. Microsoft's MLOps v2 architectures cover classical machine learning, computer vision, and natural language processing scenarios.

**Amazon Web Services (AWS):**
AWS describes MLOps as a way to automate and standardize processes across the ML lifecycle. Amazon SageMaker provides MLOps tools for training, testing, troubleshooting, deployment, governance, CI/CD integration, and continuous monitoring.

## Tools and technologies

- **Azure Machine Learning** — Used to develop, train, deploy, monitor, and manage ML models and MLOps workflows.
- **Azure Pipelines** — Used to automate build, test, and release workflows.
- **GitHub** — Used as a code-hosting and version-control platform and as part of CI/CD workflows.
- **GitHub Actions** — Used to automate ML workflows and model training in supported Azure MLOps workflows.
- **MLflow** — Used in Microsoft's training material for tracking ML training and experiments.
- **Amazon SageMaker** — Provides tools for ML training, testing, deployment, governance, CI/CD integration, and monitoring.
- **CI/CD** — Continuous integration and continuous delivery/deployment practices used to automate testing and delivery of ML solutions.
- **Machine learning pipelines** — Workflows that divide ML tasks into manageable, repeatable steps.
- **Model registry** — Used to register and manage model versions and related metadata.
- **Kubernetes / AKS** — Microsoft's AKS documentation describes MLOps workflows in Kubernetes environments, including model training, packaging, validation, deployment, monitoring, and retraining.

## Case study

**Microsoft MLOps v2 architecture**

Microsoft documents an MLOps v2 architecture with four main areas:

1. **Data estate**
2. **Administration and setup**
3. **Model development (inner loop)**
4. **Model deployment (outer loop)**

In the model-development stage, data scientists work iteratively in a machine learning workspace. When a model is ready for production, it can be registered in a machine learning registry. CI pipelines can then be triggered by model registration or by an approval process to promote the model and its dependencies toward deployment.

The architecture is described for classical machine learning, computer vision, and natural language processing. The documented NLP workflow can include text labeling and annotation, tokenization, normalization, and embeddings.

The architecture also emphasizes monitoring. Data drift can be tracked by comparing the distribution of production input data with training data or recent production data.

## Common problems in practice

- **Changing data:** Data distributions can change over time. This can affect how well a model performs.
- **Model degradation:** A model can show performance problems after deployment, so production monitoring is important.
- **Reproducibility:** Teams need to track versions and metadata so that experiments and models can be reproduced.
- **Complex ML workflows:** ML projects contain data, models, code, environments, and deployment processes that must work together.
- **Technical debt:** AWS notes that weak software-engineering practices, such as poor modularization or ineffective version control, can make ML solutions harder to maintain over time.
- **Deployment and maintenance:** Moving a model from experimentation into a reliable production workflow requires testing, packaging, deployment, monitoring, and possible retraining.

## Career roles that use this

- **Data Scientist** — Works on model development, experimentation, training, and validation within the ML lifecycle.
- **Machine Learning Engineer** — Works with the operational side of ML systems, including packaging, validation, deployment, and monitoring.
- **DevOps professional** — Applies DevOps practices such as source control and CI/CD to help automate ML workflows.
- **AI Engineer** — Microsoft identifies AI engineers among the roles involved in implementing and operating production AI solutions.

## Project idea for students

### Student MLOps Model Deployment Pipeline

Build a small machine learning project in which a student model is taken from training to deployment through a repeatable workflow.

The project can include:

1. Prepare a dataset.
2. Train and validate an ML model.
3. Track the training experiment.
4. Store the model version in a model registry.
5. Create a repeatable ML pipeline.
6. Add automated testing and CI/CD.
7. Deploy the model as a prediction service or endpoint.
8. Monitor model performance and input-data changes.
9. Retrain and redeploy the model when required.

For an Azure-based implementation, the project can use Azure Machine Learning, GitHub, Azure Pipelines or GitHub Actions, and the documented MLOps lifecycle concepts. The project should stay small enough for a student to understand each stage rather than trying to reproduce a large enterprise system.

## Sources

- Microsoft Learn — Introduction to machine learning operations (MLOps) — https://learn.microsoft.com/en-us/training/paths/introduction-machine-learn-operations — Reviewed: 2026-10-08
- Microsoft Learn — MLOps model management with Azure Machine Learning — https://learn.microsoft.com/en-us/azure/machine-learning/service/concept-model-management-and-deployment — Reviewed: 2026-10-08
- Microsoft Learn — Machine learning operations, Azure Architecture Center — https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/machine-learning-operations-v2 — Reviewed: 2026-10-08
- Microsoft Learn — Operationalize machine learning models (MLOps) — https://learn.microsoft.com/en-us/training/paths/deploy-consume-models-azure-machine-learning/ — Reviewed: 2026-10-08
- Microsoft Learn — What are Azure Machine Learning pipelines? — https://learn.microsoft.com/en-us/azure/machine-learning/concept-ml-pipelines?view=azureml-api-2 — Reviewed: 2026-10-08
- Microsoft Learn — Concepts: Machine learning operations (MLOps) for AI and machine learning workflows in AKS — https://learn.microsoft.com/en-us/azure/aks/concepts-machine-learning-ops — Reviewed: 2026-10-08
- AWS — What is MLOps? — https://aws.amazon.com/what-is/mlops/ — Reviewed: 2026-10-08
- AWS — Machine Learning Operations Tools: Amazon SageMaker for MLOps — https://aws.amazon.com/sagemaker/ai/mlops/ — Reviewed: 2026-10-08
- AWS Prescriptive Guidance — Planning for successful MLOps — https://docs.aws.amazon.com/prescriptive-guidance/latest/ml-operations-planning/introduction.html — Reviewed: 2026-10-08
- AWS Prescriptive Guidance — Build an MLOps workflow by using Amazon SageMaker AI and Azure DevOps — https://docs.aws.amazon.com/prescriptive-guidance/latest/patterns/build-an-mlops-workflow-by-using-amazon-sagemaker-and-azure-devops.html — Reviewed: 2026-10-08
