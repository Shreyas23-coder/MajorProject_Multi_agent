---
topic: AI Technology Overview on Azure (AI concepts, platforms, and architecture patterns)
subjects: []
modules: []
tags: [artificial-intelligence, azure, machine-learning, generative-ai, rag, ai-agents]
last_reviewed: 2026-10-08
---

## What it is in industry

Artificial intelligence (AI) is a group of technologies that help machines perceive, learn, reason, create content, and make predictions. In industry, teams add AI to an application when normal program logic cannot do a job well. The source says AI can perform functions or make decisions that traditional logic or processing cannot handle effectively. [S1]

People who design solutions (architects) need to know the AI and machine learning landscape. They also need to know how to fit Azure AI services into the design of a workload. [S1]

Here are the key ideas, in simple words: [S1]

- **Algorithm:** a finite list of clear, step-by-step instructions that a machine follows to reach a goal. For example, an algorithm can check whether a pet is a cat, dog, fish, bird, or lizard.
- **Machine learning (ML):** algorithms read data, learn patterns, and build a *model*. The model then makes predictions or decisions on new data. Use ML when past observations reliably predict future situations.
- **Deep learning:** a type of ML that uses artificial neural networks with many layers. The output of one layer becomes the input of the next layer. It can build more complex models, but it needs a large investment, so consider simpler options first.
- **Generative AI:** models that create new content, such as text, images, and code, when you describe what you want in everyday language.
- **Language models:** generative AI that works with human language, for tasks like text generation and sentiment analysis. They are based on the probability of words appearing together.
- **Copilots, RAG, context engineering, and agents:** newer patterns for using language models in real products. They are explained below.

**Scope note.** Microsoft's Well-Architected Framework guidance for AI covers generative and discriminative AI workloads. It follows five pillars: Reliability, Security, Cost Optimization, Operational Excellence, and Performance Efficiency. It does *not* cover low-code or no-code AI (such as Microsoft Copilot Studio), high-performance computing (HPC), or workloads without generative or discriminative AI, such as traditional analytics or rule-based automation. [S1]

## How it works in a real system

Here is a simple step-by-step view of how an AI workload is built, based on the source. [S1]

1. **Choose the algorithm family.** Pick the family that suits your task. Then compare algorithms inside that family to find the best fit.
2. **Train the model.** ML algorithms read data fields and learn patterns. The model is then checked against known data using performance metrics for the business scenario, and adjusted if needed. This learn-and-check cycle is called *training*. Retraining from time to time helps the model improve.
3. **Choose a language model** (if the workload needs one). A model's size is described by its *parameters* (also called weights). More parameters make a model more capable, but also more expensive to train and run. Small language models usually have fewer than 10 billion parameters. Large ones have more than 10 billion.
4. **Decide where to host it.** Options include managed API endpoints, serverless deployments, managed compute, and container-based self-hosting. This choice affects latency, cost, data residency, and who is responsible for operations.
5. **Add your own data with RAG.** Retrieval-augmented generation (RAG) adds a retrieval system next to the language model. When a user asks a question, the system finds relevant *grounding data* and sends it to the model together with the question. This keeps answers tied to your own content. RAG works with any data store, not only vector search.
6. **Design the context.** Context engineering means choosing, limiting, and structuring what the model sees: retrieved documents, chat history, tool outputs, system instructions, and company data. Models have limited built-in knowledge and know nothing about a company's private data or workflows. Good designs include retrieval pipelines, memory stores, tool connections, guardrails, and prompt management.
7. **Use agents for multistep tasks.** An AI agent uses a language model to decide which actions to take, which tools to call, and in what order. In a normal AI integration, the application code controls the workflow. With an agent, the model chooses its own path. Multi-agent designs split a big problem among specialized agents that work together.
8. **Or use prebuilt AI.** Foundry Tools are ready-made AI models and APIs for areas like speech, translation, vision, and search. Use them when you do not need to design, train, or host your own model.

## Real-world examples

**Microsoft:** Offers Microsoft 365 Copilot, a user interface that helps people write code, documents, and other text. It works inside many Microsoft apps. Its open design lets outside developers build plug-ins and agents. Microsoft also offers Microsoft Foundry (a platform for building and hosting AI apps and agents) and the Phi family of small language models. [S1]

**OpenAI:** Its models, including o3, o4-mini, GPT-4.1, GPT-4o, and GPT-4o mini, are available through Azure OpenAI. They are used for content generation, summarization, reasoning, image understanding, semantic search, and turning natural language into code. [S1]

**Anthropic:** Its models are used by Microsoft 365 Copilot and are listed in the Foundry model catalog. [S1]

**xAI, DeepSeek, Meta, Hugging Face:** The source names them as model providers in the Foundry model catalog, which holds more than 1,900 models. [S1]

**Example scenario in the source (no company named):** Computer vision can spot a possible assembly mistake on a factory line, using past warranty-claim data. [S1]

**Baringa** *(added from research)*: A management consulting firm that built an internal AI platform on Azure. See the case study below. [S2]

## Tools and technologies

- **Azure Machine Learning:** A service to build, train, and deploy ML models and pipelines at scale. It has web interfaces and SDKs and works with Python frameworks PyTorch, TensorFlow, and scikit-learn. [S1]
- **Automated ML (AutoML):** Automates the slow, repeated steps of building ML models. [S1]
- **MLflow:** An Azure Machine Learning workspace works like an MLflow server, so it can track experiments. [S1]
- **Microsoft Foundry:** A platform for experimenting with, building, and deploying generative AI apps and agents. It gives access to a model catalog. [S1]
- **Foundry Agent Service:** Hosts the agents you define. They connect to a model and, optionally, your own knowledge stores or APIs. [S1]
- **Microsoft Agent Framework:** A code-first SDK for building agents and multi-agent workflows. [S1]
- **Foundry IQ knowledge bases:** A ready-made way to give Foundry agents grounding data for RAG. [S1]
- **Azure OpenAI:** Managed API access to OpenAI models. It handles hosting, scaling, and content filtering, and supports virtual network integration and Microsoft Entra ID sign-in. [S1]
- **Phi models:** Small language models that use less compute, so they can be cheaper and more efficient for focused tasks. They can sometimes run on the same compute as the app, which reduces delay. [S1]
- **Microsoft Copilot Studio:** A low-code tool to design, test, and publish custom agents. [S1]
- **Azure AI Search** *(added from research)*: Used with RAG so models can work with company documents. [S2]

## Case study

**Baringa: faster document drafting with Azure AI Foundry** *(added from research; reported in a Microsoft customer story dated 24 September 2025)* [S2]

- **Problem:** Baringa's consultants spent a lot of time writing documents. The firm wanted them to spend more time helping clients.
- **Solution:** Baringa built an internal generative AI platform called "Baringa Labs" on Azure AI Foundry. It used Azure OpenAI for model access and fine-tuning, and Azure AI Search for RAG. This lets the models read the firm's internal knowledge base. Users enter a theme and answer questions, and the tool creates a structured draft.
- **Models and performance:** The platform ran on GPT-4o, GPT-4o mini, and o3-mini. Baringa used provisioned throughput units (PTUs) to set the speed and capacity it needed. This also gave a clearer view of costs.
- **Results reported:** Document drafting became 50% faster, saving up to three days per document. A good first draft can be made in about half an hour. The platform was built and scaled across the business in a few months. Baringa's AI lead said document OCR took about one second, compared with 15 minutes from other providers.
- **Security:** Baringa's architecture head said the cyber team was satisfied and the firm kept its accreditations.

These results are reported by Microsoft and the customer, so treat them as the company's own claims.

## Common problems in practice

From the source: [S1]

- **Poor context design.** Without careful context design, systems can give wrong or outdated answers and may expose sensitive data by accident.
- **Cost and size.** Bigger models usually do more but need more compute and cost more. Deep learning needs a large investment.
- **Data privacy rules.** Some organizations cannot send data to a hosted API and must host models themselves.
- **Accuracy and bias.** Model outputs must be checked against your domain needs. Content filtering, grounding, and evaluation help manage quality.
- **Choosing a method.** Teams must decide whether prompt engineering and RAG are enough, or whether fine-tuning gives clearly better results.

*Added from research:* Microsoft's Well-Architected guidance also lists large data volumes (protecting sensitive data and processing it efficiently), skill gaps (new roles and operations processes need training), nondeterministic behavior, model decay, rapid AI change, security needs, and keeping ethical standards. [S5, S6]

## Career roles that use this

- **Solution architect:** Designs solutions and must understand how Azure AI fits into a workload. [S1]
- **Data scientists, analysts, and developers:** The source says AutoML helps these groups build ML models. [S1]
- **AI engineer** *(added from research)*: Builds, manages, and deploys AI solutions on Azure. Works in all phases: requirements, design, development, deployment, integration, maintenance, tuning, and monitoring. Uses Python or C#, REST APIs, and SDKs, and applies responsible AI principles. [S3]
- **Data scientist** *(added from research)*: Sets up the environment for data science work, explores data, trains ML models, builds pipelines, and deploys and monitors ML solutions. [S4]

Note: Microsoft's pages say the Azure AI Engineer Associate certification is retired, and the Azure Data Scientist Associate certification was set to retire on 1 June 2026. The role descriptions above are still useful for understanding the work. [S3, S4]

## Project idea for students

**Build a "Study Notes Assistant" using RAG.**

Make a chatbot that answers questions using only your own course notes.

1. Collect your notes and store them in a searchable index (the case study used Azure AI Search for this).
2. Deploy a language model through Microsoft Foundry. A small model is fine for a focused task.
3. When you ask a question, find the best matching notes and send them to the model with your question.
4. Add a rule in the instructions: answer only from the notes provided.
5. Test it with questions you already know the answers to, and check for wrong or outdated answers.
6. Keep private information out of the notes.

This project practices RAG, context design, model hosting, and output checking, which are all covered in the sources.

## Sources

- **S1** (original source): Microsoft — AI technology overview (Azure Architecture Center) — https://learn.microsoft.com/en-us/azure/architecture/ai-ml/ — Reviewed: 2026-10-08
- **S2** (additional): Microsoft Customer Stories — Baringa accelerates document drafting by 50% using Azure AI Foundry — https://www.microsoft.com/en/customers/story/25259-baringa-azure — Reviewed: 2026-10-08
- **S3** (additional): Microsoft Learn — Microsoft Certified: Azure AI Engineer Associate — https://learn.microsoft.com/en-us/credentials/certifications/azure-ai-engineer/ — Reviewed: 2026-10-08
- **S4** (additional): Microsoft Learn — Microsoft Certified: Azure Data Scientist Associate (Exam DP-100) — https://learn.microsoft.com/certifications/exams/dp-100 — Reviewed: 2026-10-08
- **S5** (additional): Microsoft Learn — Get started with AI workloads (Azure Well-Architected Framework) — https://learn.microsoft.com/azure/well-architected/ai/get-started — Reviewed: 2026-10-08
- **S6** (additional): Microsoft Learn — Azure Well-Architected Framework — https://learn.microsoft.com/en-gb/azure/well-architected — Reviewed: 2026-10-08
