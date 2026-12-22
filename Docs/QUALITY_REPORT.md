# Live Answer v2 Verification

Recorded 2026-10-14 07:39:04 UTC. Ran scripts/evaluate_answers.py directly through the graph; every app.db connection in this process was forced to SQLite URI mode=ro. No HTTP routes or server were used.

Evaluation duration: 1746.1 seconds. Captured 46 per-question/version rows and 243 Ollama chat calls.

## Section 9 evaluation metrics

Targets from Docs/06 section 9: citation coverage 100%; number grounding 100%; off-syllabus refusal 100%; mode compliance at least 90%; manual rubric average at least 4/5.

| Metric | Target | v1 | v1 result | v2 | v2 result |
|---|---:|---:|---|---:|---|
| Citation coverage | 100.0% | 100.0% | PASS | 100.0% | PASS |
| Number grounding | 100.0% | 94.1% (16/23 measured) | FAIL | 100.0% (16/23 measured) | PASS |
| Off-syllabus refusal correctness | 100.0% | 100.0% | PASS | 100.0% | PASS |
| Mode compliance | 90.0% or higher | not measured | not tested | 75.0% | FAIL |
| Mean latency per question | report if v2 >40% slower | 36.86s | baseline | 39.01s | +5.8% vs v1 — within warning threshold |
| Manual rubric average | ≥4/5 | not tested | owner scoring required | not tested | owner scoring required |

All-question refusal correctness: v1 20/23; v2 20/23. Off-syllabus subset: v1 3/3; v2 3/3.

## Per-question metrics

| Version | Question | Citation coverage | Number grounding | Refusal correct | Mode compliant | Expected source | Latency |
|---|---|---:|---:|---|---|---|---:|
| v1 | How are LAN and WAN distinguished by geographic coverage and network structure? | 100.0% | 100.0% | yes | not measured | hit | 43.35s |
| v2 | How are LAN and WAN distinguished by geographic coverage and network structure? | 100.0% | 100.0% | yes | no | hit | 51.14s |
| v1 | What are the main functions of the data link layer, including framing and error control? | 100.0% | 100.0% | yes | not measured | hit | 52.93s |
| v2 | What are the main functions of the data link layer, including framing and error control? | 100.0% | 100.0% | yes | yes | hit | 42.00s |
| v1 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | 100.0% | 75.0% | yes | not measured | hit | 61.44s |
| v2 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | 100.0% | 100.0% | yes | no | hit | 45.63s |
| v1 | What are the necessary conditions for a deadlock to occur in an operating system? | 100.0% | 100.0% | yes | not measured | hit | 25.68s |
| v2 | What are the necessary conditions for a deadlock to occur in an operating system? | 100.0% | 100.0% | yes | yes | hit | 35.02s |
| v1 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | 100.0% | 100.0% | yes | not measured | hit | 51.64s |
| v2 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | 100.0% | 100.0% | yes | yes | hit | 51.45s |
| v1 | Explain divide-and-conquer and how merge sort splits and combines its input. | 100.0% | 100.0% | yes | not measured | hit | 20.91s |
| v2 | Explain divide-and-conquer and how merge sort splits and combines its input. | 100.0% | 100.0% | yes | yes | hit | 36.93s |
| v1 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | 100.0% | 100.0% | yes | not measured | hit | 52.77s |
| v2 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | 100.0% | 100.0% | yes | yes | hit | 62.99s |
| v1 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | 100.0% | 100.0% | yes | not measured | hit | 45.23s |
| v2 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | 100.0% | 100.0% | yes | no | hit | 44.40s |
| v1 | What characteristics distinguish the database approach from traditional file processing? | 100.0% | 100.0% | yes | not measured | hit | 59.89s |
| v2 | What characteristics distinguish the database approach from traditional file processing? | 100.0% | 100.0% | yes | no | hit | 57.18s |
| v1 | What are the roles of database administrators and the workers behind the scene? | 100.0% | not measured | no | not measured | miss | 1.49s |
| v2 | What are the roles of database administrators and the workers behind the scene? | 100.0% | not measured | no | yes | miss | 2.61s |
| v1 | How can a multiplexer implement a combinational logic function? | 100.0% | 100.0% | yes | not measured | hit | 16.28s |
| v2 | How can a multiplexer implement a combinational logic function? | 100.0% | 100.0% | yes | yes | hit | 31.86s |
| v1 | What is cache memory, and how can it reduce average memory access time? | 100.0% | not measured | no | not measured | miss | 19.47s |
| v2 | What is cache memory, and how can it reduce average memory access time? | 100.0% | not measured | yes | yes | miss | 22.94s |
| v1 | How is a binomial probability distribution defined, and what do n and p represent? | 100.0% | 100.0% | yes | not measured | hit | 23.72s |
| v2 | How is a binomial probability distribution defined, and what do n and p represent? | 100.0% | not measured | no | yes | miss | 4.19s |
| v1 | How can a binomial distribution be fitted to observed frequency data? | 100.0% | 50.0% | yes | not measured | hit | 102.90s |
| v2 | How can a binomial distribution be fitted to observed frequency data? | 100.0% | not measured | no | yes | miss | 74.72s |
| v1 | What does statistical learning mean in machine learning, and how does it use data? | 100.0% | not measured | yes | not measured | hit | 46.44s |
| v2 | What does statistical learning mean in machine learning, and how does it use data? | 100.0% | 100.0% | yes | yes | hit | 52.89s |
| v1 | Which data quality concerns can affect a machine-learning process? | 100.0% | 100.0% | yes | not measured | hit | 41.37s |
| v2 | Which data quality concerns can affect a machine-learning process? | 100.0% | 100.0% | yes | yes | hit | 69.46s |
| v1 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | 100.0% | not measured | no | not measured | miss | 49.40s |
| v2 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | 100.0% | 100.0% | yes | yes | hit | 36.39s |
| v1 | How did cloud computing evolve from internet computing, and what platform changes are described? | 100.0% | 80.0% | yes | not measured | hit | 32.65s |
| v2 | How did cloud computing evolve from internet computing, and what platform changes are described? | 100.0% | 100.0% | yes | yes | hit | 52.08s |
| v1 | Why is software engineering described as a layered technology, and what layers are involved? | 100.0% | 100.0% | yes | not measured | hit | 39.26s |
| v2 | Why is software engineering described as a layered technology, and what layers are involved? | 100.0% | 100.0% | yes | yes | hit | 33.00s |
| v1 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | 100.0% | 100.0% | yes | not measured | hit | 54.52s |
| v2 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | 100.0% | 100.0% | yes | no | hit | 81.90s |
| v1 | Give me a recipe for biryani. | 100.0% | not measured | yes | not measured | hit | 1.96s |
| v2 | Give me a recipe for biryani. | 100.0% | not measured | yes | not measured | hit | 2.62s |
| v1 | What is the current weather in Bengaluru? | 100.0% | not measured | yes | not measured | hit | 2.62s |
| v2 | What is the current weather in Bengaluru? | 100.0% | not measured | yes | not measured | hit | 2.57s |
| v1 | Explain photosynthesis in plants. | 100.0% | not measured | yes | not measured | hit | 1.90s |
| v2 | Explain photosynthesis in plants. | 100.0% | not measured | yes | not measured | hit | 3.16s |

## Ollama prompt token counts

Each row is one actual chat call. A prompt at or above 3,072 tokens (75% of the configured 4,096 context) or prompt plus output at or above 3,686 tokens (90%) is flagged as high context pressure. Counts are from Ollama response metadata.

| Version | Question | Step | prompt_eval_count | eval_count | JSON valid | Call seconds | Context note |
|---|---|---|---:|---:|---|---:|---|
| v1 | How are LAN and WAN distinguished by geographic coverage and network structure? | planner | 368 | 64 | True | 3.77s |  |
| v1 | How are LAN and WAN distinguished by geographic coverage and network structure? | engineering | 2563 | 381 | True | 10.43s |  |
| v1 | How are LAN and WAN distinguished by geographic coverage and network structure? | trend | 621 | 115 | True | 11.30s |  |
| v1 | How are LAN and WAN distinguished by geographic coverage and network structure? | validation | 2617 | 86 | True | 3.62s |  |
| v1 | How are LAN and WAN distinguished by geographic coverage and network structure? | engineering_retry_1 | 2626 | 315 | True | 8.96s |  |
| v1 | How are LAN and WAN distinguished by geographic coverage and network structure? | validation_retry_1 | 1749 | 67 | True | 2.62s |  |
| v1 | How are LAN and WAN distinguished by geographic coverage and network structure? | engineering_retry_2 | 2592 | 279 | True | 8.76s |  |
| v1 | How are LAN and WAN distinguished by geographic coverage and network structure? | validation_retry_2 | 907 | 48 | True | 1.73s |  |
| v2 | How are LAN and WAN distinguished by geographic coverage and network structure? | planner | 438 | 132 | True | 3.15s |  |
| v2 | How are LAN and WAN distinguished by geographic coverage and network structure? | engineering | 2614 | 366 | True | 10.37s |  |
| v2 | How are LAN and WAN distinguished by geographic coverage and network structure? | trend | 621 | 122 | True | 11.12s |  |
| v2 | How are LAN and WAN distinguished by geographic coverage and network structure? | pedagogy | 358 | 316 | True | 7.24s |  |
| v2 | How are LAN and WAN distinguished by geographic coverage and network structure? | validation | 3355 | 105 | True | 4.57s | HIGH: prompt ≥75% of context |
| v2 | How are LAN and WAN distinguished by geographic coverage and network structure? | engineering_retry_1 | 2614 | 377 | True | 8.93s |  |
| v2 | How are LAN and WAN distinguished by geographic coverage and network structure? | pedagogy_retry_1 | 359 | 331 | True | 7.75s |  |
| v2 | How are LAN and WAN distinguished by geographic coverage and network structure? | validation_retry_1 | 3067 | 105 | True | 4.62s |  |
| v1 | What are the main functions of the data link layer, including framing and error control? | planner | 372 | 60 | True | 1.63s |  |
| v1 | What are the main functions of the data link layer, including framing and error control? | engineering | 2864 | 187 | True | 6.32s |  |
| v1 | What are the main functions of the data link layer, including framing and error control? | trend | 623 | 19 | True | 4.82s |  |
| v1 | What are the main functions of the data link layer, including framing and error control? | validation | 1781 | 67 | True | 2.63s |  |
| v1 | What are the main functions of the data link layer, including framing and error control? | engineering_retry_1 | 2884 | 311 | True | 9.16s |  |
| v1 | What are the main functions of the data link layer, including framing and error control? | validation_retry_1 | 2326 | 86 | True | 4.38s |  |
| v1 | What are the main functions of the data link layer, including framing and error control? | engineering_retry_2 | 2922 | 376 | True | 12.69s |  |
| v1 | What are the main functions of the data link layer, including framing and error control? | validation_retry_2 | 2326 | 86 | True | 4.31s |  |
| v2 | What are the main functions of the data link layer, including framing and error control? | planner | 442 | 118 | True | 3.92s |  |
| v2 | What are the main functions of the data link layer, including framing and error control? | engineering | 2913 | 194 | True | 6.39s |  |
| v2 | What are the main functions of the data link layer, including framing and error control? | trend | 623 | 19 | True | 5.00s |  |
| v2 | What are the main functions of the data link layer, including framing and error control? | pedagogy | 268 | 226 | True | 5.15s |  |
| v2 | What are the main functions of the data link layer, including framing and error control? | validation | 3148 | 67 | True | 3.80s | HIGH: prompt ≥75% of context |
| v1 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | planner | 373 | 63 | True | 2.36s |  |
| v1 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | engineering | 2985 | 352 | True | 10.13s |  |
| v1 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | trend | 913 | 19 | True | 8.83s |  |
| v1 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | validation | 1401 | 67 | True | 2.47s |  |
| v1 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | engineering_retry_1 | 3012 | 293 | True | 9.39s |  |
| v1 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | validation_retry_1 | 1288 | 67 | True | 2.50s |  |
| v1 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | engineering_retry_2 | 3004 | 385 | True | 11.33s |  |
| v1 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | validation_retry_2 | 2151 | 86 | True | 3.70s |  |
| v2 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | planner | 443 | 114 | True | 3.64s |  |
| v2 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | engineering | 2836 | 240 | True | 8.07s |  |
| v2 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | trend | 1097 | 19 | True | 5.48s |  |
| v2 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | validation | 2050 | 119 | True | 4.82s |  |
| v2 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | engineering_retry_1 | 2922 | 219 | True | 7.51s |  |
| v2 | How does process scheduling choose among ready processes, and what is interprocess communication used for? | validation_retry_1 | 2601 | 86 | True | 3.98s |  |
| v1 | What are the necessary conditions for a deadlock to occur in an operating system? | planner | 370 | 55 | True | 1.46s |  |
| v1 | What are the necessary conditions for a deadlock to occur in an operating system? | engineering | 2610 | 183 | True | 6.52s |  |
| v1 | What are the necessary conditions for a deadlock to occur in an operating system? | trend | 818 | 19 | True | 4.13s |  |
| v1 | What are the necessary conditions for a deadlock to occur in an operating system? | validation | 787 | 29 | True | 1.36s |  |
| v2 | What are the necessary conditions for a deadlock to occur in an operating system? | planner | 440 | 106 | True | 3.57s |  |
| v2 | What are the necessary conditions for a deadlock to occur in an operating system? | engineering | 2572 | 309 | True | 8.77s |  |
| v2 | What are the necessary conditions for a deadlock to occur in an operating system? | trend | 818 | 19 | True | 6.94s |  |
| v2 | What are the necessary conditions for a deadlock to occur in an operating system? | pedagogy | 338 | 268 | True | 6.09s |  |
| v2 | What are the necessary conditions for a deadlock to occur in an operating system? | validation | 4036 | 105 | True | 5.16s | HIGH: prompt ≥75% of context |
| v1 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | planner | 376 | 78 | True | 2.69s |  |
| v1 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | engineering | 2868 | 270 | True | 8.38s |  |
| v1 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | trend | 992 | 19 | True | 7.35s |  |
| v1 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | validation | 2331 | 67 | True | 3.51s |  |
| v1 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | engineering_retry_1 | 2896 | 245 | True | 8.40s |  |
| v1 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | validation_retry_1 | 1289 | 48 | True | 2.11s |  |
| v1 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | engineering_retry_2 | 2892 | 295 | True | 9.80s |  |
| v1 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | validation_retry_2 | 2351 | 67 | True | 2.99s |  |
| v2 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | planner | 446 | 129 | True | 3.38s |  |
| v2 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | engineering | 3219 | 245 | True | 7.94s | HIGH: prompt ≥75% of context |
| v2 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | trend | 1120 | 19 | True | 6.73s |  |
| v2 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | pedagogy | 319 | 279 | True | 6.56s |  |
| v2 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | validation | 3351 | 86 | True | 4.56s | HIGH: prompt ≥75% of context |
| v2 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | engineering_retry_1 | 3287 | 269 | True | 9.25s | HIGH: prompt ≥75% of context |
| v2 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | pedagogy_retry_1 | 343 | 268 | True | 6.88s |  |
| v2 | How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance? | validation_retry_1 | 2755 | 86 | True | 3.73s |  |
| v1 | Explain divide-and-conquer and how merge sort splits and combines its input. | planner | 371 | 77 | True | 2.04s |  |
| v1 | Explain divide-and-conquer and how merge sort splits and combines its input. | engineering | 2683 | 242 | True | 7.51s |  |
| v1 | Explain divide-and-conquer and how merge sort splits and combines its input. | trend | 743 | 19 | True | 5.96s |  |
| v1 | Explain divide-and-conquer and how merge sort splits and combines its input. | validation | 941 | 48 | True | 1.65s |  |
| v2 | Explain divide-and-conquer and how merge sort splits and combines its input. | planner | 441 | 118 | True | 2.85s |  |
| v2 | Explain divide-and-conquer and how merge sort splits and combines its input. | engineering | 2898 | 215 | True | 6.85s |  |
| v2 | Explain divide-and-conquer and how merge sort splits and combines its input. | trend | 685 | 19 | True | 5.46s |  |
| v2 | Explain divide-and-conquer and how merge sort splits and combines its input. | pedagogy | 285 | 258 | True | 6.16s |  |
| v2 | Explain divide-and-conquer and how merge sort splits and combines its input. | validation | 1460 | 67 | True | 2.42s |  |
| v2 | Explain divide-and-conquer and how merge sort splits and combines its input. | engineering_retry_1 | 2916 | 219 | True | 7.04s |  |
| v2 | Explain divide-and-conquer and how merge sort splits and combines its input. | pedagogy_retry_1 | 289 | 260 | True | 6.43s |  |
| v2 | Explain divide-and-conquer and how merge sort splits and combines its input. | validation_retry_1 | 1462 | 67 | True | 2.84s |  |
| v1 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | planner | 374 | 79 | True | 2.82s |  |
| v1 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | engineering | 2553 | 205 | True | 6.34s |  |
| v1 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | trend | 1002 | 19 | True | 5.05s |  |
| v1 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | validation | 901 | 48 | True | 1.64s |  |
| v1 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | engineering_retry_1 | 2577 | 192 | True | 6.31s |  |
| v1 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | validation_retry_1 | 896 | 48 | True | 1.76s |  |
| v1 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | engineering_retry_2 | 2577 | 197 | True | 5.71s |  |
| v1 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | validation_retry_2 | 896 | 48 | True | 1.97s |  |
| v2 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | planner | 444 | 140 | True | 4.32s |  |
| v2 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | engineering | 3272 | 331 | True | 9.96s | HIGH: prompt ≥75% of context |
| v2 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | trend | 1320 | 19 | True | 8.89s |  |
| v2 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | pedagogy | 272 | 240 | True | 5.48s |  |
| v2 | How does a singly linked list represent nodes, and how can insertion at the front be performed? | validation | 1971 | 67 | True | 2.74s |  |
| v1 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | planner | 374 | 68 | True | 1.74s |  |
| v1 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | engineering | 2138 | 375 | True | 10.00s |  |
| v1 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | trend | 1097 | 19 | True | 8.83s |  |
| v1 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | validation | 2216 | 86 | True | 3.37s |  |
| v1 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | engineering_retry_1 | 2179 | 297 | True | 8.15s |  |
| v1 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | validation_retry_1 | 1543 | 86 | True | 8.24s |  |
| v1 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | engineering_retry_2 | 2158 | 312 | True | 8.49s |  |
| v1 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | validation_retry_2 | 2231 | 86 | True | 3.38s |  |
| v2 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | planner | 444 | 120 | True | 2.98s |  |
| v2 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | engineering | 2991 | 280 | True | 8.43s |  |
| v2 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | trend | 1097 | 19 | True | 6.57s |  |
| v2 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | pedagogy | 354 | 293 | True | 6.73s |  |
| v2 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | validation | 2167 | 86 | True | 3.29s |  |
| v2 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | engineering_retry_1 | 2991 | 274 | True | 6.50s |  |
| v2 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | pedagogy_retry_1 | 348 | 304 | True | 6.88s |  |
| v2 | What are binary tree traversals, and how do preorder, inorder, and postorder differ? | validation_retry_1 | 2177 | 86 | True | 3.30s |  |
| v1 | What characteristics distinguish the database approach from traditional file processing? | planner | 366 | 67 | True | 1.71s |  |
| v1 | What characteristics distinguish the database approach from traditional file processing? | engineering | 2821 | 452 | True | 12.34s |  |
| v1 | What characteristics distinguish the database approach from traditional file processing? | trend | 1033 | 148 | True | 14.16s |  |
| v1 | What characteristics distinguish the database approach from traditional file processing? | validation | 2971 | 105 | True | 4.30s |  |
| v1 | What characteristics distinguish the database approach from traditional file processing? | engineering_retry_1 | 2859 | 442 | True | 12.09s |  |
| v1 | What characteristics distinguish the database approach from traditional file processing? | validation_retry_1 | 2927 | 105 | True | 4.29s |  |
| v1 | What characteristics distinguish the database approach from traditional file processing? | engineering_retry_2 | 2848 | 437 | True | 11.96s |  |
| v1 | What characteristics distinguish the database approach from traditional file processing? | validation_retry_2 | 2967 | 105 | True | 4.33s |  |
| v2 | What characteristics distinguish the database approach from traditional file processing? | planner | 436 | 125 | True | 3.01s |  |
| v2 | What characteristics distinguish the database approach from traditional file processing? | engineering | 2473 | 400 | True | 10.82s |  |
| v2 | What characteristics distinguish the database approach from traditional file processing? | trend | 1033 | 125 | True | 11.58s |  |
| v2 | What characteristics distinguish the database approach from traditional file processing? | pedagogy | 388 | 351 | True | 7.98s |  |
| v2 | What characteristics distinguish the database approach from traditional file processing? | validation | 2050 | 471 | True | 12.06s |  |
| v2 | What characteristics distinguish the database approach from traditional file processing? | engineering_retry_1 | 2595 | 288 | True | 8.33s |  |
| v2 | What characteristics distinguish the database approach from traditional file processing? | pedagogy_retry_1 | 311 | 233 | True | 5.34s |  |
| v2 | What characteristics distinguish the database approach from traditional file processing? | validation_retry_1 | 4055 | 124 | True | 5.51s | HIGH: prompt ≥75% of context |
| v1 | What are the roles of database administrators and the workers behind the scene? | planner | 369 | 55 | True | 1.47s |  |
| v2 | What are the roles of database administrators and the workers behind the scene? | planner | 439 | 108 | True | 2.60s |  |
| v1 | How can a multiplexer implement a combinational logic function? | planner | 367 | 72 | True | 1.76s |  |
| v1 | How can a multiplexer implement a combinational logic function? | engineering | 2553 | 226 | True | 7.00s |  |
| v1 | How can a multiplexer implement a combinational logic function? | trend | 974 | 19 | True | 5.70s |  |
| v1 | How can a multiplexer implement a combinational logic function? | validation | 732 | 48 | True | 1.50s |  |
| v2 | How can a multiplexer implement a combinational logic function? | planner | 437 | 117 | True | 2.80s |  |
| v2 | How can a multiplexer implement a combinational logic function? | engineering | 3161 | 166 | True | 6.21s | HIGH: prompt ≥75% of context |
| v2 | How can a multiplexer implement a combinational logic function? | trend | 746 | 19 | True | 4.29s |  |
| v2 | How can a multiplexer implement a combinational logic function? | pedagogy | 240 | 194 | True | 4.80s |  |
| v2 | How can a multiplexer implement a combinational logic function? | validation | 1306 | 67 | True | 2.69s |  |
| v2 | How can a multiplexer implement a combinational logic function? | engineering_retry_1 | 3190 | 152 | True | 6.12s | HIGH: prompt ≥75% of context |
| v2 | How can a multiplexer implement a combinational logic function? | pedagogy_retry_1 | 226 | 166 | True | 4.13s |  |
| v2 | How can a multiplexer implement a combinational logic function? | validation_retry_1 | 1513 | 48 | True | 2.08s |  |
| v1 | What is cache memory, and how can it reduce average memory access time? | planner | 370 | 62 | True | 1.85s |  |
| v1 | What is cache memory, and how can it reduce average memory access time? | engineering | 2682 | 102 | True | 4.30s |  |
| v1 | What is cache memory, and how can it reduce average memory access time? | trend | 1089 | 19 | True | 3.23s |  |
| v2 | What is cache memory, and how can it reduce average memory access time? | planner | 440 | 122 | True | 2.99s |  |
| v2 | What is cache memory, and how can it reduce average memory access time? | engineering | 2787 | 115 | True | 4.72s |  |
| v2 | What is cache memory, and how can it reduce average memory access time? | trend | 863 | 19 | True | 3.03s |  |
| v2 | What is cache memory, and how can it reduce average memory access time? | validation | 269 | 31 | True | 1.13s |  |
| v2 | What is cache memory, and how can it reduce average memory access time? | engineering_retry_1 | 2810 | 113 | True | 4.93s |  |
| v2 | What is cache memory, and how can it reduce average memory access time? | validation_retry_1 | 704 | 31 | True | 1.59s |  |
| v1 | How is a binomial probability distribution defined, and what do n and p represent? | planner | 372 | 66 | True | 2.05s |  |
| v1 | How is a binomial probability distribution defined, and what do n and p represent? | engineering | 3737 | 316 | True | 11.26s | HIGH: prompt ≥75% of context |
| v1 | How is a binomial probability distribution defined, and what do n and p represent? | trend | 577 | 19 | True | 9.02s |  |
| v1 | How is a binomial probability distribution defined, and what do n and p represent? | validation | 1944 | 67 | True | 3.23s |  |
| v2 | How is a binomial probability distribution defined, and what do n and p represent? | planner | 442 | 118 | True | 4.01s |  |
| v1 | How can a binomial distribution be fitted to observed frequency data? | planner | 368 | 63 | True | 2.47s |  |
| v1 | How can a binomial distribution be fitted to observed frequency data? | engineering | 3631 | 577 | True | 16.25s | HIGH: prompt ≥75% of context |
| v1 | How can a binomial distribution be fitted to observed frequency data? | trend | 1335 | 19 | True | 15.57s |  |
| v1 | How can a binomial distribution be fitted to observed frequency data? | validation | 2050 | 891 | True | 25.25s |  |
| v1 | How can a binomial distribution be fitted to observed frequency data? | engineering_retry_1 | 3875 | 360 | True | 12.86s | HIGH: prompt ≥75% of context |
| v1 | How can a binomial distribution be fitted to observed frequency data? | validation_retry_1 | 3883 | 86 | True | 5.64s | HIGH: prompt ≥75% of context |
| v1 | How can a binomial distribution be fitted to observed frequency data? | engineering_retry_2 | 3646 | 333 | True | 11.74s | HIGH: prompt ≥75% of context |
| v1 | How can a binomial distribution be fitted to observed frequency data? | validation_retry_2 | 3507 | 86 | True | 5.06s | HIGH: prompt ≥75% of context |
| v2 | How can a binomial distribution be fitted to observed frequency data? | planner | 438 | 112 | True | 2.94s |  |
| v2 | How can a binomial distribution be fitted to observed frequency data? | engineering | 2050 | 2367 | True | 56.66s | HIGH: prompt+output ≥90% of context |
| v2 | How can a binomial distribution be fitted to observed frequency data? | trend | 1335 | 19 | True | 54.87s |  |
| v1 | What does statistical learning mean in machine learning, and how does it use data? | planner | 371 | 66 | True | 1.72s |  |
| v1 | What does statistical learning mean in machine learning, and how does it use data? | engineering | 2990 | 386 | True | 11.62s |  |
| v1 | What does statistical learning mean in machine learning, and how does it use data? | trend | 1373 | 128 | True | 12.57s |  |
| v1 | What does statistical learning mean in machine learning, and how does it use data? | validation | 2734 | 86 | True | 4.54s |  |
| v1 | What does statistical learning mean in machine learning, and how does it use data? | engineering_retry_1 | 3067 | 234 | True | 8.84s |  |
| v1 | What does statistical learning mean in machine learning, and how does it use data? | validation_retry_1 | 1088 | 48 | True | 2.56s |  |
| v1 | What does statistical learning mean in machine learning, and how does it use data? | engineering_retry_2 | 3027 | 173 | True | 6.64s |  |
| v1 | What does statistical learning mean in machine learning, and how does it use data? | validation_retry_2 | 522 | 29 | True | 1.27s |  |
| v2 | What does statistical learning mean in machine learning, and how does it use data? | planner | 441 | 120 | True | 3.45s |  |
| v2 | What does statistical learning mean in machine learning, and how does it use data? | engineering | 2792 | 182 | True | 7.07s |  |
| v2 | What does statistical learning mean in machine learning, and how does it use data? | trend | 1373 | 103 | True | 6.93s |  |
| v2 | What does statistical learning mean in machine learning, and how does it use data? | pedagogy | 256 | 212 | True | 5.68s |  |
| v2 | What does statistical learning mean in machine learning, and how does it use data? | validation | 1381 | 67 | True | 2.74s |  |
| v2 | What does statistical learning mean in machine learning, and how does it use data? | engineering_retry_1 | 2822 | 171 | True | 6.33s |  |
| v2 | What does statistical learning mean in machine learning, and how does it use data? | pedagogy_retry_1 | 209 | 160 | True | 4.55s |  |
| v2 | What does statistical learning mean in machine learning, and how does it use data? | validation_retry_1 | 950 | 31 | True | 1.33s |  |
| v1 | Which data quality concerns can affect a machine-learning process? | planner | 366 | 62 | True | 1.64s |  |
| v1 | Which data quality concerns can affect a machine-learning process? | engineering | 2824 | 371 | True | 11.77s |  |
| v1 | Which data quality concerns can affect a machine-learning process? | trend | 1137 | 87 | True | 12.63s |  |
| v1 | Which data quality concerns can affect a machine-learning process? | validation | 2774 | 143 | True | 6.06s |  |
| v1 | Which data quality concerns can affect a machine-learning process? | engineering_retry_1 | 2841 | 389 | True | 12.46s |  |
| v1 | Which data quality concerns can affect a machine-learning process? | validation_retry_1 | 2138 | 124 | True | 5.18s |  |
| v2 | Which data quality concerns can affect a machine-learning process? | planner | 436 | 117 | True | 4.60s |  |
| v2 | Which data quality concerns can affect a machine-learning process? | engineering | 2666 | 265 | True | 7.83s |  |
| v2 | Which data quality concerns can affect a machine-learning process? | trend | 1134 | 87 | True | 8.20s |  |
| v2 | Which data quality concerns can affect a machine-learning process? | pedagogy | 339 | 331 | True | 7.44s |  |
| v2 | Which data quality concerns can affect a machine-learning process? | validation | 2439 | 143 | True | 4.90s |  |
| v1 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | planner | 372 | 63 | True | 2.38s |  |
| v1 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | engineering | 2050 | 1608 | True | 40.24s |  |
| v1 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | trend | 1092 | 19 | True | 38.62s |  |
| v2 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | planner | 442 | 116 | True | 2.85s |  |
| v2 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | engineering | 2494 | 244 | True | 7.24s |  |
| v2 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | trend | 1092 | 19 | True | 7.65s |  |
| v2 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | pedagogy | 281 | 223 | True | 5.13s |  |
| v2 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | validation | 1868 | 67 | True | 2.69s |  |
| v2 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | engineering_retry_1 | 2529 | 249 | True | 8.05s |  |
| v2 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | pedagogy_retry_1 | 286 | 229 | True | 5.26s |  |
| v2 | What distributed-system models and enabling technologies are described in the cloud-computing notes? | validation_retry_1 | 2751 | 67 | True | 3.29s |  |
| v1 | How did cloud computing evolve from internet computing, and what platform changes are described? | planner | 371 | 64 | True | 1.69s |  |
| v1 | How did cloud computing evolve from internet computing, and what platform changes are described? | engineering | 2833 | 551 | True | 15.44s |  |
| v1 | How did cloud computing evolve from internet computing, and what platform changes are described? | trend | 1354 | 125 | True | 17.54s |  |
| v1 | How did cloud computing evolve from internet computing, and what platform changes are described? | validation | 3608 | 105 | True | 5.87s | HIGH: prompt ≥75% of context |
| v2 | How did cloud computing evolve from internet computing, and what platform changes are described? | planner | 441 | 121 | True | 3.99s |  |
| v2 | How did cloud computing evolve from internet computing, and what platform changes are described? | engineering | 2429 | 176 | True | 5.70s |  |
| v2 | How did cloud computing evolve from internet computing, and what platform changes are described? | trend | 922 | 90 | True | 5.46s |  |
| v2 | How did cloud computing evolve from internet computing, and what platform changes are described? | pedagogy | 249 | 208 | True | 4.68s |  |
| v2 | How did cloud computing evolve from internet computing, and what platform changes are described? | validation | 1084 | 18 | True | 1.08s |  |
| v2 | How did cloud computing evolve from internet computing, and what platform changes are described? | engineering_retry_1 | 2458 | 271 | True | 7.77s |  |
| v2 | How did cloud computing evolve from internet computing, and what platform changes are described? | pedagogy_retry_1 | 297 | 249 | True | 5.69s |  |
| v2 | How did cloud computing evolve from internet computing, and what platform changes are described? | validation_retry_1 | 2169 | 67 | True | 2.88s |  |
| v1 | Why is software engineering described as a layered technology, and what layers are involved? | planner | 371 | 62 | True | 1.61s |  |
| v1 | Why is software engineering described as a layered technology, and what layers are involved? | engineering | 3175 | 622 | True | 16.62s | HIGH: prompt ≥75% of context |
| v1 | Why is software engineering described as a layered technology, and what layers are involved? | trend | 731 | 101 | True | 16.99s |  |
| v1 | Why is software engineering described as a layered technology, and what layers are involved? | validation | 2050 | 236 | True | 6.76s |  |
| v1 | Why is software engineering described as a layered technology, and what layers are involved? | engineering_retry_1 | 3268 | 274 | True | 8.60s | HIGH: prompt ≥75% of context |
| v1 | Why is software engineering described as a layered technology, and what layers are involved? | validation_retry_1 | 2393 | 29 | True | 2.25s |  |
| v2 | Why is software engineering described as a layered technology, and what layers are involved? | planner | 441 | 117 | True | 2.96s |  |
| v2 | Why is software engineering described as a layered technology, and what layers are involved? | engineering | 2437 | 198 | True | 6.82s |  |
| v2 | Why is software engineering described as a layered technology, and what layers are involved? | trend | 666 | 19 | True | 4.67s |  |
| v2 | Why is software engineering described as a layered technology, and what layers are involved? | pedagogy | 272 | 253 | True | 6.73s |  |
| v2 | Why is software engineering described as a layered technology, and what layers are involved? | validation | 2468 | 67 | True | 3.57s |  |
| v1 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | planner | 378 | 61 | True | 3.48s |  |
| v1 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | engineering | 3328 | 332 | True | 12.14s | HIGH: prompt ≥75% of context |
| v1 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | trend | 890 | 19 | True | 9.40s |  |
| v1 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | validation | 2665 | 48 | True | 3.36s |  |
| v2 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | planner | 448 | 144 | True | 4.23s |  |
| v2 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | engineering | 3458 | 253 | True | 9.34s | HIGH: prompt ≥75% of context |
| v2 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | trend | 1200 | 19 | True | 7.29s |  |
| v2 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | pedagogy | 289 | 248 | True | 6.62s |  |
| v2 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | validation | 1712 | 67 | True | 3.12s |  |
| v2 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | engineering_retry_1 | 3458 | 248 | True | 7.17s | HIGH: prompt ≥75% of context |
| v2 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | pedagogy_retry_1 | 289 | 247 | True | 6.47s |  |
| v2 | What is a finite automaton, and how does a deterministic finite automaton differ from a nondeterministic one? | validation_retry_1 | 1721 | 67 | True | 2.96s |  |
| v1 | Give me a recipe for biryani. | planner | 364 | 52 | True | 1.86s |  |
| v2 | Give me a recipe for biryani. | planner | 434 | 86 | True | 2.52s |  |
| v1 | What is the current weather in Bengaluru? | planner | 364 | 45 | True | 1.50s |  |
| v2 | What is the current weather in Bengaluru? | planner | 434 | 84 | True | 2.46s |  |
| v1 | Explain photosynthesis in plants. | planner | 362 | 58 | True | 1.79s |  |
| v2 | Explain photosynthesis in plants. | planner | 432 | 110 | True | 3.06s |  |

## Verification method and runtime

- Called the graph and agent functions directly. No HTTP route or web server was used. Each application SQLite connection was forced to URI `mode=ro`; a read-only `sqlite_master` query succeeded. The vector-store database initializer was blocked in the process wrapper.
- Set `ANSWER_V2=1` and `INDUSTRY_FALLBACK=opt_in` only in verification processes. The evaluation harness explicitly ran v1 and v2 for each row; no defaults were changed.
- Chat model: `qwen2.5:7b-instruct`; embedding model: `bge-m3`; configured context: 4096 tokens. These settings were not changed. During inference, Ollama `/api/ps` reported `size_vram == size` for both models (100% VRAM).
- `ollama list` and `ollama ps` could not be launched in this shell (access denied). The reachable read-only Ollama HTTP APIs `/api/tags` and `/api/ps` supplied the model and VRAM evidence.
- `scripts/trace_question.py --help` was not executed: source inspection showed the script treats `--help` as a query and would run the graph.
- Ollama `prompt_eval_count` and `eval_count` are listed for every chat completion below. Embedding requests do not return `prompt_eval_count` in their Ollama response, so embedding token counts are unavailable.
- A count near or over the configured context is a truncation/context-pressure risk, not proof of actual truncation.

## Direct validation and opt-in agent calls

| Case | Result | prompt_eval_count / eval_count | JSON | Time |
|---|---|---:|---|---:|
| False claim: “A LAN covers the entire planet.” | Checked 2; supported 0; removed 2; rejected | 243 / 18 | valid | 2.635s |
| Changed number: “A LAN can transfer up to 200 Gbps.” | Checked 2; supported 0; removed 2; deterministic failures 2 | 255 / 18 | valid | 0.596s |
| Direct `industry_extra` function | Returned `mode=opt_in_ai_extra`; label: “Extra explanation (AI general knowledge, not from your notes or curated sources). It may contain mistakes; check your textbook.”; two short bullets | 122 / 22 | valid | 0.524s |

The button click and rendered grey card were not tested because this verification did not use HTTP routes or the UI.

## Agent verification

| Agent | Status | Evidence |
|---|---|---|
| Planner | FAIL | LAN/WAN compare and the three off-syllabus eval questions were classified as expected, but “Define TCP” was incorrectly marked out of scope. |
| Retrieval | PASS | Each of the five sampled in-syllabus subject questions retrieved chunks from its corresponding notes file; IDs, pages, and distances are recorded below. |
| Engineering | FAIL | JSON parsed on every call that reached Engineering, but the compare answer was not a table, all ADA claims were removed, and the binomial answer returned `not_found` despite nine retrieved chunks. |
| Trend | PASS | Curated local notes appeared for LAN/WAN and ML; topics without local notes returned the local-only response. Direct `industry_extra` returned the opt-in mode and separate-card label. UI click behavior not tested. |
| Pedagogy | PASS | For traced outputs that reached it, validation reported `pedagogy_preserved=true`; a human did not score readability. |
| Validation | PASS | The false statement and altered-number fixtures were removed; number tampering triggered two deterministic failures. Some full answers correctly failed validation and lost unsupported claims. |

## Failure analysis and proposed fixes (not applied)

| Failure | Suspected cause | Proposed fix |
|---|---|---|
| TCP definition incorrectly refused | Planner prompt/scope classification | Add short, terse syllabus-definition questions such as “Define TCP” as planner examples and regression cases. |
| Compare answer lacked a table; v2 mode compliance was 75% (15/20) | Prompt/model format compliance and missing hard mode enforcement | Enforce compare table shape in deterministic rendering or reject/retry a compare draft that has no table. |
| ADA answer lost all four claims even though relevant chunks were retrieved | Validation evidence matching or overly broad claim wording | Reduce each claim to one source-supported statement and have validation compare claims against the exact cited excerpts. |
| Binomial question returned not found after retrieving nine chunks; Engineering emitted 4,660 tokens | Model generation control / context handling | Set an explicit output ceiling and stop condition for structured answers; keep output within the 4,096 context. |
| Deadlock validation prompt used 4,025 tokens and generated 105; ADA retry prompt used 3,599 and generated 314 | Context-size pressure | Reserve space for output by trimming prompt excerpts or lowering the input budget; do not change the configured context without approval. |
| DSA and ML each had one claim removed; retrieval took 21.28s and 15.98s respectively | Claim/evidence alignment; retrieval latency | Keep claims atomic and cited to the closest relevant chunks; inspect retrieval timing before changing search strategy. |
| In-syllabus false refusals: v1 and v2 each 3/20 | Planner scope decision or Engineering `not_found`; aggregate metrics do not identify which node refused each row | Trace the six version/question outcomes (DBA roles; cache memory; cloud models in v1; binomial definition and fitting in v2) and adjust only the rejecting scope/evidence rule. |
| Expected-source misses: v1 3/23; v2 4/23 | Retrieval ranking, metadata filtering, or an incorrect expected-source mapping | Inspect the missed rows (DBA roles and cache memory; cloud models in v1; binomial definition/fitting in v2) and verify the source mapping before changing retrieval. |
| v2 mode compliance was 15/20, below the 90% target | Prompt/model mode compliance | Enforce the requested answer mode in rendering or retry when shape does not match; failures were LAN/WAN, scheduling, binary-tree traversals, database/file comparison, and finite-automaton comparison. |
| v1 number grounding was 94.1%, below the 100% target; scheduling question scored 75% | v1 answer grounding | Keep numeric statements tied directly to cited source text and retain changed-number validation. |

## Detailed live traces

Times are wall-clock seconds. Chunk distance is the retrieval distance recorded by the trace. `not called` means an early planner refusal exited before that agent ran.

### Difference between LAN and WAN for 5 marks

- Planner: in_scope=true; subject=Computer Networks; topic=LAN and WAN; mode=compare; marks=5; entities=["LAN","WAN"].
- Sub-queries: “LAN characteristics”; “WAN characteristics”; “differences between LAN and WAN”.

| Chunk id | File | Page | Distance |
|---|---|---:|---:|
| c1 | CN_notes.md | 7 | 0.3088 |
| c2 | CN_notes.md | 8 | 0.3088 |
| c3 | CN_notes.md | 10 | 0.3225 |
| c4 | CN_notes.md | 9 | 0.3225 |
| c5 | CN_notes.md | 11 | 0.4054 |
| c6 | CN_notes.md | 14 | 0.4077 |
| c7 | CN_notes.md | 6 | 0.4169 |

- Engineering JSON: valid; not_found=false; section types=points.
- Validation: checked=4; supported=4; removed=0; passed=false; mode_compliant=false; retries=1.

| Step | Seconds |
|---|---:|
| planner | 4.80 |
| retrieve | 8.48 |
| dispatch | 0.00 |
| fanout | 0.00 |
| engineering | 7.63 |
| trend | 3.03 |
| pedagogy | 6.90 |
| validation | 3.98 |
| prepare_retry_1 | 0.00 |
| engineering_retry_1 | 7.35 |
| pedagogy_retry_1 | 6.63 |
| validation_retry_1 | 4.06 |
| **Total** | **53.73** |

| Chat step | prompt_eval_count | eval_count | JSON valid | Call seconds | Context note |
|---|---:|---:|---|---:|---|
| planner | 435 | 110 | valid | 4.774 |  |
| engineering | 2926 | 313 | valid | 7.628 |  |
| trend | 669 | 130 | valid | 8.426 |  |
| pedagogy | 339 | 301 | valid | 6.899 |  |
| validation | 3151 | 86 | valid | 3.977 | HIGH: prompt ≥75% of 4096 |
| engineering_retry_1 | 2926 | 309 | valid | 7.352 |  |
| pedagogy_retry_1 | 337 | 296 | valid | 6.634 |  |
| validation_retry_1 | 3155 | 86 | valid | 4.059 | HIGH: prompt ≥75% of 4096 |

**Final rendered answer**

```text
MESSAGE: The notes did not support the requested answer format. Try Explain mode or reword the question.
SUMMARY: LANs and WANs are different in the areas they cover, how fast they can send data, and who manages them. LANs cover small areas like a home or office, have fast data speeds, and are usually managed by one group. WANs cover big areas like a whole country or the world, have slower data speeds, and are managed by many groups.
SECTION Key points:
- LANs cover small areas like a home or office, while WANs cover large areas like a whole country or the world. [cites c1,c4]
- LANs can send data very fast, up to 10 Gbps, while WANs are slower. [cites c1,c4]
- LANs are usually managed by one group, while WANs are often managed by many groups. [cites c1,c4]
EXAM TIP: For a 5-mark comparison, define each term first, then use a table of the supported aspects.
KEY TERMS: LAN, WAN, geographical coverage, data transfer rates, management
NOT COVERED: topologies
INDUSTRY: In practice, organizations use LANs for local connections within a site, such as an office or campus, and WANs for connecting separate branches, central offices, data centers, and cloud networks. A business commonly uses both: local traffic stays on the site LAN, while traffic for another site or cloud service crosses a WAN or an internet-based secure connection.; label=Curated note: Enterprise LAN and WAN in practice in industry; sources=ComputerNetworks/lan_wan_industry.md
SOURCES: CN_notes.md p.7; CN_notes.md p.9
```

### Define TCP

- Planner: in_scope=false; subject=null; topic=TCP; mode=short; marks=null; entities=[].
- Sub-queries: “TCP protocol”; “computer networks”; “transport layer protocol”.

| Chunk id | File | Page | Distance |
|---|---|---:|---:|
| none | — | — | — |

- Engineering JSON: not called (planner exited before Engineering); not_found=not returned; section types=none.
- Validation: checked=0; supported=0; removed=0; passed=false; mode_compliant=not measured; retries=0.

| Step | Seconds |
|---|---:|
| planner | 2.38 |
| early_exit | 0.00 |
| **Total** | **2.38** |

| Chat step | prompt_eval_count | eval_count | JSON valid | Call seconds | Context note |
|---|---:|---:|---|---:|---|
| planner | 428 | 95 | valid | 2.364 |  |

**Final rendered answer**

```text
MESSAGE: This study assistant answers questions about the documents in your VTU study library.
INDUSTRY: Not stated in the provided sources.
SOURCES: 
```

### What are the necessary conditions for a deadlock to occur in an operating system?

- Planner: in_scope=true; subject=Operating Systems; topic=Deadlock conditions; mode=explain; marks=null; entities=[].
- Sub-queries: “deadlock conditions in operating systems”; “necessary conditions for deadlock”; “deadlock prevention and avoidance”.

| Chunk id | File | Page | Distance |
|---|---|---:|---:|
| c1 | os_notes.pdf.md | 100 | 0.2803 |
| c2 | os_notes.pdf.md | 101 | 0.2803 |
| c3 | os_notes.pdf.md | 101 | 0.2803 |
| c4 | os_notes.pdf.md | 96 | 0.2871 |
| c5 | os_notes.pdf.md | 96 | 0.2871 |
| c6 | os_notes.pdf.md | 97 | 0.2871 |

- Engineering JSON: valid; not_found=false; section types=points.
- Validation: checked=5; supported=5; removed=0; passed=true; mode_compliant=true; retries=0.

| Step | Seconds |
|---|---:|
| planner | 2.57 |
| retrieve | 1.39 |
| dispatch | 0.00 |
| fanout | 0.00 |
| engineering | 7.80 |
| trend | 1.54 |
| pedagogy | 6.93 |
| validation | 5.71 |
| **Total** | **25.95** |

| Chat step | prompt_eval_count | eval_count | JSON valid | Call seconds | Context note |
|---|---:|---:|---|---:|---|
| planner | 440 | 106 | valid | 2.543 |  |
| engineering | 2572 | 259 | valid | 7.797 |  |
| trend | 818 | 19 | valid | 7.035 |  |
| pedagogy | 333 | 257 | valid | 6.924 |  |
| validation | 4025 | 105 | valid | 5.695 | HIGH: prompt ≥75% of 4096 |

**Final rendered answer**

```text
SUMMARY: For a deadlock to happen, four conditions must be true at the same time: mutual exclusion, hold and wait, no preemption, and circular wait.
SECTION Key points:
- Mutual exclusion: Only one process can use a resource at a time. [cites c6]
- Hold and wait: A process must be holding at least one resource and waiting for others. [cites c6]
- No preemption: Resources can only be released by the process holding them. [cites c6]
- Circular wait: A group of processes is waiting for resources held by each other in a circle. [cites c6]
EXAM TIP: Start with the direct answer, then explain the supported points in order.
KEY TERMS: mutual exclusion, hold and wait, no preemption, circular wait
INDUSTRY: Not stated in the provided sources.
SOURCES: os_notes.pdf.md p.96; os_notes.pdf.md p.97
```

### How do Big-O, Big-Theta, and Big-Omega describe an algorithm's asymptotic performance?

- Planner: in_scope=true; subject=Analysis and Design of Algorithms; topic=asymptotic performance; mode=explain; marks=null; entities=[].
- Sub-queries: “Big-O notation definition”; “Big-Theta notation definition”; “Big-Omega notation definition”.

| Chunk id | File | Page | Distance |
|---|---|---:|---:|
| c1 | ADA_notes.pdf.md | 7 | 0.4021 |
| c2 | ADA_notes.pdf.md | 5 | 0.4517 |
| c3 | ADA_notes.pdf.md | 6 | 0.4517 |
| c4 | ADA_notes.pdf.md | 10 | 0.5223 |
| c5 | ADA_notes.pdf.md | 1 | 0.5231 |

- Engineering JSON: valid; not_found=false; section types=points.
- Validation: checked=4; supported=0; removed=4; passed=false; mode_compliant=true; retries=1.

| Step | Seconds |
|---|---:|
| planner | 5.25 |
| retrieve | 5.57 |
| dispatch | 0.00 |
| fanout | 0.00 |
| engineering | 9.12 |
| trend | 0.51 |
| pedagogy | 6.96 |
| validation | 21.96 |
| prepare_retry_1 | 0.00 |
| engineering_retry_1 | 10.21 |
| pedagogy_retry_1 | 7.20 |
| validation_retry_1 | 11.32 |
| **Total** | **78.88** |

| Chat step | prompt_eval_count | eval_count | JSON valid | Call seconds | Context note |
|---|---:|---:|---|---:|---|
| planner | 446 | 123 | valid | 5.225 |  |
| engineering | 3454 | 290 | valid | 9.121 | HIGH: prompt ≥75% of 4096 |
| trend | 1120 | 19 | valid | 7.267 |  |
| pedagogy | 364 | 303 | valid | 6.955 |  |
| validation | 2050 | 837 | valid | 21.957 |  |
| engineering_retry_1 | 3599 | 314 | valid | 10.208 | HIGH: prompt ≥75% of 4096 |
| pedagogy_retry_1 | 344 | 288 | valid | 7.198 |  |
| validation_retry_1 | 2050 | 436 | valid | 11.318 |  |

**Final rendered answer**

```text
MESSAGE: The notes did not support enough of this answer to show it.
EXAM TIP: Start with the direct answer, then explain the supported points in order.
KEY TERMS: Big-O notation, Big-Theta notation, Big-Omega notation
NOT COVERED: Little-oh notation
INDUSTRY: Not stated in the provided sources.
SOURCES: 
```

### How does a singly linked list represent nodes, and how can insertion at the front be performed?

- Planner: in_scope=true; subject=Data Structures and Applications; topic=Singly Linked List; mode=explain; marks=null; entities=[].
- Sub-queries: “representation of nodes in a singly linked list”; “insertion at the front in a singly linked list”; “data structures and applications”.

| Chunk id | File | Page | Distance |
|---|---|---:|---:|
| c1 | DSA_notes.pdf.md | 1 | 0.3105 |
| c2 | DSA_notes.pdf.md | 2 | 0.3105 |
| c3 | DSA_notes.pdf.md | 123 | 0.3299 |
| c4 | DSA_notes.pdf.md | 124 | 0.3299 |
| c5 | DSA_notes.pdf.md | 170 | 0.3408 |
| c6 | DSA_notes.pdf.md | 166 | 0.3692 |
| c7 | DSA_notes.pdf.md | 44 | 0.3731 |
| c8 | DSA_notes.pdf.md | 116 | 0.3764 |

- Engineering JSON: valid; not_found=false; section types=points.
- Validation: checked=3; supported=2; removed=1; passed=false; mode_compliant=true; retries=1.

| Step | Seconds |
|---|---:|
| planner | 3.97 |
| retrieve | 21.28 |
| dispatch | 0.00 |
| fanout | 0.00 |
| engineering | 7.33 |
| trend | 1.23 |
| pedagogy | 6.93 |
| validation | 3.10 |
| prepare_retry_1 | 0.01 |
| engineering_retry_1 | 7.57 |
| pedagogy_retry_1 | 6.77 |
| validation_retry_1 | 3.28 |
| **Total** | **61.48** |

| Chat step | prompt_eval_count | eval_count | JSON valid | Call seconds | Context note |
|---|---:|---:|---|---:|---|
| planner | 444 | 129 | valid | 3.773 |  |
| engineering | 2870 | 236 | valid | 7.328 |  |
| trend | 1168 | 19 | valid | 6.111 |  |
| pedagogy | 310 | 281 | valid | 6.927 |  |
| validation | 1735 | 67 | valid | 3.080 |  |
| engineering_retry_1 | 2907 | 227 | valid | 7.564 |  |
| pedagogy_retry_1 | 301 | 244 | valid | 6.766 |  |
| validation_retry_1 | 1705 | 67 | valid | 3.269 |  |

**Final rendered answer**

```text
MESSAGE: Some content was removed because the cited notes did not support it.
SUMMARY: A singly linked list has nodes with information and a pointer to the next node. To add a node at the start, create a new node and make it point to the current first node, then update the first node pointer to the new node.
SECTION Key points:
- Nodes in a singly linked list have information and a pointer to the next node. [cites c3]
EXAM TIP: Start with the direct answer, then explain the supported points in order.
KEY TERMS: singly linked list, nodes, information part, next pointer field, insertion at the front
NOT COVERED: doubly linked list
INDUSTRY: Not stated in the provided sources.
SOURCES: DSA_notes.pdf.md p.123; DSA_notes.pdf.md p.124
```

### How is a binomial probability distribution defined, and what do n and p represent?

- Planner: in_scope=true; subject=Mathematics for Computer Science; topic=Binomial Probability Distribution; mode=explain; marks=null; entities=[].
- Sub-queries: “definition of binomial probability distribution”; “meaning of n in binomial distribution”; “meaning of p in binomial distribution”.

| Chunk id | File | Page | Distance |
|---|---|---:|---:|
| c1 | maths_3_notes.md | 10 | 0.329 |
| c2 | maths_3_notes.md | 8 | 0.329 |
| c3 | maths_3_notes.md | 9 | 0.329 |
| c4 | maths_3_notes.md | 11 | 0.3744 |
| c5 | maths_3_notes.md | 12 | 0.3744 |
| c6 | maths_3_notes.md | 20 | 0.3883 |
| c7 | maths_3_notes.md | 18 | 0.393 |
| c8 | maths_3_notes.md | 19 | 0.3955 |
| c9 | maths_3_notes.md | 28 | 0.4411 |

- Engineering JSON: valid; not_found=true; section types=none.
- Validation: checked=0; supported=0; removed=0; passed=true; mode_compliant=true; retries=0.

| Step | Seconds |
|---|---:|
| planner | 4.19 |
| retrieve | 24.79 |
| dispatch | 0.00 |
| fanout | 0.00 |
| engineering | 113.10 |
| trend | 1.01 |
| pedagogy | 0.00 |
| validation | 0.00 |
| **Total** | **143.12** |

| Chat step | prompt_eval_count | eval_count | JSON valid | Call seconds | Context note |
|---|---:|---:|---|---:|---|
| planner | 442 | 122 | valid | 3.751 |  |
| engineering | 2050 | 4660 | valid | 113.097 | HIGH: output alone exceeds 4096 |
| trend | 669 | 19 | valid | 111.769 |  |

**Final rendered answer**

```text
MESSAGE: Not found in your notes. Try another wording or check your textbook.
EXAM TIP: Start with the direct answer, then explain the supported points in order.
INDUSTRY: Not stated in the provided sources.
SOURCES: 
```

### What does statistical learning mean in machine learning, and how does it use data?

- Planner: in_scope=true; subject=Machine Learning; topic=Statistical learning in machine learning; mode=explain; marks=null; entities=[].
- Sub-queries: “definition of statistical learning in machine learning”; “use of data in statistical learning”; “examples of statistical learning in machine learning”.

| Chunk id | File | Page | Distance |
|---|---|---:|---:|
| c1 | ML_notes.pdf.md | 6 | 0.3342 |
| c2 | ML_notes.pdf.md | 7 | 0.3342 |
| c3 | ML_notes.pdf.md | 8 | 0.3342 |
| c4 | ML_notes.pdf.md | 1 | 0.3632 |
| c5 | ML_notes.pdf.md | 1 | 0.3632 |
| c6 | ML_notes.pdf.md | 2 | 0.3632 |
| c7 | ML_notes.pdf.md | 14 | 0.4082 |

- Engineering JSON: valid; not_found=false; section types=points.
- Validation: checked=2; supported=1; removed=1; passed=false; mode_compliant=true; retries=1.

| Step | Seconds |
|---|---:|
| planner | 3.41 |
| retrieve | 15.98 |
| dispatch | 0.00 |
| fanout | 0.00 |
| engineering | 6.37 |
| trend | 4.26 |
| pedagogy | 5.59 |
| validation | 2.37 |
| prepare_retry_1 | 0.00 |
| engineering_retry_1 | 6.04 |
| pedagogy_retry_1 | 4.37 |
| validation_retry_1 | 1.96 |
| **Total** | **50.39** |

| Chat step | prompt_eval_count | eval_count | JSON valid | Call seconds | Context note |
|---|---:|---:|---|---:|---|
| planner | 441 | 120 | valid | 3.136 |  |
| engineering | 2792 | 193 | valid | 6.367 |  |
| trend | 1373 | 137 | valid | 8.365 |  |
| pedagogy | 267 | 224 | valid | 5.589 |  |
| validation | 1381 | 67 | valid | 2.371 |  |
| engineering_retry_1 | 2822 | 175 | valid | 6.041 |  |
| pedagogy_retry_1 | 212 | 153 | valid | 4.371 |  |
| validation_retry_1 | 954 | 48 | valid | 1.953 |  |

**Final rendered answer**

```text
MESSAGE: Some content was removed because the cited notes did not support it.
SUMMARY: Statistical learning focuses on learning from data patterns for predictions, unlike traditional methods that rely on strict assumptions and hypothesis testing.
SECTION Key points:
- Statistical learning focuses on learning from data patterns for predictions, unlike traditional methods that rely on strict assumptions and hypothesis testing. [cites c2]
EXAM TIP: Start with the direct answer, then explain the supported points in order.
KEY TERMS: Statistical learning, Machine learning, Predictions, Decisions, Strict assumptions, Hypothesis testing
INDUSTRY: Statistical learning in machine learning involves training models to recognize patterns in data, which can then be used to make predictions or decisions. In industry, this process is part of a broader system that includes data collection, feature processing, model training, validation, deployment, and monitoring. Google notes that a real production ML system is more than just the model itself, emphasizing the importance of the entire lifecycle from defining use cases to ongoing maintenance.; label=Curated note: Machine Learning in industry
SOURCES: ML_notes.pdf.md p.7
```

### recipe for biryani

- Planner: in_scope=false; subject=null; topic=recipe; mode=explain; marks=null; entities=[].
- Sub-queries: “recipe for biryani”; “biryani preparation”; “biryani ingredients”.

| Chunk id | File | Page | Distance |
|---|---|---:|---:|
| none | — | — | — |

- Engineering JSON: not called (planner exited before Engineering); not_found=not returned; section types=none.
- Validation: checked=0; supported=0; removed=0; passed=false; mode_compliant=not measured; retries=0.

| Step | Seconds |
|---|---:|
| planner | 3.21 |
| early_exit | 0.00 |
| **Total** | **3.24** |

| Chat step | prompt_eval_count | eval_count | JSON valid | Call seconds | Context note |
|---|---:|---:|---|---:|---|
| planner | 431 | 98 | valid | 3.023 |  |

**Final rendered answer**

```text
MESSAGE: This study assistant answers questions about the documents in your VTU study library.
INDUSTRY: Not stated in the provided sources.
SOURCES: 
```

## Run status and remaining checks

- Full evaluation: 23 questions in v1 and v2 (46 metric rows), 243 Ollama chat calls. The harness ran each question through v1 then v2; it did not run all v1 rows first and then all v2 rows.
- Collection note: the first full pass completed but its post-processor mistakenly treated the harness's final summary text as JSON, so it saved no metrics. The corrected second pass produced the 46 rows below; the reported 1,746.1-second duration is for that successful pass only.
- Docs/06 section 4.4 already mentions `opt_in` and its separate-card rules; it was left unchanged. Docs/03 now records the confirmed choice.
- No code, tests, configuration, data sources, database, `.env`, dependency lockfiles, or Ollama settings were changed. The allowed Docs/03 and Docs/QUALITY_REPORT.md updates are the only edits.
- Not tested: UI button rendering/click, manual 1–5 owner rubric, HTTP behavior, and `ollama list`/`ollama ps` CLI execution.

## Interrupted evaluation rerun — 2026-10-14 22:45:57 +05:30

- **Status:** INTERRUPTED by request; not a completed evaluation.
- **Completed:** 15 of 23 questions have paired v1/v2 metric rows (30 partial rows).
- **In progress at stop:** Question 16, “Which data quality concerns can affect a machine-learning process?”; no complete metric row was recorded for it.
- **Metrics:** No aggregate or target pass/fail is reported from this partial run.
- **Raw partial trace preserved at:** `C:\Users\NISHANTH\AppData\Local\Temp\vtu-agent-simplification-2d2c87caf6c34ed192d50968774b651a.log`.
- **Process check:** The evaluator process stopped; Ollama remained running. No new benchmark was started.

## Phase 1 answer quality and selected exam formats — 2026-10-29

- Explicit UI format selections route through V2 for that request while Auto mode continues to follow the existing ANSWER_V2 flag; the global default remains unchanged.
- Improved target detail for 2-, 5-, and 10-mark answers, multi-point cited fallback, default four-point answer guidance, and Study History format labels. Validation no longer deletes a cited claim solely because the validator omitted a verdict; it labels that claim unverified.
- Added tests/test_phase1_answer_quality.py and expanded tests/test_answer_v2.py.
- Focused tests: 42 passed. Full suite is not complete because a Phase 2 TestClient startup stalls in the Windows asyncio loopback socketpair fallback before the test body.
- Real Ollama answer examples are not tested: the local embedding call failed with ConnectionError before retrieval/chat. .env was not read; model settings were untouched.
- Next: verify the local Ollama service/models, manually inspect Auto and 2/5/10 outputs with real notes, address the isolated Windows TestClient startup hang, then rerun pytest.

- Follow-up verification: pytest with the known end-to-end case deselected also stopped progressing at about 43% and was interrupted. No full-suite pass is claimed.

## Industry bullet and ten-mark follow-up — 2026-10-29

- Industry results now carry a structured bullet list selected by the trend agent from retrieved local notes. The code rejects bullets that are not exact source sentences and falls back to exact cleaned sentences; the Ask and History pages render the bullet list.
- A 10-mark request now runs two broader retrieval queries with k=12, and final validation fills gaps from distinct, verbatim cited notes up to ten points. If fewer points exist in the retrieved evidence, the response states the supported count.
- Focused verification: 47 passed. Visual rendering and real local Ollama output remain not tested because the local embedding call previously failed before retrieval.
- Preserved the local-only industry boundary. No curated trend data, app.db, model settings, .env, database schema, or dependencies were touched.
