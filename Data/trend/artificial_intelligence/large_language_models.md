---

topic: Large Language Models (LLMs)
subjects: []
modules: []
tags: [large-language-models, transformers, generative-ai, foundation-models, nlp, llm-risks]
last_reviewed: 2026-10-08

---

## What it is in industry

A large language model (LLM) is a deep learning model that can recognize, summarize, translate, predict, and generate content. It learns from very large datasets. Most LLMs are built on a type of neural network called a **transformer**. These models are trained on internet-scale data and can have hundreds of billions of **parameters** (the internal values the model adjusts while learning).

Earlier AI models mainly focused on perception and understanding. LLMs added the ability to generate human-like content, such as text and code. In industry, NVIDIA groups common text uses into five areas: generation, summarization, translation, classification, and chatbots.

## How it works in a real system

1. **Collect data.** Developers gather a very large amount of text. The text does not need labels.
2. **Train with unsupervised learning.** The model finds patterns in unlabeled data. NIST explains that LLMs learn by predicting the next token (word or word piece) in a sentence.
3. **Process text with a transformer.** Two ideas matter most:
   - *Positional encoding* records the order of the words, so words can be processed at the same time rather than one by one.
   - *Self-attention* gives each part of the input a weight showing how important it is in context. The model can then focus on the parts that matter.
4. **Stack layers.** A transformer is built from blocks (self-attention, feed-forward, and normalization layers). Stacking more blocks makes a deeper, more powerful model. Because the work can be split into many small parallel calculations, GPUs are well suited to it.
5. **Get a foundation model.** After this training, one model can serve many tasks. It can often do a new task with no examples (*zero-shot*) or with a few examples (*few-shot*).
6. **Customize it.** Companies adapt the model to their needs using prompt tuning, fine-tuning, or adapters.
7. **Use it through an API.** Many developers do not train models from scratch. For example, Amazon Bedrock gives access to models from several AI companies through a single API.

**Three model types (NVIDIA):**
- *Encoder-only* (e.g., BERT): understands language, such as classification and sentiment analysis.
- *Decoder-only* (e.g., GPT-3): generates language, such as stories and blog posts.
- *Encoder-decoder* (e.g., T5): understands and generates, such as translation and summarization.

## Real-world examples

**Bloomberg:** Built BloombergGPT, an LLM trained for the financial industry (see Case study).

**Meta:** Has an LLM Research team working on its Llama models. Its job posting describes research on LLM alignment, multilingual modeling, code generation, responsible AI, and model controllability, with the goal of developing and responsibly releasing LLMs.

**Amazon Web Services (AWS):** Offers Amazon Bedrock, a managed service for building generative AI applications. AWS describes uses in software development: generating code from natural language prompts and explaining existing code. For example, an LLM that knows a team's codebase and coding standards could explain code sections and design decisions to a new team member.

**NVIDIA:** Lists enterprise uses of LLMs:
- Medical researchers use them for tasks such as protein structure prediction.
- Retailers use them for customer-service chatbots.
- Developers use them to generate code from natural language descriptions.
- Financial advisors use them to summarize earnings calls and meetings.
- Marketers use them to organize customer feedback into groups.

## Tools and technologies

- **Transformer:** The neural network design behind most LLMs. Google introduced it in the 2017 paper "Attention Is All You Need."
- **Self-attention and positional encoding:** The two techniques that help transformers understand context and word order.
- **Tokenization:** Turning text into a format the model can process (Bloomberg).
- **Foundation model:** A broadly trained model that can be reused for many tasks.
- **Fine-tuning, prompt tuning, adapters:** Ways to customize a model for a specific job.
- **Retrieval-augmented generation (RAG) and grounding:** Connecting a model to trusted data so answers are based on it. NIST lists these as ways to manage risk.
- **RLHF (reinforcement learning from human feedback):** A way to use human knowledge to improve a model. NIST mentions it.
- **GPUs:** Hardware that runs the parallel calculations for training and running LLMs.
- **BERT, GPT-3, T5:** Example models for encoder-only, decoder-only, and encoder-decoder designs.
- **Amazon Bedrock:** A managed service that offers models from several AI companies through one API.
- **Amazon CodeWhisperer and Amazon Q:** AWS tools for in-line code suggestions and natural-language help.
- **NVIDIA Nemotron:** A family of open LLMs that companies can fine-tune on their own data.

## Case study

**BloombergGPT (Bloomberg, 2023).** Bloomberg built an LLM for finance, because its researchers said no LLM specialized for the financial domain had been reported yet.

- **Model size:** 50 billion parameters.
- **Training data:** A 363-billion-token financial dataset built from Bloomberg's own data sources, plus 345 billion tokens from general-purpose datasets. The full corpus had over 700 billion tokens. The model was trained on 569 billion of them.
- **Testing:** Tested on standard LLM benchmarks, open financial benchmarks, and Bloomberg's internal benchmarks.
- **Result (reported by the authors):** The model beat existing models on financial tasks by significant margins without losing performance on general LLM benchmarks.

**Lesson for students:** Mixing company-specific data with general data can give a model strong domain skills while keeping general language ability. The authors also released "Training Chronicles," notes on their training experience.

## Common problems in practice

- **High cost and compute.** Training needs thousands of GPUs and weeks to months. NVIDIA cites an estimate that one GPT-3-sized training run (175 billion parameters, 300 billion tokens) may cost over $12 million in compute alone.
- **Data needs.** Many companies cannot get enough data, especially private data such as financial or health records.
- **Technical expertise.** Training and deploying LLMs requires deep knowledge of transformers and of managing thousands of GPUs.
- **Confabulation ("hallucination").** NIST defines this as confidently stated but false output. It happens because LLMs predict likely next words, which can sometimes produce wrong content. NIST gives a healthcare example: a wrong patient summary could lead to a wrong diagnosis. Models can also give made-up reasons or citations.
- **Bias.** Models can repeat biases from training data. An LLM may perform worse for non-English languages or certain dialects.
- **Privacy.** Models can leak sensitive information that was in their training data.
- **Security.** Systems can be attacked through prompt injection (changing inputs so the model misbehaves) or data poisoning (tampering with training data). "Jailbreaking" means crafting prompts to bypass safety controls.
- **Over-reliance.** People may trust AI output too much (automation bias), which makes other risks worse.
- **Environmental impact.** NIST cites an estimate that training one transformer LLM can emit as much carbon as 300 round-trip flights between San Francisco and New York.
- **Copyright.** Outputs that reproduce copyrighted training data may cause legal problems.

## Career roles that use this

**Research Scientist (LLM research):** Meta's posting for its Llama LLM Research team describes the role as leading and carrying out research that advances LLMs. It asks for experience writing software and running complex experiments with large AI models and datasets, and lists a PhD in AI, computer science, or a related field.

Other roles: Not stated in the provided sources.

## Project idea for students

**Code explainer with an accuracy check.** Build a small app that sends short code snippets to an LLM through an API (such as Amazon Bedrock) and returns a plain-English explanation. This matches the "code understanding" use case AWS describes.

Then test the output. Run each snippet, compare the explanation with what the code really does, and record any wrong or made-up statements. NIST recommends comparing outputs with known ground truth, and reviewing generated code. At the end, write a short report on how often the model was wrong and what kinds of mistakes it made.

## Sources

* NVIDIA — Large Language Models Explained (NVIDIA Glossary) — https://www.nvidia.com/en-us/glossary/large-language-models/ — Reviewed: 2026-10-08
* NIST — Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile (NIST AI 600-1), July 2024 — https://doi.org/10.6028/NIST.AI.600-1 — Reviewed: 2026-10-08
* Bloomberg (Wu et al.) — BloombergGPT: A Large Language Model for Finance (arXiv:2303.17564) — https://arxiv.org/html/2303.17564v3 — Reviewed: 2026-10-08
* AWS — Use Amazon Bedrock to generate, evaluate, and understand code in your software development pipeline — https://aws.amazon.com/blogs/machine-learning/use-amazon-bedrock-to-generate-evaluate-and-understand-code-in-your-software-development-pipeline — Reviewed: 2026-10-08
* Meta — Research Scientist, Language - Generative AI (job posting) — https://metacareers.com/jobs/791334189482767 — Reviewed: 2026-10-08
