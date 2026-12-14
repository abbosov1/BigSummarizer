# BigSummarizer — Offline Operation Guide

BigSummarizer is designed to run completely offline after open-weight models are cached locally.

## 1. Pre-Download Models (While Online)
```bash
export HF_HOME=./models_cache/huggingface
.venv/bin/python -c "
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
for m in ['sshleifer/distilbart-cnn-12-6', 'google/mt5-small']:
    AutoTokenizer.from_pretrained(m)
    AutoModelForSeq2SeqLM.from_pretrained(m)
"
```

## 2. Enable Offline Mode
In `.env`:
```env
AI_OFFLINE_MODE=true
HF_HOME=./models_cache/huggingface
```
All summarization, parsing, semantic chunking, insights extraction, and RAG workflows now operate with zero external internet access.
