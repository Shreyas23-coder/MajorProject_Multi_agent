topic: Machine Learning subjects: \[Machine Learning, Artificial
Intelligence\] modules: \[Industry Applications, ML Lifecycle, Model
Evaluation, MLOps\] tags: \[machine-learning, model-evaluation, mlops,
production-ml, trustworthy-ai\] last_reviewed: 2026-10-08

------------------------------------------------------------------------

## What it is in industry

Machine learning (ML) is used in industry to build systems that learn
patterns from data and use those patterns to make predictions or support
decisions. In a real production environment, however, an ML model is
only one part of the complete system. Google describes a production ML
system as a broader ecosystem that can include data collection, feature
extraction, data verification, resource management, monitoring, serving
infrastructure, and model code. \[1\]

A useful way to understand industry ML is as a lifecycle rather than a
single training step. Microsoft describes this lifecycle as defining the
use case and success criteria, understanding data, preparing features,
training models, evaluating them, registering and testing models,
deploying them, and monitoring and retraining them. \[2\]

Model evaluation is especially important because a model that performs
well on training data does not automatically perform well on unseen
data. Scikit-learn recommends directly evaluating performance on unseen
data and provides tools such as train/test splitting and
cross-validation. \[3\]

Industry teams also need to consider whether an ML system is trustworthy
and suitable for its intended use. NIST's AI Risk Management Framework
is designed to help organizations incorporate trustworthiness
considerations into the design, development, use, and evaluation of AI
systems. Its trustworthiness considerations include validity and
reliability, safety, security and resilience, accountability and
transparency, explainability and interpretability, privacy, and
fairness. \[4\]

## How it works in a real system

A typical production-oriented ML workflow can be understood in the
following steps:

1.  **Define the problem and success criteria**\
    The team first identifies the use case and decides what successful
    results should look like. The evaluation metric should match the
    actual prediction and decision goal. \[2\]\[3\]

2.  **Collect and understand data**\
    Relevant data is extracted from available sources. The team explores
    the data to understand its structure, characteristics, and quality.
    \[1\]\[2\]

3.  **Prepare the data and features**\
    Data is cleaned and divided into training, validation, and test
    sets. Features may be transformed or engineered so that they can be
    used by the model. Google also highlights the need to check
    transformed features separately because they can differ
    significantly from the original data. \[1\]\[2\]\[5\]

4.  **Train and track models**\
    Different algorithms, features, and parameter settings can be tried.
    Industry workflows need a way to track experiments so that
    successful configurations can be reproduced. \[1\]\[2\]

5.  **Evaluate the model**\
    The trained model is tested using appropriate evaluation data and
    metrics. Scikit-learn provides metrics for classification,
    regression, clustering, and other tasks. It also supports
    cross-validation for checking how a model performs across different
    data splits. \[3\]

6.  **Validate before deployment**\
    A new model should be checked before it serves real users. Google
    recommends checking for sudden or gradual decreases in model quality
    and verifying that the model is compatible with the serving
    infrastructure. \[6\]

7.  **Deploy the ML system**\
    Production ML is more than placing a trained model behind an API. A
    production setup can include an ML pipeline that manages training,
    validation, deployment, and prediction serving. \[1\]\[7\]

8.  **Monitor and retrain**\
    Production data can change over time. Google notes that model
    performance can decline when data patterns change, so teams need
    monitoring and may need to retrain models using newer data.
    Monitoring can include data validation, feature checks, real-world
    metrics, and checks for problems such as training-serving skew and
    label leakage. \[7\]\[8\]

9.  **Manage risks and trustworthiness**\
    Organizations should consider risks throughout the AI lifecycle
    rather than only after deployment. NIST organizes its AI RMF around
    the functions Govern, Map, Measure, and Manage to support risk
    management and trustworthy AI practices. \[4\]\[9\]

## Real-world examples

**Google:**\
Google's production ML guidance describes ML systems used in real-world
production environments. The guidance focuses on complete systems
containing data, feature processing, model code, serving infrastructure,
testing, and monitoring rather than treating the model as an isolated
component. \[1\]

**Microsoft / Azure Databricks:**\
Microsoft documents an end-to-end ML lifecycle covering use-case
definition, data preparation, model training, evaluation, registration,
testing, deployment, monitoring, and retraining. \[2\]

**National Institute of Standards and Technology (NIST):**\
NIST provides the AI Risk Management Framework to help organizations
manage AI risks and incorporate trustworthiness considerations into AI
design, development, deployment, use, and evaluation. \[4\]

## Tools and technologies

-   **Scikit-learn:** A machine learning software library whose
    documentation provides model-selection and model-evaluation tools,
    including metrics and cross-validation. \[3\]
-   **Azure Databricks:** Microsoft documentation uses Azure Databricks
    to describe an end-to-end machine learning lifecycle from problem
    definition through production monitoring and retraining. \[2\]
-   **ML pipelines:** Production workflows can connect data preparation,
    training, validation, deployment, and monitoring into repeatable
    processes. Google describes automated ML pipelines as part of MLOps.
    \[7\]
-   **Model registry:** In an automated ML workflow, a model registry
    can store trained model versions before they are served. \[7\]
-   **Feature store:** Google identifies a feature store as one
    component that can be included in an automated ML CI/CD
    architecture. \[7\]
-   **Source control:** Source control is used as part of an automated
    ML development and deployment workflow so pipeline code can be
    tracked and tested. \[7\]
-   **NIST AI Risk Management Framework:** A voluntary framework for
    incorporating AI risk and trustworthiness considerations into
    organizational practices. \[4\]

## Case study

A useful industry implementation described by Google is an automated ML
pipeline using MLOps practices. Instead of manually training and
deploying every new model, the pipeline can connect development,
testing, deployment, automated triggering, model delivery, and
monitoring. \[7\]

The process can work as follows:

1.  Developers and data scientists experiment with algorithms and model
    configurations.
2.  Pipeline code is committed to source control.
3.  Continuous integration builds and tests the pipeline components.
4.  Continuous delivery deploys the tested pipeline.
5.  A trigger starts training when the required condition occurs, such
    as new data becoming available or a scheduled retraining time.
6.  The newly trained model is evaluated and can be placed in a model
    registry.
7.  A validated model is deployed as a prediction service.
8.  Monitoring collects information about model performance and can
    trigger another training cycle when required. \[7\]

Google notes that production ML can require more than ordinary software
testing. ML systems may need data validation, model-quality evaluation,
model validation, and monitoring because changes in data can reduce
model performance over time. \[7\]

## Common problems in practice

-   **Poor or changing data:** Production data may differ from the data
    used during development. Data validation is therefore important
    before training and prediction. \[7\]\[8\]
-   **Model performance degradation:** A model can become less useful as
    real-world data patterns change. Monitoring and retraining may be
    needed. \[7\]\[8\]
-   **Training-serving skew:** The data transformations used during
    training may not match those used when making production
    predictions. Google identifies this as a production ML concern.
    \[5\]\[8\]
-   **Evaluation that does not match the real goal:** Choosing a metric
    without considering the actual prediction and decision problem can
    give a misleading view of model quality. \[3\]
-   **Infrastructure incompatibility:** A new model may depend on
    packages, memory, compute resources, or other requirements that are
    not available in the serving environment. \[6\]
-   **Bias and trustworthiness risks:** NIST highlights fairness,
    explainability, privacy, security, reliability, accountability, and
    transparency as important trustworthiness considerations. \[4\]
-   **Complexity of production systems:** A working model does not
    automatically mean a working production ML system. Data pipelines,
    testing, serving, monitoring, and operational processes also need
    attention. \[1\]\[7\]

## Career roles that use this

The provided sources describe work performed by data scientists, ML
researchers, ML engineers, developers, and engineers involved in serving
ML systems. \[1\]\[7\]

-   **Data scientist:** Works with data, explores datasets, prepares
    features, experiments with models, and evaluates results. \[1\]\[2\]
-   **ML engineer:** Helps turn ML models and pipelines into production
    systems and supports automation, testing, deployment, and
    monitoring. \[7\]
-   **ML researcher:** Develops and experiments with ML models and
    techniques before they are integrated into production workflows.
    \[7\]
-   **Software/deployment engineer:** Can be involved in serving trained
    models and maintaining the infrastructure required for production
    prediction services. \[7\]

## Project idea for students

**Student ML Model Evaluation and Monitoring Pipeline**

Build a small ML project using a supported ML library such as
scikit-learn. The project can:

1.  Load and prepare a dataset.
2.  Split the data into training and test sets.
3.  Train one or more ML models.
4.  Evaluate the models using suitable metrics.
5.  Use cross-validation to compare model performance.
6.  Record the selected model and evaluation results.
7.  Add basic data checks before prediction.
8.  Simulate a change in incoming data and record how model performance
    changes.
9.  Document when retraining would be required.

This project stays close to the industry workflow described by Google,
Microsoft, and scikit-learn: data preparation, training, evaluation,
validation, deployment-oriented thinking, and monitoring.
\[2\]\[3\]\[7\]

## Sources

-   Google for Developers --- Production ML systems ---
    https://developers.google.com/machine-learning/crash-course/production-ml-systems
    --- Reviewed: 2026-10-08
-   Google Cloud Documentation --- MLOps: Continuous delivery and
    automation pipelines in machine learning ---
    https://docs.cloud.google.com/architecture/mlops-continuous-delivery-and-automation-pipelines-in-machine-learning
    --- Reviewed: 2026-10-08
-   Google for Developers --- Production ML systems: Monitoring
    pipelines ---
    https://developers.google.com/machine-learning/crash-course/production-ml-systems/monitoring
    --- Reviewed: 2026-10-08
-   Google for Developers --- Production ML systems: Deployment testing
    ---
    https://developers.google.com/machine-learning/crash-course/production-ml-systems/deployment-testing
    --- Reviewed: 2026-10-08
-   Google for Developers --- Production ML systems: When to transform
    data? ---
    https://developers.google.com/machine-learning/crash-course/production-ml-systems/transforming-data
    --- Reviewed: 2026-10-08
-   Microsoft Learn --- Machine learning lifecycle ---
    https://learn.microsoft.com/en-us/azure/databricks/machine-learning/concepts/ml-lifecycle
    --- Reviewed: 2026-10-08
-   scikit-learn --- Metrics and scoring: quantifying the quality of
    predictions ---
    https://scikit-learn.org/stable/modules/model_evaluation.html ---
    Reviewed: 2026-10-08
-   scikit-learn --- Getting Started: Model evaluation ---
    https://scikit-learn.org/stable/getting_started --- Reviewed:
    2026-10-08
-   NIST --- AI Risk Management Framework ---
    https://www.nist.gov/itl/ai-risk-management-framework --- Reviewed:
    2026-10-08
-   NIST --- AI Risk Management Framework FAQs ---
    https://www.nist.gov/itl/ai-risk-management-framework/ai-risk-management-framework-faqs
    --- Reviewed: 2026-10-08
