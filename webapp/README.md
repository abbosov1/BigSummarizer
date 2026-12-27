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

[Open the live example](https://abbosov-bigsummarizer.static.hf.space/?demo=1) or select **Namuna PDF’ni ochish** for a fictional three-page solar energy report, or open up to six of your own documents. Choose a summary style, inspect the important figures, search a phrase or ask a question about a specific page. Click a citation to open the original PDF. Matching text is highlighted when the text layer permits it. The claim checker flags mismatched numbers and some negations. It cannot establish factual truth.

Ask “Qishda nega umumiy tarmoqdan foydalanildi?” to see a cause and its consequence, or “Аризани неча кунда кўриб чиқишади?” to find the review period. Use **Sahifani tushuntir** in the PDF viewer for a single-page overview. With multiple files, “Ariza muddatlarini solishtir” looks for a deadline in each one separately.

The static app processes files in the browser. It uses layout, section headings, surrounding text and word forms to rank evidence. Optional summarization and translation run in WebAssembly workers. Browsers may cache downloaded weights. On the repository’s loopback server, optional Qwen3 and E5 inference can process selected text and questions in a local Python process. These Python models are unavailable on static hosting.

The tab retains up to 20 questions. Changing files or scope clears the conversation. Each PDF is limited to the first 160 pages. The limits are 35 MiB per file, 600,000 characters across the collection and 180,000 characters per paste. Large scans and neural generation can be slow.

## Components

- PDF.js, fflate, Tesseract.js and tessdata_fast read PDF, Office and image inputs. Text, Markdown and CSV work without OCR.
- [Multilingual E5 small](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78) from intfloat, via ONNX Runtime Web, optionally ranks up to 24 candidate passages. Matches based only on meaning are shown as tentative leads.
- [DistilBART CNN 12-6](https://huggingface.co/Xenova/distilbart-cnn-12-6/tree/a6c58857723a89bde6162f7cd64a80fd644711f6) is an English summarizer, approximately 365 MB with quantized weights. Its news-domain training does not guarantee accurate technical prose.
- [NLLB-200 distilled 600M](https://huggingface.co/Xenova/nllb-200-distilled-600M/tree/261c31d1a5732c67cdd16d80e8d6088507c7ccea) is optional for Uzbek Latin, Russian and English translation, approximately 915 MB. [Model card and license](https://huggingface.co/facebook/nllb-200-distilled-600M) cover research and noncommercial use (CC BY-NC 4.0). This translation path is a portfolio demonstration.
- Transformers.js and the ONNX Runtime Web WASM loader are served alongside their licenses. Weights for the two optional neural text models are fetched at pinned revisions on demand. Failed downloads leave the extractive workflow available.

When precision matters, use the original page. Translation, decoding, OCR and layout extraction can all change meaning. The app does not train models on uploaded files.
