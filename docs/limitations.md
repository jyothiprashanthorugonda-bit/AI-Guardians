# VeritasAI — Limitations & Disclosures

1. **Preliminary Score (Not a Probability):** When implemented in Deliverable 4, `confidence` is a deterministic, **uncalibrated** score derived from `backend/config/scoring.json` (range `0–95`, `null` for `INSUFFICIENT_EVIDENCE`, `FAILED`, or `DEVELOPMENT` mode). It is *not* the statistical probability that a claim is true.
2. **Event Truth ≠ Image Authenticity:** Evidence confirming that a real event occurred does not by itself prove that a submitted photograph depicts that specific event.
3. **Missing EXIF Is Neutral:** Social platforms routinely strip metadata. Missing EXIF is recorded as `UNKNOWN`, never as evidence of tampering.
4. **Reverse Image Search Availability:** If a reverse image search provider is not configured (e.g., Google Cloud Vision Web Detection requires billing), earlier appearances of an image are not checked and that limitation is explicitly noted on reports.
5. **Development Mode:** Without configured LLM and search API keys, the system runs in `DEVELOPMENT` mode and returns `INSUFFICIENT_EVIDENCE` without fabricating findings.
6. **Third-Party AI Processing:** In live mode, uploaded images and captions are transmitted to configured third-party AI providers (e.g., Gemini). Free-tier API data may be retained or used by providers under their terms. EXIF GPS coordinates and user identity are never sent to search providers.
7. **Unofficial Search Fallback:** DuckDuckGo (`ddgs`) fallback search may be rate-limited or change unexpectedly; failures are reported honestly.
8. **AI Observations:** Visual object, landmark, OCR, and manipulation indicator outputs are model observations/hints, not forensic proof.
9. **Rate Limiter Scope:** Deliverable 1 uses an in-memory sliding-window rate limiter suitable for single-process development. Multi-worker production deployments should back rate limiting with a shared store such as Redis (documented for Deliverable 5 deployment).
