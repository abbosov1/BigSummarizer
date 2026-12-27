# BigSummarizer release candidate — 27 December 2026

The live HF Space revision bdc29e130f42ba98959ee252af0ebb27bce61b9b overwrote only analysis.mjs and models.mjs from an older GitHub implementation. The newer app.js expects searchForm, isFollow, namedSubject, supportsSubject, semanticCandidates and releaseRank; the first missing export prevented app startup. The coherent reader baseline is public Space revision 78724331f5f793fb1805f40298738d061dd33168. This branch restores its 15 changed source/fixture files into webapp and merges the newer signed numeric, polarity, quote and selection improvements into the compatible engine. It keeps PDF citations, page explanation, multiple-document comparison and larger limits (no deletion of Space-only features).

Deployment: after reviewed tests, replace the Space's analysis.mjs and models.mjs together, as a single revision, from this coherent branch. Confirm the other recovered files still match previous revision before using this minimal update; otherwise publish the matching manifest-backed source set and preserve unrelated assets. Do not delete existing files or blindly sync GitHub root. Do not upload the old app.js from the first review commit. Verify live page opens paste dialog, analyzes Uzbek/Russian/English source text, searches an answer, rejects an unrelated question, opens sample PDF and citations. Optional model download/translation and local Qwen3 must be separately checked before claiming they work.

Run:
```sh
node --test tests/test_web_summary.mjs
node --experimental-vm-modules --test tests/test_space_contract.mjs
node benchmarks/web_eval.mjs
```

No new model has been trained. The fixture measures factual selection, not overall model accuracy. The Space is static and uses optional DistilBART English summarization and NLLB translation, not local Python. Prior model weights and licensing remain unchanged.
