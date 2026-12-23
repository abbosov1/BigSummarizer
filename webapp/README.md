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

Open up to six documents, compare four summary lengths and styles, search a phrase or ask a question. Expand a citation to compare the response with the surrounding text. The claim checker flags mismatched numbers and some negations. It cannot establish factual truth.

The default view selects passages locally using layout, headings and evidence across sections. The optional generative draft and translation are slower. They use WebAssembly workers on the device. Browsers may cache the downloaded model files. File contents and prompts stay in this page. Switching documents or reloading clears chat history. Each PDF is limited to 40 pages, each upload to 15 MiB and the collection to 180,000 characters. Use a current desktop browser with ample free memory for neural generation.

## Components

- PDF.js, fflate, Tesseract.js and tessdata_fast read PDF, Office and image inputs. Text, Markdown and CSV work without OCR.
- [Multilingual E5 small](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78) from intfloat, via ONNX Runtime Web, optionally reranks up to 24 evidence passages.
- [DistilBART CNN 12-6](https://huggingface.co/Xenova/distilbart-cnn-12-6/tree/a6c58857723a89bde6162f7cd64a80fd644711f6) is an English summarizer, approximately 365 MB with quantized weights. Its news-domain training does not guarantee accurate technical prose.
- [NLLB-200 distilled 600M](https://huggingface.co/Xenova/nllb-200-distilled-600M/tree/261c31d1a5732c67cdd16d80e8d6088507c7ccea) is optional for Uzbek Latin, Russian and English translation, approximately 915 MB. [Model card and license](https://huggingface.co/facebook/nllb-200-distilled-600M) cover research and noncommercial use (CC BY-NC 4.0). This translation path is a portfolio demonstration.
- Transformers.js and the ONNX Runtime Web WASM loader are served alongside their licenses. Weights for the two optional neural text models are fetched at pinned revisions on demand. Failed downloads leave the extractive workflow available.

When precision matters, use the original page. Translation, decoding, OCR and layout extraction can all change meaning. The app does not train models on uploaded files.
