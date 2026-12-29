#!/usr/bin/env python3
"""Reproducible AI summarization benchmark runner for BigSummarizer."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from ai.evaluation.metrics import BenchmarkSample, EvaluationReport, evaluate_summarizer
from ai.inference.summarizer import ExtractiveSummarizer, HuggingFaceSummarizer, SummarizationParams

BUILTIN_SAMPLES = [
    BenchmarkSample(
        sample_id="en-research-01",
        language="en",
        source_text=(
            "Modern solar photovoltaics have achieved remarkable cost reductions over the past decade. "
            "Between 2014 and 2024, utility-scale solar electricity costs declined by 72 percent globally, "
            "driven by silicon wafer efficiency gains and automated manufacturing. "
            "Grid operators still face intermittency challenges during evening peak demand. "
            "Lithium-iron-phosphate battery storage deployments rose by 140 percent in 2024 to address "
            "this gap, enabling four-hour dispatchable renewable power across major regional grids."
        ),
        reference_summary=(
            "Utility-scale solar costs fell 72 percent between 2014 and 2024 due to efficiency and "
            "manufacturing improvements, while LFP battery deployments grew 140 percent in 2024 to "
            "mitigate evening grid intermittency."
        ),
    ),
    BenchmarkSample(
        sample_id="en-finance-02",
        language="en",
        source_text=(
            "In Q4 2025, Meridian Logistics reported consolidated revenue of 480 million dollars, "
            "representing an 18 percent year-over-year increase. Operating margin expanded from 9.2 "
            "percent to 11.5 percent after route optimization reduced fuel consumption by 14 million "
            "liters. Management projects 2026 capital expenditure of 65 million dollars focused on "
            "warehouse robotics and cold-chain expansion across three European corridors."
        ),
        reference_summary=(
            "Meridian Logistics grew Q4 2025 revenue 18 percent to 480 million dollars and raised "
            "operating margin to 11.5 percent via route optimization, with 65 million dollars planned "
            "for 2026 robotics and cold-chain capex."
        ),
    ),
    BenchmarkSample(
        sample_id="uz-tech-01",
        language="uz",
        source_text=(
            "O'zbekistonda raqamli infratuzilmani rivojlantirish doirasida 2025 yilda ma'lumotlar "
            "markazlari quvvati 45 foizga oshdi. Universitetlar va texnoparklar sun'iy intellekt "
            "bo'yicha ochiq kodli loyihalarni qo'llab-quvvatlash uchun yangi laboratoriyalar ochdi. "
            "Ekspertlar fikricha, mahalliy til modellarini rivojlantirish uchun sifatli o'zbekcha "
            "korpuslar va ochiq benchmarklar yaratish eng ustuvor vazifa hisoblanadi."
        ),
        reference_summary=(
            "2025 yilda O'zbekistonda ma'lumotlar markazlari quvvati 45 foizga oshdi va ochiq kodli "
            "AI laboratoriyalari ochildi; ekspertlar sifatli o'zbekcha korpus va benchmarklar "
            "yaratishni ustuvor vazifa deb biladi."
        ),
    ),
    BenchmarkSample(
        sample_id="ru-science-01",
        language="ru",
        source_text=(
            "Исследователи проанализировали 120 клинических отчетов за 2023–2025 годы, посвященных "
            "ранней диагностике сердечно-сосудистых заболеваний. Применение алгоритмов машинного "
            "обучения повысило точность выявления рисков на 16 процентов по сравнению со стандартными "
            "шкалами оценки. Авторы подчеркивают необходимость независимой валидации моделей на "
            "многоцентровых данных перед широким внедрением в клиниках."
        ),
        reference_summary=(
            "Анализ 120 клинических отчетов показал, что алгоритмы машинного обучения повышают "
            "точность ранней оценки сердечно-сосудистых рисков на 16 процентов, но требуют "
            "независимой многоцентровой валидации."
        ),
    ),
]


def render_markdown(reports: list[EvaluationReport]) -> str:
    lines = [
        "# BigSummarizer — Phase 2 Benchmark Report",
        "",
        f"Generated: `{datetime.now(UTC).isoformat()}`",
        f"ROUGE protocol: `{reports[0].rouge_protocol}`; Unicode data `{reports[0].rouge_unicode_version}`" if reports else "",
        "",
        "| Model | Samples | ROUGE-1 | ROUGE-2 | ROUGE-L | SemSim | NumPres | CompRatio | RepRate | Avg Latency (s) | Peak RSS (MB) |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in reports:
        lines.append(
            f"| `{r.model_name}` | {r.num_samples} | {r.rouge1:.4f} | {r.rouge2:.4f} | "
            f"{r.rougeL:.4f} | {r.semantic_similarity:.4f} | {r.number_preservation:.4f} | "
            f"{r.compression_ratio:.4f} | {r.repetition_rate:.4f} | {r.avg_latency_seconds:.3f} | "
            f"{r.peak_rss_mb:.1f} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run BigSummarizer model benchmarks.")
    parser.add_argument(
        "--models",
        nargs="+",
        default=["extractive-tfidf-v1"],
        help="Model names to benchmark (use 'extractive-tfidf-v1' or HuggingFace repo IDs).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("benchmarks/results"),
        help="Directory to write JSON and Markdown benchmark reports.",
    )
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    params = SummarizationParams(max_length=90, min_length=25, num_beams=2)
    reports: list[EvaluationReport] = []
    json_path = args.output_dir / "unicode_rouge_v1_benchmark.json"
    md_path = args.output_dir / "unicode_rouge_v1_benchmark.md"
    if json_path.exists() or md_path.exists():
        raise FileExistsError("Preserve existing benchmark artifacts; choose a fresh --output-dir.")

    for model_name in args.models:
        if model_name == "extractive-tfidf-v1":
            summarizer = ExtractiveSummarizer()
        else:
            summarizer = HuggingFaceSummarizer(model_name=model_name)
        try:
            report = evaluate_summarizer(summarizer, BUILTIN_SAMPLES, params=params)
            reports.append(report)
        finally:
            summarizer.unload()

    json_path.write_text(json.dumps([r.to_dict() for r in reports], indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(reports), encoding="utf-8")
    print(render_markdown(reports))


if __name__ == "__main__":
    main()
