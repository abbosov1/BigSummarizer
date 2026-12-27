# mT5-base multilingual experiment (not a trained model)

**Status:** preparation code and offline regression tests, no trained adapter or deployment. The pinned data is LR-Sum, [BLT Lab dataset card](https://huggingface.co/datasets/bltlab/lr-sum/tree/deb2e73ce53e42ceda31297a991afa138ee665a8), CC BY 4.0, using public-domain VOA newswire according to its curators. Credit: Chester Palen-Michel and Constantine Lignos, *LR-Sum: Summarization for Less-Resourced Languages*, Findings of ACL 2023, pp. 6829–6844, [doi:10.18653/v1/2023.findings-acl.427](https://aclanthology.org/2023.findings-acl.427/). Keep this credit, license link (https://creativecommons.org/licenses/by/4.0/), dataset revision and description of modifications in any redistribution. News-only training data is not sufficient for the broad document assistant; retain per-domain manual evaluation.

| Configuration | Train | Validation | Test |
|---|---:|---:|---:|
| eng | 20,976 | 2,621 | 2,622 |
| rus | 10,812 | 1,351 | 1,351 |
| uzb | 9,568 | 1,195 | 1,196 |
| Total | 41,356 | 5,167 | 5,169 |

Counts before filtering were checked against the pinned card and dataset viewer. Source file download sizes total approximately 132 MB. The data loader fixes revision, checks counts and honors official splits; exact normalized text/title/id and canonical article URL duplicates are excluded across all languages, prioritizing held-out rows. This does **not** guarantee semantic/near-duplicate separation; audit syndicated and translated duplicates before a quality claim. Each output keeps provenance; manifest checksums prevent silently changing held-out data. Training samples are balanced and deterministic; cap is 9,000 per language, limited by smallest cleaned train group. No corpus or adapter files need to be added to Git.

Base: [google/mt5-base](https://huggingface.co/google/mt5-base/tree/2eb15465c5dd7f72a8f7984306ad05ebc3dd1e1f), Apache-2.0 and approximately 580M parameters, pre-trained only (not a ready summarization model). Its checkpoint is a PyTorch bin, pinned and loaded with weights_only. Use PyTorch 2.6 or later (weights-only security fix); use the installation command appropriate to the CUDA runtime from the official PyTorch site. Example Python 3.11 GPU environment:
```bash
python -m venv .venv
source .venv/bin/activate
pip install 'torch>=2.6,<2.9'
pip install transformers==4.51.3 peft==0.15.2 datasets==3.5.0 accelerate==1.6.0 sentencepiece==0.2.0 psutil pyyaml rouge-score
python -m scripts.train_lrsum_mt5 prepare
python -m scripts.train_lrsum_mt5 train --epochs 2 --source-tokens 768 --train-per-language 9000
python -m scripts.train_lrsum_mt5 evaluate --test-per-language 300
```
The training command is a **prepared but unexecuted GPU recipe**; compatible package versions were chosen, but installation/training not verified here. LoRA q/v rank 16, batch 1 and gradient accumulation 16, checkpointing, BF16 only on supported CUDA devices, no FP16 mT5 overflow risk, no remote logging or upload. Full optimizer/scheduler state and trainer checkpoint are saved by Trainer. Resume with `--resume artifacts/mt5-base-lrsum/checkpoint-N` using exactly the prior configuration/manifest. Use a fresh output directory for a different experiment. The environment must be able to download the ~2.3GB base weights and save checkpoints; recommend 16–24GB CUDA VRAM and 20GB free disk. Run a small pilot first (e.g., `--train-per-language 100 --epochs 1 --output artifacts/mt5-pilot`) to verify memory/time and quality flow; pilot is not a release. Actual GPU memory/time vary and must be measured. No GPU was available in the working cloud; the script refuses a CPU training fallback. No paid compute or user's personal computer was used.

## Evaluation and release gate
Training uses validation loss only and never reads the test split. Evaluate generates held-out predictions after training (300 deterministic examples per language in the default experiment). Compare against the existing local extractive engine. Report per-language ROUGE-1, unsupported numeric outputs, source-supported reference number retention, empty outputs, and truncation. These automatic scores do not prove factuality; number matching does not ensure correct entity-to-value assignment or negation. Inspect stratified blinded samples per language for supported facts, dates/units/signs, named entity fidelity, negation, irrelevant details, and answerability. Retain current browser synthetic regressions (see `tests/test_summary_quality.mjs`) for domain-out-of-distribution coverage and build independent human-validated samples for reports/contracts/notes in Latin and Cyrillic Uzbek, Russian, English. Reject any candidate with invented critical fact on these tests or worse per-language human-reviewed factuality/relevance than the extractive fallback. Require deliberate human review; the script does not promote or upload a model. A new local/hosted inference path must separately be tested end to end, with latency and memory measurements and explicit fallback. The news-only experimental adapter is not wired into the live Space.
