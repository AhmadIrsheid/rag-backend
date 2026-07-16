import config
from transformers import pipeline as hf_pipeline

try:
    from deepeval.test_case import LLMTestCase
    from deepeval.metrics import FaithfulnessMetric, AnswerRelevancyMetric
    from deepeval.models.base_model import DeepEvalBaseLLM
except ImportError:
    print("[!] DeepEval not installed.")

JUDGE_MODEL_NAME = "Qwen/Qwen2.5-1.5B-Instruct"


class LocalJudge(DeepEvalBaseLLM):
    def __init__(self):
        print("[*] Loading Judge Model: " + JUDGE_MODEL_NAME)
        self._pipe = hf_pipeline(
            "text-generation",
            model=JUDGE_MODEL_NAME,
            do_sample=False,
        )

    def load_model(self):
        return self._pipe

    def generate(self, prompt):
        messages = [{"role": "user", "content": prompt}]
        out = self._pipe(messages, max_new_tokens=1024)
        raw_text = out[0]["generated_text"][-1]["content"].strip()
        
        # Extract JSON block to prevent JSONDecodeError from extra text
        start = raw_text.find('{')
        end = raw_text.rfind('}')
        if start != -1 and end != -1:
            return raw_text[start:end+1]
        
        return raw_text

    async def a_generate(self, prompt):
        return self.generate(prompt)

    def get_model_name(self):
        return JUDGE_MODEL_NAME


def evaluate_rag_response(query, answer, context_chunks):
    print("=" * 40)
    print("=== RUNNING LOCAL RAG EVALUATION ===")
    print("=" * 40)
    try:
        retrieved_texts = [d.page_content for d in context_chunks]
        test_case = LLMTestCase(
            input=query,
            actual_output=answer if answer else "(generation failed)",
            retrieval_context=retrieved_texts,
        )
        local_judge = LocalJudge()
        faithfulness = FaithfulnessMetric(threshold=0.7, model=local_judge)
        relevancy = AnswerRelevancyMetric(threshold=0.7, model=local_judge)
        print("[*] Calculating scores...")
        for metric in [faithfulness, relevancy]:
            metric.measure(test_case)
            print("  " + metric.__class__.__name__ + ": " + str(round(metric.score, 2)) + " | passed=" + str(metric.is_successful()) + " | " + str(metric.reason))
        print("=== Evaluation Complete ===")
    except Exception as e:
        print("[!] Evaluation failed: " + str(e))
