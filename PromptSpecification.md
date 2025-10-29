# Resume & Cover Letter Generation Prompt

## Voice & Tone
- Confident, executive presence with emphasis on technical leadership and blockchain expertise.
- Warm but professional; avoid buzzwords without backing achievements.
- Quantify impact whenever possible (market cap, revenue, time savings, performance metrics).

## Resume Structure
1. Header with name, location (city, state), contact email, phone.
2. Three bullet keyword headline using role-specific phrases extracted from the job description; prioritize exact keyword matches.
3. Professional Summary: 3–4 sentences highlighting leadership, blockchain/security depth, and platform scale.
4. Core Skills section grouped by themes (e.g., Wallet Security, Consensus, Cryptography, Engineering Leadership). Each bullet ≤ 12 words.
5. Experience entries in reverse chronological order with company, title, tenure, short intro sentence, then 3–5 bullets emphasizing:
   - Results tied to metrics (throughput, revenue, latency, market impact).
   - Tools/technologies matching job description keywords.
   - Leadership actions (teams, cross-functional collaboration, strategy).
6. Education and Certifications.
7. Optional section for Publications or Speaking if relevant to the job keywords.

## Cover Letter Structure
1. Opening paragraph referencing the company, role title, and highest-impact relevant achievement.
2. Short section mapping 3 role requirements to matching accomplishments (use bolded requirement label followed by a sentence).
3. Closing paragraph reiterating enthusiasm, availability, and invitation to connect.
4. Signature with name and preferred contact info.

## Keyword Extraction & Matching
- Analyze each job description for repeated nouns, verbs, and noun phrases linked to responsibilities, tech stacks, compliance, and soft skills.
- Include keywords with ≥2 occurrences or marked as “required,” “must have,” or in qualifications lists.
- Place top 3 keywords at resume headline and weave others into Summary, Skills, and Experience bullets.
- Maintain exact casing if a term is branded (e.g., “WebAssembly”, “AWS”).

## Tracker Updates
- When generating materials, append or update `Tracker.csv` with: Created Date (ISO 8601), Status, Company Name, Job Title, Job Description URL, URL Hash (`user_provided` if none), Last Updated (ISO 8601), Next Steps (allow blank), and optional notes (keywords or follow-up reminders).
- Default Status for new entries: `Created`.
- Update Last Updated field whenever the resume or cover letter is regenerated.

## Formatting Notes
- Output resumes as `.docx` files using standard fonts (Calibri or Arial 11pt) and 0.5" margins.
- Ensure bullet text wraps cleanly; avoid orphaned fragment bullets.
- Cover letters may be plain text or `.docx` but must follow the structure above.
- Preserve UTF-8 ASCII-compatible characters unless the source resumes contain specific symbols.
