# LR-Sum news extraction evaluation — 2026-12-28 (Uzbekistan local date)

**Status: both candidate experiments rejected for production. No fine-tuning, no new model, no change to the hosted application.** This is a reproducible, bounded CPU-only evaluation of the actual shipped browser extractive path, not a benchmark of a trained 580M model or semantic factuality. All corpus material and predictions remained in memory; this report contains aggregate measurements and reproducibility information only.

## Provenance and scope

- BigSummarizer evaluated source: `8ad9de4e3511051aa1567788ef4486617a554760`, [immutable source](https://github.com/abbosov1/BigSummarizer/tree/8ad9de4e3511051aa1567788ef4486617a554760).
- Corpus: `bltlab/lr-sum`, revision `deb2e73ce53e42ceda31297a991afa138ee665a8`, [pinned dataset card](https://huggingface.co/datasets/bltlab/lr-sum/tree/deb2e73ce53e42ceda31297a991afa138ee665a8). License CC BY 4.0 ([license](https://creativecommons.org/licenses/by/4.0/)). Cite Chester Palen-Michel and Constantine Lignos, *LR-Sum: Summarization for Less-Resourced Languages*, Findings of ACL 2023, 6829–6844, [DOI 10.18653/v1/2023.findings-acl.427](https://aclanthology.org/2023.findings-acl.427/). The curators identify the source as public-domain VOA newswire and release the curated corpus under CC BY 4.0. No articles or reference summaries redistributed here.
- Languages: EN (`eng`), RU (`rus`), UZ (`uzb`); 60 per language in each sampled partition. News articles only; the result does not generalize to legal, meeting, scientific or arbitrary documents. Exact identity deduplication does not guarantee exclusion of semantic, syndicated, translated or near-duplicate article families.
- Verified actual immutable Git blobs:

| File | Git blob SHA-1 |
|---|---|
| `webapp/analysis.mjs` | `2dddf37203cb308db479f8a84aab4bc510d1db05` |
| `webapp/study.mjs` | `67a2b43bc184da0fcd10304c0ab8e0793c263f40` |
| `webapp/reading.mjs` | `8a835e4f11a3723ba8abe810539e6e2bfd60d44d` |
| `webapp/limits.mjs` | `59b641028606205eb60505e1070d4c3e8290bda0` |
| `scripts/train_lrsum_mt5.py` | `2abc0c8464cb59f8149e297ec6111c9290e5a213` |

### Exact Parquet shards

Retrieve only the public revision URL pattern `https://huggingface.co/datasets/bltlab/lr-sum/resolve/deb2e73ce53e42ceda31297a991afa138ee665a8/{config}/{split}-00000-of-00001.parquet`. Before decoding, verify length and SHA-256. All nine shards were verified in the full development experiments; the initial historical test run fetched only the three official test shards. PyArrow read them from memory.

| Config/split | Rows before prep | Bytes | SHA-256 |
|---|---:|---:|---|
| eng/train | 20976 | 48079283 | `2df16925911f6c0df1e39091509fcc1881cf7f810165a65ba83921ee30f447f2` |
| eng/validation | 2621 | 5988387 | `a1952d57879f7e22d0fd986cbf52aedb7d68ff3fb542b8012a5702864a3e3e0c` |
| eng/test | 2622 | 6073493 | `28ecfe90eea70859e7e2de387580f5a39722a2ec2f1952252c1ce2a4b52dd18e` |
| rus/train | 10812 | 39111854 | `bbb96b4fff02d25477a15ef264b34610270d76e831149398c633831e3e8d0e23` |
| rus/validation | 1351 | 4893694 | `fb9d400bf7cdca9a46f7d7567b1a013289ef1df56ab32df0966adf8f6e12b624` |
| rus/test | 1351 | 4943975 | `651caf386df3794a95f937a4098accd98172f094cec7e0440f41d4af780c2f84` |
| uzb/train | 9568 | 18377926 | `493e7459517343d56a4eec517060a19d4c7031bae976592649c76438da089001` |
| uzb/validation | 1195 | 2280233 | `d9e1d9b21a80771335a0b8078f75208edc1f93786d29339053f956ccc6dff9d8` |
| uzb/test | 1196 | 2351255 | `7c136a435760344a012d36112fc8ffd97f32b80fe1cb97346bc4ce273966317a` |

All rows were processed by the repository's `prepare_rows` (NFC/whitespace cleaning and original length, provenance, exact duplicate rules), with test > validation > train priority. The full post-filter split counts match the existing experiment documentation.

| Split | EN | RU | UZ | Total |
|---|---:|---:|---:|---:|
| train | 20903 | 10775 | 9558 | 41236 |
| validation | 2619 | 1351 | 1194 | 5164 |
| test | 2621 | 1349 | 1196 | 5166 |

## Sampling and exclusions (never tune on test)

Every sample is 180 records, 60/language. Use the exact repository `balanced_sample(rows,60,seed=...)` in Python, not a mutable viewer sample or a language-independent random draw. The selection digest is SHA-256 of UTF-8 JSON: `[(r["language"],r["id"],fingerprint(r["text"])) for r in rows]` in selected order, `ensure_ascii=False,separators=(",",":")`. The protected identity group is the union of repository `keys(row)`: exact normalized source/title fingerprints, ID and canonical article URL. Exclude any row with an intersecting group. Reconstruct earlier samples only to exclude those groups; do not evaluate them again when selecting a candidate. All sample partitions below were disjoint by these keys. No near-duplicate semantic claim is made.

| Experiment/partition | Split | Seed | Exact selection SHA-256 |
|---|---|---:|---|
| historical diagnostic | test | 20261228 | `de41aae85d0b83793a13d6bab408433ef996f193632fdfb3a6fe7f7c16a8a5c6` |
| lead hybrid development | train | 20261229 | `4fc7042d608e97a3e2663990c16b193e8bc2e8da26a7b68b8810b95ec9933199` |
| lead hybrid validation | validation | 20261230 | `7cca24d5d718ee177f8c19ab9d969db1f10dd30e96efc8de788daa3119d0cde3` |
| lead hybrid untouched holdout | test | 20261231 | `1cdb16a2b444f80d6d1863a859f4e3617c4b2def430cf72f47a30149677b3dad` |
| protected-anchor development | train | 20270101 | `17381bdbdd24a1eb08bffaf808ddd1ba7f3db2f5ab9587c1f97cfcbe1c2c6e7d` |
| protected-anchor validation | validation | 20270102 | `bfd350a07e0647015e7e56fd06df8189876247473e81dbafe6f3d285012422cc` |
| protected-anchor untouched holdout | test | 20270103 | `f58728a42517736668640092ce074b223f883461d9d9546eec74947e1b397668` |

Exact selection order (using the pinned repository preparation helpers):

```python
from scripts.train_lrsum_mt5 import prepare_rows, balanced_sample, keys, fingerprint
import hashlib, json

# raw[(config, split)] = verified PyArrow shard table.to_pylist().
prepared, drops = prepare_rows(raw)

def sample(rows, seed):
    return balanced_sample(rows, 60, seed=seed)

def groups(rows):
    return set().union(*(keys(r) for r in rows))

def excluding(rows, used_groups):
    return [r for r in rows if not keys(r) & used_groups]

def selection_sha(rows):
    data = [(r["language"],r["id"],fingerprint(r["text"])) for r in rows]
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

historical = sample(prepared["test"], 20261228)
train1 = sample(prepared["train"], 20261229)
val1 = sample(prepared["validation"], 20261230)
used1 = groups(historical + train1 + val1)
# Only sample/evaluate this after freezing lead4 on val1.
holdout1 = sample(excluding(prepared["test"], used1), 20261231)
past = groups(historical + train1 + val1 + holdout1)
assert len(past) == 2880
train2 = sample(excluding(prepared["train"], past), 20270101)
val2 = sample(excluding(prepared["validation"], past), 20270102)
used2 = past | groups(train2 + val2)
# Only sample/evaluate this after freezing anchor2 on val2.
holdout2 = sample(excluding(prepared["test"], used2), 20270103)
assert not groups(holdout2) & used2
```

## Actual browser path and metrics

Use the verified source modules in Node.js 24.24.0 with `--experimental-vm-modules` (in-memory `vm.SourceTextModule` linking relative imports only, no browser model download). The index receives the cleaned article body as a pasted document, exactly like `webapp/app.js` for non-demo short mode; no reference summary or dataset title is provided to inference:

```js
const index = indexPages([{title:'Kiritilgan matn', page:1, text:row.text}], 600000)
const rawShort = digestRows(index,'short')
const current = guide(index,rawShort)
const medium = digestRows(index,'medium')
const lead = index.pool.slice(0,current.length)
const text = rows => rows.map(r=>r.text).join(' ')
```

The baseline is the first matched number of eligible source rows, so it is a serious same-row-budget lead comparison, not a tuned neural comparator. Character lengths differ slightly; report them, not equal-character claims.

- **Literal rows**: count of every selected excerpt exactly contained as a substring in that document's cleaned source body; empty outputs separately. This checks provenance, not entailment, context, role assignment, causal truth or semantic accuracy.
- **Raw reference-term recall**: macro average over documents of `|tokens(reference) ∩ tokens(output)| / |tokens(reference)|` using the actual browser `tokens` (unique normalized/stemmed terms).
- **Source-supported reference-term recall**: same macro measure restricted to reference terms occurring in source body, i.e. `|tokens(reference) ∩ tokens(source) ∩ tokens(output)| / |tokens(reference) ∩ tokens(source)|`. Undefined denominators excluded, not coerced to zero.
- **Unigram F1**: per document multiplicity-aware unigram overlap of Unicode letter/digit strings (NFKC casefold; remove `’‘ʻʼ'` and backtick; tokenize on `[^\W_]+` in Python), harmonic mean of precision and recall, macro average; diagnostic ROUGE-1-like F1, not a standard external ROUGE scorer.
- **Number retention / unsupported**: exact repository Python `numbers()` set, with source body only: each document reference/source intersection contributes its number-set size, retained count is its intersection with output; unsupported count is output minus source. Sum over documents. Measures matching normalized literals, not correct attribution, units, negation or human factuality. Numeric reference counts are small.
- **Entity surface proxy**: collect reference words matched by `[^\W\d_][\w’‘ʻʼ'-]*` with length ≥3 and uppercase initial, except those at beginning or immediately after a terminal punctuation boundary (`.!?…` after whitespace stripping). Normalize with the same NFKC/casefold/apostrophe removal, intersect with source unigram set, count retained in output unigram set; summed per document. This is a deliberately weak surface proxy, not NER, with false positives/negatives especially across scripts and inflections.
- **Compression**: macro mean of `1 − len(output)/len(source)` in Python code points. Mean output chars and row budgets separately. Clipped input as reported by index. None of the historical or subsequent evaluated samples clipped.
- The first experiment used a conservative explicit single-article route only (one document, ≥8 eligible rows, no headings/major/section/subsection), not a generic news classifier. All unchanged/default code paths remain separate. The second protected-anchor experiment uses the same gate and retains every originally selected numeric/polarity-bearing row by identity. No optional article path was shipped.

## A. Historical news diagnostic (180 held-out records; never tune or promote on this sample)

| Method | EN raw/support | RU raw/support | UZ raw/support | Macro raw | Macro support | Unigram F1 | Numbers retained | Entity proxy retained | Mean chars | Char reduction | Literal rows | Empty/unsupported nums |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Actual shipped short | 0.369930/0.488574 | 0.320516/0.443276 | 0.305957/0.416255 | 0.332134 | 0.449369 | 0.129989 | 17/29 | 159/338 | 520.516667 | 0.810806 | 720/720 | 0/0 |
| Matched-row lead | 0.510943/0.658683 | 0.435032/0.575015 | 0.403780/0.534158 | 0.449918 | 0.589285 | 0.156961 | 21/29 | 219/338 | 549.777778 | 0.798818 | 720/720 | 0/0 |
| Actual medium (larger budget) | 0.505962/0.665486 | 0.468155/0.622195 | 0.430249/0.604293 | 0.468122 | 0.630658 | 0.105833 | 22/29 | 217/338 | 990.988889 | 0.637582 | 1436/1436 | 0/0 |
| Short before guide | 0.348892/0.458335 | 0.313968/0.424896 | 0.296140/0.417874 | 0.319667 | 0.433702 | 0.126303 | 15/29 | 154/338 | 500.238889 | 0.814528 | 720/720 | 0/0 |

Actual short retained 90/180 first eligible sentences; guide changed output rows in 108/180. The matched four-row lead had higher raw term recall in 91/180 vs current in 40/180 (49 ties); 45 examples had a lead gain ≥.25. Prespecified severe miss criterion (actual short raw recall <.25 and lead gain ≥.25): EN 7/RU 9/UZ 10, total 26. Failures were content omissions, e.g. central event scope, magnitude or subject omitted in favor of ancillary detail; no raw article contents redistributed. Every language's existing short recall was worse than lead. The initial evidence justified a development-only investigation, not changing the deployed generic summarizer.

## B. Experiment 1 — lead hybrid (rejected)

Predeclare three source-only alternatives within same (at most four) short rows: retain first two or three eligible lead rows and fill from existing guide, or simple gated four-row lead. Skip near duplicates only if actual ordered numeric and polarity signatures agree. Protect short, structured/multi-document non-news by fallback to current digest. Freeze criteria on validation: macro source-supported term recall ≥ current+.05 and ≥ lead−.02; each language not worse than current by >.01; reference number/entity proxy counts ≥ lead−2; all literal/nonempty, no unsupported numeric, ≤4 rows, mean chars ≤lead+5%; all non-news/duplicate fixtures pass. Hybrid only beats the simple choice if ≥.02 additional supported recall or ≥2 additional numbers vs lead without other regression. Freeze selected candidate before drawing new heldout; no tuning on either test sample.

Candidate source (exact UTF-8 text, no trailing newline; SHA-256 `2d5ef746d07b16f15523434288b30e3c00e0fa45dbe8a1467f0703840c1675ea`, evaluated with actual browser `numbers` passed in):

```js
function newsEligible(index){
  return index.docs.size===1 && index.pool.length>=8 &&
    !index.entries.some(r=>r.heading||r.major||r.section||r.sub)
}
function newsPolarity(text){
  const s=text.normalize('NFKC').toLowerCase().replace(/[‘’ʻʼ`]/gu,"'").replace(/\s+/g,' ').trim()
  return /(?:^|[^\p{L}])(?:emas|yo'?q|not|never|no|cannot|не|нет|никогда)(?!\p{L})|(?:maydi|magan|mayman|madi|n't)(?!\p{L})/iu.test(s)
}
function newsDuplicate(a,b,numbers){
  if(a.key===b.key)return true
  const set=new Set(a.words),overlap=b.words.filter(w=>set.has(w)).length
  const sim=overlap/Math.max(1,set.size+b.words.length-overlap)
  return sim>.78 && JSON.stringify(numbers(a.text))===JSON.stringify(numbers(b.text)) &&
    newsPolarity(a.text)===newsPolarity(b.text)
}
function articleRows(index,rows,variant,numbers){
  if(!newsEligible(index)||!rows.length)return rows
  const cap=Math.min(4,rows.length),chosen=[]
  const add=r=>{if(r&&chosen.length<cap&&!chosen.some(p=>newsDuplicate(p,r,numbers)))chosen.push(r)}
  const pool=index.pool
  if(variant==='lead4')pool.forEach(add)
  else{
    pool.slice(0,variant==='lead2'?2:3).forEach(add)
    rows.forEach(add)
    pool.forEach(add)
  }
  return chosen.length===cap?chosen.sort((a,b)=>a.i-b.i):rows
}
```

### Development (180 news articles)

| Method | EN raw/support | RU raw/support | UZ raw/support | Macro raw | Macro support | Unigram F1 | Numbers retained | Entity proxy retained | Mean chars | Char reduction | Literal rows | Empty/unsupported nums |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Current | 0.357872/0.478302 | 0.326008/0.417997 | 0.336173/0.441548 | 0.340017 | 0.445949 | 0.122641 | 11/29 | 163/350 | 545.666667 | 0.792131 | 720/720 | 0/0 |
| Simple lead | 0.510797/0.655988 | 0.451115/0.581967 | 0.419610/0.538921 | 0.460507 | 0.592292 | 0.154840 | 10/29 | 236/350 | 559.122222 | 0.786873 | 720/720 | 0/0 |
| Lead2 + guide | 0.432609/0.575817 | 0.422801/0.545921 | 0.410876/0.530044 | 0.422095 | 0.550594 | 0.147435 | 11/29 | 217/350 | 557.638889 | 0.788232 | 720/720 | 0/0 |
| Lead3 + guide | 0.500657/0.648544 | 0.433143/0.562419 | 0.446340/0.574321 | 0.460047 | 0.595095 | 0.156760 | 14/29 | 236/350 | 563.450000 | 0.785361 | 720/720 | 0/0 |
| Gated lead4 | 0.510797/0.655988 | 0.451115/0.581967 | 0.419610/0.538921 | 0.460507 | 0.592292 | 0.154840 | 10/29 | 236/350 | 559.122222 | 0.786873 | 720/720 | 0/0 |

### Validation (180 news articles)

| Method | EN raw/support | RU raw/support | UZ raw/support | Macro raw | Macro support | Unigram F1 | Numbers retained | Entity proxy retained | Mean chars | Char reduction | Literal rows | Empty/unsupported nums |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Current | 0.357266/0.462128 | 0.358199/0.437513 | 0.321607/0.404653 | 0.345691 | 0.434749 | 0.132404 | 11/36 | 178/375 | 532.661111 | 0.805997 | 719/719 | 0/0 |
| Simple lead | 0.438409/0.568165 | 0.420581/0.529638 | 0.378629/0.485180 | 0.412540 | 0.527650 | 0.153243 | 17/36 | 226/375 | 553.455556 | 0.798584 | 719/719 | 0/0 |
| Lead2 + guide | 0.446641/0.576489 | 0.407271/0.516118 | 0.386320/0.495717 | 0.413411 | 0.529516 | 0.150936 | 12/36 | 223/375 | 564.261111 | 0.794008 | 719/719 | 0/0 |
| Lead3 + guide | 0.442291/0.570286 | 0.401623/0.512480 | 0.390350/0.501381 | 0.411421 | 0.528136 | 0.151921 | 16/36 | 225/375 | 560.533333 | 0.795119 | 719/719 | 0/0 |
| Gated lead4 | 0.438409/0.568165 | 0.420581/0.529638 | 0.378629/0.485180 | 0.412540 | 0.527650 | 0.153201 | 17/36 | 224/375 | 551.977778 | 0.799233 | 719/719 | 0/0 |

179/180 passed eligibility; single short/structured fallback preserved normal output. Lead2 failed numeric/entity noninferiority; lead3 qualified noninferiority but did not improve the matched lead enough to justify complexity. **Frozen choice: lead4**. Validation supported recall .434749→.527650; numbers 11→17/36; entity proxy 178→224/375. All nine actual repository warehouse/frozen policy fixtures, four numeric/polarity duplicate/same-fact checks, and structured fallback passed. Do not reinterpret validation improvements as test outcomes.

### Fresh heldout 1, frozen lead4 only (180 disjoint news articles)

| Method | EN raw/support | RU raw/support | UZ raw/support | Macro raw | Macro support | Unigram F1 | Numbers retained | Entity proxy retained | Mean chars | Char reduction | Literal rows | Empty/unsupported nums |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Current | 0.352023/0.490734 | 0.360630/0.454027 | 0.353342/0.440803 | 0.355332 | 0.461855 | 0.136625 | 22/34 | 203/366 | 547.466667 | 0.796679 | 720/720 | 0/0 |
| Simple lead | 0.439418/0.613798 | 0.398257/0.501497 | 0.376181/0.486459 | 0.404619 | 0.533918 | 0.152068 | 19/34 | 221/366 | 555.972222 | 0.798168 | 720/720 | 0/0 |
| Frozen lead4 | 0.439418/0.613798 | 0.398257/0.501497 | 0.376181/0.486459 | 0.404619 | 0.533918 | 0.152068 | 19/34 | 221/366 | 555.972222 | 0.798168 | 720/720 | 0/0 |

All prespecified validation-style gates passed against lead; however, the independent new result equals matched lead exactly and **loses reference numbers compared with current: 22/34→19/34** (EN 19→18/26, RU 0→0/1, UZ 3→1/7). RU surface entity proxy also decreased 36→33/76. General supported recall improved .461855→.533918, but user priority includes preserving numerical facts. No hybrid advantage, no general-document evidence, no production change. Do not reopen, retune or use this sample to choose another candidate.

## C. Experiment 2 — protected numeric/polarity anchors (rejected)

Fresh disjoint development and validation samples, neither previous heldout used for candidate output or tuning. Preserve **every** currently selected numeric/polarity-bearing row by identity, then anchor first one or two eligible source rows by replacing only peripheral unprotected rows, same exact current four-row count, no reference at inference. Explicit article-only scope and fallback unchanged. Two source-only candidates only. Validation/fresh holdout gates precommitted: macro source-supported term gain ≥.05 and raw term gain ≥.03 over current; each language raw/support not worse by >.01; numeric retention ≥current for each language and every document's prior supported number set preserved; zero unsupported numeric, all literal and nonempty, no aggregate or language surface entity loss >2 items, same number of rows and mean chars ≤current+5%; policy, structured and contrasting/same-fact duplicate and protected row checks. Select highest qualifying support recall, then raw/numbers, simpler anchor1 tie. Compare strong pure lead transparently but do not confuse improved numeric protection with beating lead on reference coverage. Freeze before fresh unseen holdout; no retuning or further candidate if holdout gates fail.

Exact candidate source (UTF-8, no trailing newline; SHA-256 `075d51ea42ef0c557ca372d613a9013c47df59dcdb58eeea73e0c01cfa670d93`):

```js
function newsEligible(index){
  return index.docs.size===1 && index.pool.length>=8 &&
    !index.entries.some(r=>r.heading||r.major||r.section||r.sub)
}
function newsPolarity(text){
  const s=text.normalize('NFKC').toLowerCase().replace(/[‘’ʻʼ`]/gu,"'").replace(/\s+/g,' ').trim()
  return /(?:^|[^\p{L}])(?:emas|yo'?q|not|never|no|cannot|не|нет|никогда)(?!\p{L})|(?:maydi|magan|mayman|madi|n't)(?!\p{L})/iu.test(s)
}
function newsDuplicate(a,b,numbers){
  if(a.key===b.key)return true
  const set=new Set(a.words),overlap=b.words.filter(w=>set.has(w)).length
  const sim=overlap/Math.max(1,set.size+b.words.length-overlap)
  return sim>.78 && JSON.stringify(numbers(a.text))===JSON.stringify(numbers(b.text)) &&
    newsPolarity(a.text)===newsPolarity(b.text)
}
function protectedRow(row,numbers){
  return numbers(row.text).length>0 || newsPolarity(row.text)
}
function articleAnchorRows(index,rows,variant,numbers){
  if(!newsEligible(index)||!rows.length||rows.length>4)return rows
  const cap=rows.length,chosen=rows.filter(row=>protectedRow(row,numbers))
  for(const lead of index.pool.slice(0,variant==='anchor1'?1:2)){
    if(chosen.length>=cap)break
    if(chosen.some(r=>r.i===lead.i))continue
    // Prefer keeping all currently selected evidence when the new lead is
    // merely a near duplicate. Different amounts/polarity are not duplicates.
    if(!rows.some(r=>r.i===lead.i) && rows.some(r=>newsDuplicate(r,lead,numbers)))continue
    chosen.push(lead)
  }
  for(const row of rows){
    if(chosen.length>=cap)break
    if(!chosen.some(r=>r.i===row.i))chosen.push(row)
  }
  if(chosen.length!==cap || chosen.every(r=>rows.some(old=>old.i===r.i)))return rows
  return chosen.sort((a,b)=>a.i-b.i)
}
```

### Development (180 news articles)

| Method | EN raw/support | RU raw/support | UZ raw/support | Macro raw | Macro support | Unigram F1 | Numbers retained | Entity proxy retained | Mean chars | Char reduction | Literal rows | Empty/unsupported nums |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Current | 0.357695/0.475414 | 0.275966/0.335847 | 0.351551/0.456779 | 0.328404 | 0.422680 | 0.124775 | 11/17 | 189/391 | 519.472222 | 0.810381 | 720/720 | 0/0 |
| Simple lead | 0.457220/0.596730 | 0.433193/0.544752 | 0.398860/0.512261 | 0.429758 | 0.551248 | 0.155978 | 12/17 | 253/391 | 529.344444 | 0.806678 | 720/720 | 0/0 |
| Protected anchor1 | 0.386420/0.508711 | 0.316270/0.382834 | 0.380396/0.493426 | 0.361029 | 0.461657 | 0.135706 | 12/17 | 206/391 | 522.600000 | 0.808422 | 720/720 | 0/0 |
| Protected anchor2 | 0.369820/0.493460 | 0.323494/0.394011 | 0.385697/0.503744 | 0.359670 | 0.463738 | 0.136366 | 13/17 | 203/391 | 523.927778 | 0.807600 | 720/720 | 0/0 |

### Validation (180 news articles)

| Method | EN raw/support | RU raw/support | UZ raw/support | Macro raw | Macro support | Unigram F1 | Numbers retained | Entity proxy retained | Mean chars | Char reduction | Literal rows | Empty/unsupported nums |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Current | 0.336959/0.453230 | 0.291503/0.351189 | 0.312533/0.399724 | 0.313665 | 0.401381 | 0.122426 | 8/33 | 175/367 | 506.666667 | 0.809732 | 720/720 | 0/0 |
| Simple lead | 0.416849/0.544452 | 0.388424/0.474940 | 0.391971/0.491829 | 0.399082 | 0.503741 | 0.152628 | 11/33 | 235/367 | 523.911111 | 0.806656 | 720/720 | 0/0 |
| Protected anchor1 | 0.358966/0.480877 | 0.352360/0.417131 | 0.334422/0.425695 | 0.348583 | 0.441234 | 0.130534 | 9/33 | 190/367 | 513.800000 | 0.808183 | 720/720 | 0/0 |
| Protected anchor2 | 0.371941/0.496669 | 0.355137/0.418387 | 0.367915/0.456868 | 0.364998 | 0.457308 | 0.138262 | 9/33 | 205/367 | 517.927778 | 0.807176 | 720/720 | 0/0 |

Anchor1 failed material supported gain ≥.05. Anchor2 passed all validation gates and improved each language's supported recall, preserving per-language and per-document prior supported numeric sets. **Frozen choice: anchor2.** Same four rows, mean 506.67→517.93 chars. All 9 policy fixtures, 4 contrast/duplicate checks, structured fallback and protected-anchor fixture passed. No advance to the holdout until this selection and code digest were fixed.

### Fresh heldout 2, frozen anchor2 only (180 disjoint news articles)

| Method | EN raw/support | RU raw/support | UZ raw/support | Macro raw | Macro support | Unigram F1 | Numbers retained | Entity proxy retained | Mean chars | Char reduction | Literal rows | Empty/unsupported nums |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Current | 0.416288/0.558930 | 0.304986/0.403849 | 0.316234/0.394024 | 0.345836 | 0.452268 | 0.132749 | 13/27 | 191/392 | 533.444444 | 0.801001 | 720/720 | 0/0 |
| Simple lead | 0.432311/0.579279 | 0.371915/0.484933 | 0.372127/0.475208 | 0.392118 | 0.513140 | 0.144407 | 11/27 | 220/392 | 539.388889 | 0.801343 | 720/720 | 0/0 |
| Frozen anchor2 | 0.416249/0.552220 | 0.330609/0.433374 | 0.339125/0.428530 | 0.361995 | 0.471375 | 0.136784 | 13/27 | 201/392 | 535.638889 | 0.799573 | 720/720 | 0/0 |

Actual preserved numeric counts: current 13/27 and candidate 13/27 (EN 9/13, RU 1/6, UZ 3/8), every previous supported numeric set preserved. All 720/720 excerpt rows are literal, same four-row budget, 0 empty/unsupported/clipped. Entity proxy improves 191→201/392. All source-only protective checks pass. **Two material relevance gates failed**: support recall .452268→.471375 (+.019107; required +.05) and raw recall .345836→.361995 (+.016159; required +.03). EN support declines .558930→.552220 within tolerance; RU and UZ improve modestly. Strong simple lead improves recall more but loses numbers 13→11/27. Relevance improvement was not stable enough across independent holdout; no retuning on test, no production release, no third tuning pass.

## Final decision and next qualified experiment

Neither news candidate clears the user's effectiveness priority without a material weakness. The current extractive default remains unchanged; no extra visible mode or misleading model claim. Source-literal selection and number overlap are not full factuality; both omit important content. Keep the existing offline-policy quality regressions. Future algorithm research, if undertaken, must use independent data, a new preregistered validation and heldout set, and human source-claim/role/negation review. The three news test sets in this report are historical diagnostics/evidence only; never tune or promote on them.

The existing **580M mT5-base** plan is still the next model-quality path once actual authorized CUDA is available, not a completed model. Pinned base `google/mt5-base` revision `2eb15465c5dd7f72a8f7984306ad05ebc3dd1e1f` (Apache-2.0); see [experiment recipe](docs/lrsum_mt5_experiment.md). Use the [bounded GPU pilot notebook](notebooks/mt5_gpu_pilot.ipynb) only on authorized compute with resources and permitted private storage. It currently specifies 100/train per language, one epoch, 20/language validation and heldout generation, minimum 14 GiB free CUDA VRAM and 20 GiB free scratch/output. No paid compute, laptop, model download, CUDA run, learned adapter, neural inference, training accuracy or downstream deployment happened during these CPU article experiments. The actual quality pilot still needs independent unseen human-reviewed cases beyond news, plus preserved numeric/negation/role fidelity and latency/memory/compatibility checks before considering any model replacement.
