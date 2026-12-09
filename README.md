# Labor Market Monitor

A self-updating site about the US job market: who is hiring, who is cutting, and what the data
says about AI and jobs. It runs unattended on GitHub Actions and publishes to
https://jobs.secondorderdata.com (coming soon).

- `lmm/`: ingest (BLS, Indeed Hiring Lab), load into DuckDB or Postgres, completeness guard, export.
- `transform/`: dbt models and data tests. Marts are published as JSON and CSV under `public/v1/`
  on the `data` branch.
- `docs/PLAYBOOK.md`: the rules this project follows. `docs/FINDINGS.md`: findings and decisions.

Run it locally without network: `pip install -r requirements.txt && python -m lmm run --offline --force`.

Data: U.S. Bureau of Labor Statistics (public domain). Job postings data: Indeed Hiring Lab
(CC BY 4.0, https://creativecommons.org/licenses/by/4.0/). AI exposure scores: Eloundou, Manning,
Mishkin and Rock (2023), MIT license. Recession dates: NBER.
