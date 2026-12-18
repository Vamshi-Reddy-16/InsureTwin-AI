# InsureTwin AI model card

InsureTwin combines a deterministic insurance calculation engine with optional
Gemini multimodal extraction, Gemini embeddings, local hybrid retrieval and
bounded Google ADK tool orchestration. The calculation engine is authoritative;
language-model output cannot change payable amounts.

Intended use: research and review of fictional or user-supplied insurance rules,
document evidence and settlement differences. It is not a legal determination,
medical-necessity assessment, fraud classifier, coverage guarantee or payment
processor.

Evaluation: Phase 7 offline results are synthetic and mocked where stated. Live
Gemini/ADK results are maintained separately and are not generalized from small
samples. Known limitations include language coverage, OCR/scanned-document
quality, unsupported policy conditions, external provider availability and the
absence of production authentication operations such as email recovery.
