# AgentBench Studio v0.2 — tool reliability workbench

V3: V3 adds adaptive verification, 180 matched task-condition variants per policy, silent-stale failure analysis, per-policy traces and CSV export. Follow the parent upgrade guide for updated examples and limitations.
## Try it
Custom order: warehouse A, quantity 6, stock 8. Choose a stale cache, run reactive, then verifier. Compare four baseline policies on identical hidden inventory and tool fault. Switch first-call timeout to examine retry recovery. Run the fixed 60-task benchmark.

## What is trained
None of the four default policies learns weights. They are executable decision policies with fixed rules. The task environment injects clean, timeout and stale responses. The optional LLM can be connected to an existing model through a chat-completions server and receives the request plus observed tool results, not hidden truth. See README for configuration.

## External resources
- Tau-bench: https://github.com/sierra-research/tau-bench (repository directs users to newer benchmark versions). External tool-agent-user benchmark; run separately and document dataset version.
- Berkeley Function Calling Leaderboard: https://gorilla.cs.berkeley.edu/leaderboard.html — tool-calling evaluation.
- W&B: https://wandb.ai — optional tracking. Record dataset version, policy/model, seed, trial outcome, token usage, tool calls and failure category.
- vLLM: https://docs.vllm.ai/ — optional inference server.
Extend with actual model evaluation, identical task seeds and same tool API. Fine-tuning is not a prerequisite; if using PEFT, train on separate tool-selection traces and compare held-out performance with pretrained baseline. Avoid leakage of expected answers and test tasks.
