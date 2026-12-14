"""Phase 2 — AI inference, evaluation metrics, and Model Router tests."""

from ai.embeddings.embedder import HashEmbedder
from ai.evaluation.metrics import (
    BenchmarkSample,
    compute_compression_ratio,
    compute_number_preservation,
    compute_repetition_rate,
    compute_rouge,
    compute_semantic_similarity,
    evaluate_summarizer,
)
from ai.inference.summarizer import ExtractiveSummarizer, SummarizationParams
from ai.routing.router import ModelRouter


def test_extractive_summarizer_and_metrics():
    text = (
        "BigSummarizer analyzes long documents using open-source local models. "
        "In 2025, organizations processed over 15000 pages per month with zero paid APIs. "
        "Hierarchical summarization preserves key facts, dates, and numerical metrics. "
        "Users can export structured summaries to PDF, DOCX, TXT, and Markdown formats."
    )
    ref = (
        "BigSummarizer summarizes long documents locally with zero paid APIs, processing "
        "15000 pages per month while preserving facts and supporting multi-format export."
    )

    summarizer = ExtractiveSummarizer()
    res = summarizer.summarize(text, SummarizationParams(max_length=45, min_length=15))
    assert res.summary
    assert res.output_words <= res.input_words

    rouge = compute_rouge(res.summary, ref)
    assert rouge["rouge1"] > 0.2
    assert compute_compression_ratio(text, res.summary) <= 1.0
    assert compute_repetition_rate(res.summary) < 0.2
    assert compute_number_preservation(text, res.summary) == 1.0
    assert compute_semantic_similarity(ref, res.summary, HashEmbedder()) > 0.15
    assert compute_semantic_similarity(ref, ref, HashEmbedder()) > 0.99


def test_evaluate_summarizer_pipeline():
    samples = [
        BenchmarkSample(
            sample_id="s1",
            language="en",
            source_text=(
                "Solar capacity grew by 42 percent in 2024 across Europe. "
                "Battery storage installations doubled to 18 gigawatt-hours. "
                "Grid modernization remains critical for peak reliability."
            ),
            reference_summary="European solar grew 42 percent and battery storage reached 18 GWh in 2024.",
        ),
        BenchmarkSample(
            sample_id="s2",
            language="uz",
            source_text=(
                "Toshkentda 2025 yilda 12 ta yangi ilmiy laboratoriya ochildi. "
                "Talabalar sun'iy intellekt va katta ma'lumotlar bo'yicha tadqiqotlar olib bormoqda. "
                "Loyihalar ochiq kodli texnologiyalarga asoslangan."
            ),
            reference_summary="2025 yilda Toshkentda 12 ta ochiq kodli AI laboratoriyasi ochildi.",
        ),
    ]
    report = evaluate_summarizer(ExtractiveSummarizer(), samples)
    assert report.num_samples == 2
    assert 0.0 <= report.rouge1 <= 1.0
    assert report.peak_rss_mb > 0
    assert report.avg_latency_seconds >= 0


def test_model_router_selection():
    router = ModelRouter()

    r_ext = router.select_route(language="en", mode="extractive")
    assert r_ext.backend == "extractive"

    r_en_fast = router.select_route(language="en", mode="standard", prefer_fast_cpu=True)
    assert r_en_fast.model_name == "sshleifer/distilbart-cnn-12-6"

    r_en_long = router.select_route(
        language="en", mode="detailed", input_words=6000, prefer_fast_cpu=False
    )
    assert r_en_long.model_name == "allenai/led-base-16384"

    r_uz = router.select_route(language="uz", mode="standard")
    assert r_uz.model_name == "google/mt5-small"
