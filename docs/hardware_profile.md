# BigSummarizer — Local Hardware Profile

Measured on the development host during Phase 1:

- **OS:** Ubuntu 24.04 LTS (`x86_64`)
- **CPU:** 16 logical cores
- **RAM:** 15 GiB total (~5.5 GiB available under normal desktop load)
- **Swap:** 4 GiB
- **GPU:** None active (`nvidia-smi` unavailable — CPU-only execution mode)
- **Tooling:** Python 3.12.3, Node.js 26.1.0, Docker 29.1.3

## Resource Guardrails
1. **Single Active Heavy Model (`AI_MAX_LOADED_MODELS=1`):** Avoid loading multiple large seq2seq models concurrently in RAM. Use an LRU cache that evicts idle models before loading a new one.
2. **Thread Control:** Cap PyTorch CPU threads (`OMP_NUM_THREADS` / `torch.set_num_threads`) to 8–12 so PostgreSQL, FastAPI, and the OS remain responsive.
3. **Device Auto-Detection:** All inference and training scripts select `cuda` automatically if a GPU becomes available, otherwise fall back cleanly to `cpu`.
4. **Fine-Tuning Strategy:** Use LoRA/PEFT with small batch sizes, gradient accumulation, and checkpoint resumption so training works reliably on modest hardware or intermittent free compute.
