"""
batch_evaluate.py
=================
Enterprise-grade batch evaluation script for the RAG pipeline.

Features:
  - Full dataset processing (all golden records, no slicing).
  - Per-test-case fault tolerance: errors are caught and logged without
    stopping the rest of the evaluation run.
  - Dual reporting: a machine-readable CSV and a human-readable Markdown file.
  - Professional timestamped logging via the standard `logging` module.
"""

import json
import csv
import logging
import datetime
import traceback
import config
from ingestion import parse_and_chunk
from vector_store import get_embeddings_model, build_or_load_vector_store
from retriever import retrieve_and_rerank
from generator import generate_answer
from evaluation import LocalJudge

from deepeval.test_case import LLMTestCase
from deepeval.metrics import (
    FaithfulnessMetric,
    AnswerRelevancyMetric,
    ContextualPrecisionMetric,
    ContextualRecallMetric,
)


# ---------------------------------------------------------------------------
# Logging Configuration
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Report Constants
# ---------------------------------------------------------------------------
METRIC_THRESHOLD = 0.7
CSV_REPORT_PATH  = config.BASE_DIR / "rag_evaluation_report.csv"
MD_REPORT_PATH   = config.BASE_DIR / "rag_evaluation_report.md"


# ---------------------------------------------------------------------------
# Helper: extract per-metric scores from a DeepEval result object
# ---------------------------------------------------------------------------
def _extract_scores(result) -> tuple[dict, dict]:
    """Return (scores, reasons) dicts extracted from a DeepEval TestResult."""
    scores  = {"Faithfulness": None, "Relevancy": None, "Precision": None, "Recall": None}
    reasons = {"Faithfulness": "N/A",  "Relevancy": "N/A",  "Precision": "N/A",  "Recall": "N/A"}

    for metric in result.metrics_data:
        name = metric.name
        if "Faithfulness" in name:
            scores["Faithfulness"]  = metric.score
            reasons["Faithfulness"] = metric.reason or "N/A"
        elif "Answer Relevancy" in name:
            scores["Relevancy"]  = metric.score
            reasons["Relevancy"] = metric.reason or "N/A"
        elif "Contextual Precision" in name:
            scores["Precision"] = metric.score
        elif "Contextual Recall" in name:
            scores["Recall"] = metric.score

    return scores, reasons


# ---------------------------------------------------------------------------
# Helper: write Markdown report
# ---------------------------------------------------------------------------
def _write_markdown_report(
    rows: list[dict],
    avg_scores: dict,
    total_questions: int,
    failed_count: int,
) -> None:
    """Generate and save the Markdown evaluation report."""
    run_timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    successful_count = total_questions - failed_count

    with open(MD_REPORT_PATH, mode="w", encoding="utf-8") as f:
        # --- Executive Summary ---
        f.write("# RAG Pipeline Evaluation Report\n\n")
        f.write(f"> **Generated:** {run_timestamp}\n\n")
        f.write("---\n\n")
        f.write("## 1. Executive Summary\n\n")
        f.write(
            "This report presents the quantitative evaluation results of the Retrieval-Augmented "
            "Generation (RAG) pipeline against the **CIS Critical Security Controls v8** document. "
            "The evaluation employs an **LLM-as-a-Judge** methodology, using a locally-hosted language "
            "model to score each query-answer pair across four production-grade metrics.\n\n"
        )
        f.write(f"- **Total Questions in Dataset:** {total_questions}\n")
        f.write(f"- **Successfully Evaluated:** {successful_count}\n")
        f.write(f"- **Failed / Skipped:** {failed_count}\n")
        f.write(f"- **Metric Pass Threshold:** {METRIC_THRESHOLD}\n\n")
        f.write("---\n\n")

        # --- System Configuration ---
        f.write("## 2. System Configuration\n\n")
        f.write("| Component | Model / Technology |\n")
        f.write("| :--- | :--- |\n")
        f.write(f"| **Embedding Model** | `{config.EMBEDDING_MODEL_NAME}` |\n")
        f.write(f"| **Reranker** | `{config.RERANKER_MODEL_NAME}` |\n")
        f.write(f"| **Generator LLM** | `{config.GENERATOR_MODEL_NAME}` |\n")
        f.write(f"| **Judge LLM (Evaluator)** | `{config.JUDGE_MODEL_NAME}` |\n")
        f.write("| **Vector Database** | ChromaDB (Weaviate fallback) |\n")
        f.write("| **Framework** | DeepEval |\n\n")
        f.write("---\n\n")

        # --- Metric Definitions ---
        f.write("## 3. Evaluation Metrics\n\n")
        f.write("| Metric | Description |\n")
        f.write("| :--- | :--- |\n")
        f.write("| **Faithfulness** | Measures whether the answer is grounded in the retrieved context (no hallucination). |\n")
        f.write("| **Answer Relevancy** | Measures how directly and completely the answer addresses the query. |\n")
        f.write("| **Contextual Precision** | Evaluates the ranking quality of retrieved chunks (relevant chunks ranked first). |\n")
        f.write("| **Contextual Recall** | Evaluates whether all necessary information was successfully retrieved. |\n\n")
        f.write("---\n\n")

        # --- Per-Question Results Table ---
        f.write("## 4. Detailed Results\n\n")
        f.write("| # | Query | Faithfulness | Relevancy | Precision | Recall | Status |\n")
        f.write("| :--- | :--- | :---: | :---: | :---: | :---: | :---: |\n")
        for row in rows:
            def _fmt(v):
                if v is None:
                    return "N/A"
                return f"{v:.2f}"
            status = "PASS" if row["status"] == "success" else "FAIL/ERROR"
            f.write(
                f"| {row['index']} | {row['question']} "
                f"| {_fmt(row['scores']['Faithfulness'])} "
                f"| {_fmt(row['scores']['Relevancy'])} "
                f"| {_fmt(row['scores']['Precision'])} "
                f"| {_fmt(row['scores']['Recall'])} "
                f"| **{status}** |\n"
            )
        f.write("\n---\n\n")

        # --- Overall Averages ---
        f.write("## 5. Overall System Averages\n\n")
        if successful_count > 0:
            f.write("| Metric | Average Score | % |\n")
            f.write("| :--- | :---: | :---: |\n")
            for key, label in [
                ("Faithfulness", "Faithfulness (No Hallucination)"),
                ("Relevancy",    "Answer Relevancy (On Topic)"),
                ("Precision",    "Contextual Precision (Rank Quality)"),
                ("Recall",       "Contextual Recall (Info Found)"),
            ]:
                avg = avg_scores[key]
                pct = f"{avg * 100:.1f}%" if avg is not None else "N/A"
                avg_str = f"{avg:.4f}" if avg is not None else "N/A"
                f.write(f"| **{label}** | {avg_str} | {pct} |\n")
        else:
            f.write("> No test cases were evaluated successfully.\n")

        f.write("\n---\n\n")
        f.write("*Report generated automatically by `batch_evaluate.py`.*\n")

    log.info("Markdown report saved to: %s", MD_REPORT_PATH)


# ---------------------------------------------------------------------------
# Main Evaluation Function
# ---------------------------------------------------------------------------
def run_batch_evaluation() -> None:
    """
    Full pipeline evaluation:
      1. Load all golden records (no slicing).
      2. Build / load the vector store.
      3. For each record, retrieve context and generate an answer.
      4. Evaluate each test case individually with fault tolerance.
      5. Export results to CSV and Markdown.
    """
    # ------------------------------------------------------------------
    # Step 1: Load the full golden dataset
    # ------------------------------------------------------------------
    dataset_path = config.DATA_DIR / "golden_dataset.json"
    log.info("Loading golden dataset from: %s", dataset_path)
    with open(dataset_path, "r", encoding="utf-8") as f:
        golden_data = json.load(f)
    log.info("Loaded %d golden records for evaluation.", len(golden_data))

    # ------------------------------------------------------------------
    # Step 2: Set up the RAG pipeline (vector store + models)
    # ------------------------------------------------------------------
    log.info("Setting up the vector store and retrieval pipeline...")
    chunks, _ = parse_and_chunk()
    embeddings = get_embeddings_model()
    v_store    = build_or_load_vector_store(chunks, embeddings)

    # ------------------------------------------------------------------
    # Step 3: Initialise the local judge and DeepEval metrics
    # ------------------------------------------------------------------
    log.info("Initializing Local Judge: %s", config.JUDGE_MODEL_NAME)
    judge = LocalJudge()

    faithfulness = FaithfulnessMetric(threshold=METRIC_THRESHOLD, model=judge)
    relevancy    = AnswerRelevancyMetric(threshold=METRIC_THRESHOLD, model=judge)
    precision    = ContextualPrecisionMetric(threshold=METRIC_THRESHOLD, model=judge)
    recall       = ContextualRecallMetric(threshold=METRIC_THRESHOLD, model=judge)
    metrics      = [faithfulness, relevancy, precision, recall]

    # ------------------------------------------------------------------
    # Step 4: Generate answers for every record (build test cases)
    # ------------------------------------------------------------------
    log.info("Generating answers for %d records...", len(golden_data))
    test_cases: list[LLMTestCase]   = []
    case_meta:  list[dict]          = []  # parallel list to keep original question metadata

    for i, record in enumerate(golden_data, start=1):
        log.info("Q%d/%d | Retrieving context for: %s", i, len(golden_data), record["input"])
        try:
            top_context     = retrieve_and_rerank(record["input"], v_store)
            retrieved_texts = [d.page_content for d in top_context]
            answer          = generate_answer(record["input"], top_context)

            test_case = LLMTestCase(
                input=record["input"],
                actual_output=answer,
                expected_output=record["expected_output"],
                retrieval_context=retrieved_texts,
                context=record["context"],
            )
            test_cases.append(test_case)
            case_meta.append({"index": i, "question": record["input"]})
            log.info("  -> Q%d answer generated successfully.", i)

        except Exception:
            log.error("  -> Q%d FAILED during retrieval/generation. Skipping.", i)
            log.debug(traceback.format_exc())

    # ------------------------------------------------------------------
    # Step 5: Evaluate each test case individually (fault-tolerant loop)
    #
    # We call metric.measure(test_case) directly — one metric at a time —
    # instead of using deepeval's evaluate() helper.  This bypasses the
    # async orchestration layer that crashes when the small judge model
    # outputs malformed JSON, and gives us per-metric fault isolation:
    # if Contextual Precision fails, Faithfulness is still recorded.
    # ------------------------------------------------------------------
    log.info("")
    log.info("=" * 60)
    log.info("RUNNING BATCH EVALUATION (%d test cases)", len(test_cases))
    log.info("=" * 60)

    evaluated_rows: list[dict] = []
    total_questions = len(golden_data)

    # Map metric objects to their canonical score-dict key
    metric_map = [
        (faithfulness, "Faithfulness"),
        (relevancy,    "Relevancy"),
        (precision,    "Precision"),
        (recall,       "Recall"),
    ]

    for test_case, meta in zip(test_cases, case_meta):
        log.info(
            "Evaluating Q%d/%d: %s",
            meta["index"], total_questions, test_case.input
        )

        scores  = {"Faithfulness": None, "Relevancy": None, "Precision": None, "Recall": None}
        reasons = {"Faithfulness": "N/A",  "Relevancy": "N/A",  "Precision": "N/A",  "Recall": "N/A"}
        any_success = False

        for metric_obj, key in metric_map:
            try:
                # Synchronous, single-metric call — most fault-tolerant option
                metric_obj.measure(test_case)
                scores[key] = metric_obj.score
                if hasattr(metric_obj, "reason") and metric_obj.reason:
                    reasons[key] = metric_obj.reason
                any_success = True
                log.info("    [%s] score=%.2f", key, metric_obj.score)

            except Exception as exc:
                log.warning(
                    "    [%s] FAILED for Q%d: %s",
                    key, meta["index"], exc,
                )
                log.debug(traceback.format_exc())
                reasons[key] = f"ERROR: {exc}"

        status = "success" if any_success else "error"
        evaluated_rows.append({
            "index":     meta["index"],
            "question":  test_case.input,
            "expected":  test_case.expected_output,
            "generated": test_case.actual_output,
            "scores":    scores,
            "reasons":   reasons,
            "status":    status,
        })
        log.info(
            "  -> Q%d complete | Faith: %s | Relev: %s | Prec: %s | Rec: %s",
            meta["index"],
            f"{scores['Faithfulness']:.2f}" if scores["Faithfulness"] is not None else "N/A",
            f"{scores['Relevancy']:.2f}"    if scores["Relevancy"]    is not None else "N/A",
            f"{scores['Precision']:.2f}"    if scores["Precision"]    is not None else "N/A",
            f"{scores['Recall']:.2f}"       if scores["Recall"]       is not None else "N/A",
        )

    # ------------------------------------------------------------------
    # Step 6: Compute aggregate statistics
    # ------------------------------------------------------------------
    successful_rows = [r for r in evaluated_rows if r["status"] == "success"]
    failed_count    = total_questions - len(successful_rows)

    avg_scores: dict[str, float | None] = {}
    for key in ("Faithfulness", "Relevancy", "Precision", "Recall"):
        valid_scores = [
            r["scores"][key] for r in successful_rows
            if r["scores"][key] is not None
        ]
        avg_scores[key] = sum(valid_scores) / len(valid_scores) if valid_scores else None

    # ------------------------------------------------------------------
    # Step 7: Export CSV report
    # ------------------------------------------------------------------
    log.info("Writing CSV report to: %s", CSV_REPORT_PATH)
    with open(CSV_REPORT_PATH, mode="w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Q#", "Question", "Expected Output", "Generated Output",
            "Faithfulness Score", "Faithfulness Reason",
            "Answer Relevancy Score", "Relevancy Reason",
            "Contextual Precision", "Contextual Recall",
            "Status",
        ])
        for row in evaluated_rows:
            writer.writerow([
                row["index"],
                row["question"],
                row["expected"],
                row["generated"],
                row["scores"]["Faithfulness"],
                row["reasons"]["Faithfulness"],
                row["scores"]["Relevancy"],
                row["reasons"]["Relevancy"],
                row["scores"]["Precision"],
                row["scores"]["Recall"],
                row["status"],
            ])

    # ------------------------------------------------------------------
    # Step 8: Export Markdown report
    # ------------------------------------------------------------------
    log.info("Writing Markdown report to: %s", MD_REPORT_PATH)
    _write_markdown_report(
        rows=evaluated_rows,
        avg_scores=avg_scores,
        total_questions=total_questions,
        failed_count=failed_count,
    )

    # ------------------------------------------------------------------
    # Step 9: Print final summary to terminal
    # ------------------------------------------------------------------
    log.info("")
    log.info("=" * 60)
    log.info("EVALUATION COMPLETE — SYSTEM AVERAGE SCORES")
    log.info("=" * 60)
    for key, label in [
        ("Faithfulness", "Faithfulness (No Hallucination)"),
        ("Relevancy",    "Answer Relevancy (On Topic)    "),
        ("Precision",    "Contextual Precision (Ranking) "),
        ("Recall",       "Contextual Recall (Coverage)   "),
    ]:
        val = avg_scores[key]
        pct = f"{val * 100:.2f}%" if val is not None else "N/A"
        log.info("  %-40s %s", label, pct)
    log.info("=" * 60)
    log.info("CSV Report  : %s", CSV_REPORT_PATH.name)
    log.info("MD  Report  : %s", MD_REPORT_PATH.name)
    log.info(
        "Processed   : %d / %d   |   Failed: %d",
        len(successful_rows), total_questions, failed_count,
    )


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    run_batch_evaluation()