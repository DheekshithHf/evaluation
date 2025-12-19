JUNIOR BACKEND DEVELOPER RULES :


Functionality - Core Features:

- Email Fetching: Uses Gmail API with OAuth (should see `build('gmail', 'v1')`, not `imaplib`)
- Database Storage: Emails stored in relational database (look for `INSERT INTO emails`, SQLite/MySQL/PostgreSQL connection)
- Rule Evaluation: Rules loaded from config file (e.g., `json.load()` or `yaml.load()` from external file, not hardcoded if-else)
- Actions Execution: Actions applied via Gmail API (e.g., `messages().modify()`, `messages().trash()`)

Functionality - Multiple Rules Support:

- Script evaluates email against multiple rules (loop through rules list)
- Supports "All" predicate (all conditions must match - uses `all()` or AND logic)
- Supports "Any" predicate (at least one condition matches - uses `any()` or OR logic)
- Each rule can have multiple conditions (nested structure with conditions array)

Security:

- No hardcoded credentials (credentials from `.env`, `os.getenv()`, external config files)
- Sensitive files are not present in the codebase (credentials.json, .env, token.json)
- No API keys or secrets in code (CLIENT_ID, CLIENT_SECRET should come from environment)


Code Quality - Naming Conventions:

- Clear variable names (`email_subject`, `rule_predicate` not `x`, `temp`, `data`)
- Meaningful function names (`fetch_emails_from_inbox()`, `evaluate_string_condition()` not `process()`, `handle()`, `do_stuff()`)
- Follow Python conventions (snake_case for functions/variables, UPPERCASE for constants)

Code Quality - Function Design:

- Clear inputs and outputs (function parameters well-defined, predictable return values)
- Single responsibility (one function does one thing - separate `fetch_emails()`, `store_email()`, `evaluate_rule()`)
- Type hints bonus (`def fetch_emails(max_results: int) -> List[dict]`)

Code Quality - Readability:

- Consistent formatting (proper indentation, PEP 8 style)
- Basic comments for complex logic (explain why, not what - "# Convert to lowercase for case-insensitive comparison")
- Logical code organization (related functions grouped, clear flow)

Performance - Email Fetch Limits:

- `maxResults` parameter specified in API calls (e.g., `maxResults=100`)
- Date/time filters applied (e.g., `q='after:2024/01/01'`, `days_back=7`)
- Reasonable defaults (not fetching thousands without limits)
- Pagination handled if needed (check for `nextPageToken`)


Other Expectations - README Documentation:
- Prerequisites listed (Python version, dependencies, Google Cloud setup)
- Installation steps (pip install, OAuth setup instructions)
- Configuration format explained (rules.json structure, example provided)
- Run instructions (clear command to execute script)
Coll