---
title: BigSummarizer
emoji: 📖
colorFrom: blue
colorTo: green
sdk: static
app_file: index.html
pinned: false
---

# BigSummarizer

Public browser demo by Abbosov.

E5 model and tokenizer from [Xenova/multilingual-e5-small](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78), based on intfloat/multilingual-e5-small. Browser runtime uses ONNX Runtime Web.

OCR uses Tesseract.js and tessdata_fast (Apache 2.0). Text and office files are processed in-browser with PDF.js and fflate.
