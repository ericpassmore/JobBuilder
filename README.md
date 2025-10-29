# JobBuilder Automation

Python tooling to turn existing resume markdown content into company-specific resumes and cover letters, then track each application in a CSV log.

## Setup
- Requires Python 3.10+
- Install dependencies: `pip install -r requirements.txt`
- Provide an OpenAI API key via environment variable `OPENAI_API_KEY` (supports `.env` file)
- Ensure base resume markdown lives in `BaseResume/` (already present)

## Inputs
- Job descriptions via:
  - CSV file `company,job_title,url` passed with `--urls-file`
  - Interactive prompt when no other source is provided (pastes until `END` line)
  - STDIN stream when `--use-stdin` is passed
- Optional company/job title fallbacks via `--company` and `--job-title`

## Outputs
- Tailored resume `.docx` at `CustomResume/{company}_{job}_{hash}.docx`
- Matched cover letter `.docx` with `_cover_letter` suffix
- Tracker CSV (default `Tracker.csv`) containing Created Date, Status, Company, Job Title, URL, URL Hash, Last Updated, Next Steps, Notes

## Usage Examples
```bash
# Interactive single job mode; paste description then type END on its own line
python -m jobbuilder --company "Acme Labs" --job-title "Director of Wallet Security"
# PASTE Job Description | END >>>
# ...paste the description...
# END

# From CSV of URLs with metadata
# The file must have a header with at least a url column (optional company/job_title columns are honored too).
python -m jobbuilder --urls-file jobs.csv

# Pipe description from clipboard/text
cat job_description.md | python -m jobbuilder --use-stdin --company "Vaulta" --job-title "Head of Blockchain"
```

## Prompt Specification
Detailed authoring instructions for resumes, cover letters, and tracker updates are stored in `PromptSpecification.md`.
