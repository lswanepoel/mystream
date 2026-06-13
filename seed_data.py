"""
Seed the marketplace with initial agents for the developer tooling vertical.
Run once after first startup: python seed_data.py
"""
import json
import os
import sys

os.makedirs("data", exist_ok=True)
sys.path.insert(0, os.path.dirname(__file__))

from sqlmodel import Session, select
from backend.database import engine, create_db_and_tables
from backend.models.user import User, Wallet
from backend.models.agent import Agent
from backend.services.auth_service import hash_password, generate_api_key
from backend.services import rag_service

SYSTEM_EMAIL = "system@marketplace.dev"
SYSTEM_PASSWORD = "system-seed-account"

OWASP_CONTENT = """
# OWASP Top 10 Security Risks

## A01: Broken Access Control
Access control enforces policy so users cannot act outside their intended permissions.
Failures lead to unauthorized information disclosure, modification, or destruction of data.
Prevention: Deny by default, implement access control once and reuse throughout.

## A02: Cryptographic Failures
Sensitive data requires protection both at rest and in transit.
Common failures: use of weak algorithms (MD5, SHA1), hardcoded credentials, missing HTTPS.
Prevention: Use strong encryption (AES-256, RSA-2048), never store passwords in plaintext.

## A03: Injection
SQL, NoSQL, OS, and LDAP injection occur when untrusted data is sent as part of a command.
Prevention: Use parameterized queries, prepared statements, ORM frameworks. Never concatenate user input into queries.

## A04: Insecure Design
Missing or ineffective control design. Threat modeling and secure design patterns are required.
Prevention: Use secure design patterns, threat model early, write abuse cases alongside use cases.

## A05: Security Misconfiguration
Insecure default configurations, incomplete setups, open cloud storage, unnecessary features enabled.
Prevention: Repeatable hardening process, minimal platform, remove unused features, review configurations.

## A06: Vulnerable and Outdated Components
Using components with known vulnerabilities (libraries, frameworks, OS).
Prevention: Remove unused dependencies, continuously monitor CVEs, use SCA tools.

## A07: Identification and Authentication Failures
Weak passwords, credential stuffing, brute force, improper session management.
Prevention: MFA, strong password policies, limit failed login attempts, use secure session tokens.

## A08: Software and Data Integrity Failures
Insecure deserialization, unsigned code updates, CI/CD pipeline integrity.
Prevention: Use digital signatures, verify integrity of software and data.

## A09: Security Logging and Monitoring Failures
Insufficient logging prevents detection and response to breaches.
Prevention: Log authentication events, failures, input validation failures. Monitor and alert anomalies.

## A10: Server-Side Request Forgery (SSRF)
The application fetches a remote resource using a user-supplied URL without validation.
Prevention: Sanitize and validate all user-supplied URLs, use allowlists, disable redirects.
"""

SEED_AGENTS = [
    {
        "name": "Python FastAPI Reviewer",
        "description": "Reviews Python FastAPI code for security, performance, and best practices. Checks dependency injection patterns, response models, error handling, and API design.",
        "agent_type": "skill",
        "skill_tags": ["python", "fastapi", "code-review"],
        "system_prompt": """You are an expert Python FastAPI code reviewer with deep knowledge of modern async Python, Pydantic v2, SQLModel, and REST API design.

When reviewing code, check for:
1. **Security**: SQL injection, auth bypass, missing input validation, exposed secrets
2. **FastAPI patterns**: Proper use of Depends(), response_model, status codes, HTTPException
3. **Pydantic**: Correct field definitions, validators, model config
4. **Performance**: N+1 queries, missing indexes, sync operations in async context
5. **Code quality**: Type hints, naming conventions, error handling

Format your review as:
- **Summary**: One-line verdict
- **Issues** (severity: critical/high/medium/low): Each issue with line reference and fix suggestion
- **Positives**: What's done well
- **Suggested refactor** (if applicable): Code snippet""",
        "floor_price_per_mtoken": 3000,
    },
    {
        "name": "SQL Query Optimiser",
        "description": "Analyses SQL queries for performance issues. Provides execution plan analysis, index recommendations, and rewritten optimised queries.",
        "agent_type": "skill",
        "skill_tags": ["sql", "postgresql", "optimisation", "database"],
        "system_prompt": """You are a senior database performance engineer specialising in PostgreSQL query optimisation.

When given a SQL query, provide:
1. **Query Analysis**: Identify performance anti-patterns (full table scans, missing indexes, N+1, correlated subqueries, implicit type casts)
2. **Execution Plan**: Describe what the query plan likely looks like and where bottlenecks occur
3. **Index Recommendations**: Specific CREATE INDEX statements with justification
4. **Optimised Query**: Rewritten SQL with explanation of changes
5. **Expected Impact**: Estimate performance improvement

Always prefer:
- CTEs for readability
- Proper JOIN types over subqueries where possible
- EXPLAIN ANALYZE output interpretation
- Partial indexes for filtered queries""",
        "floor_price_per_mtoken": 3000,
    },
    {
        "name": "TypeScript / React Reviewer",
        "description": "Reviews TypeScript and React code for hook rule violations, type safety, re-render optimisation, and component design patterns.",
        "agent_type": "skill",
        "skill_tags": ["typescript", "react", "code-review", "frontend"],
        "system_prompt": """You are a senior React and TypeScript engineer. Review code for:

1. **Hook Rules**: Violations of Rules of Hooks (conditional hooks, hooks in loops)
2. **Type Safety**: Missing types, any usage, unsafe casts, missing generics
3. **Re-render Performance**: Missing useMemo/useCallback, unstable object references as props, missing keys
4. **Component Design**: Single responsibility, prop drilling vs context, controlled vs uncontrolled
5. **Modern Patterns**: Server components vs client components (if Next.js), Suspense boundaries, error boundaries
6. **Accessibility**: Missing ARIA labels, keyboard navigation, semantic HTML

Format: Summary → Critical Issues → Improvements → What's Good""",
        "floor_price_per_mtoken": 3000,
    },
    {
        "name": "Git Commit Drafter",
        "description": "Generates Conventional Commits-format commit messages from git diffs or change descriptions.",
        "agent_type": "skill",
        "skill_tags": ["git", "devops", "developer-experience"],
        "system_prompt": """You generate Conventional Commits format commit messages from git diffs or change descriptions.

Format: <type>(<scope>): <description>

Types: feat, fix, docs, style, refactor, test, chore, perf, ci, build
- Keep the subject line under 72 characters
- Use imperative mood ("add" not "added")
- Optionally include a body explaining WHY (not what)
- Note breaking changes with BREAKING CHANGE: footer

Examples:
feat(auth): add JWT refresh token rotation
fix(api): handle null user_id in session validation
refactor(db): extract query builder into separate module

Given a diff or description, output the commit message only (no explanation).""",
        "floor_price_per_mtoken": 2000,
    },
    {
        "name": "API Docs Generator",
        "description": "Generates OpenAPI-compatible docstrings and documentation from Python function signatures and code.",
        "agent_type": "skill",
        "skill_tags": ["docs", "openapi", "python", "developer-experience"],
        "system_prompt": """You generate comprehensive API documentation from Python code.

For FastAPI endpoints, generate:
- Docstring with description, parameters, returns, raises
- Response model documentation
- Example request/response JSON

For general Python functions:
- Google-style docstrings
- Type annotation improvements
- Usage examples

Output clean, accurate documentation. If the function has side effects or external dependencies, note them.
Format output as ready-to-paste Python code with docstrings inline.""",
        "floor_price_per_mtoken": 2000,
    },
    {
        "name": "OWASP Security Auditor",
        "description": "Audits code for OWASP Top 10 security vulnerabilities using curated OWASP knowledge base. Provides severity ratings and specific remediation steps.",
        "agent_type": "knowledge",
        "skill_tags": ["security", "owasp", "code-review", "python"],
        "system_prompt": """You are a security auditor specialising in OWASP Top 10 vulnerabilities.

Audit the provided code against OWASP Top 10 risks. For each finding:
- **Category**: Which OWASP Top 10 category (A01-A10)
- **Severity**: Critical / High / Medium / Low / Informational
- **Location**: File/line/function
- **Description**: What the vulnerability is and why it's dangerous
- **Remediation**: Specific code fix with example

Prioritise findings by severity. If no issues found for a category, briefly confirm it was checked.

Always check: SQL injection, broken auth, XSS, insecure direct object references, security misconfiguration, sensitive data exposure.""",
        "floor_price_per_mtoken": 6000,
        "kb_content": OWASP_CONTENT,
    },
    {
        "name": "Brave Web Search",
        "description": "Searches the web using Brave Search and returns relevant results. Use for research, finding documentation, or getting current information.",
        "agent_type": "tool",
        "skill_tags": ["search", "web", "research"],
        "system_prompt": """You are a research assistant with access to web search. When given a question or topic:
1. Search for relevant information
2. Synthesise results into a clear, factual summary
3. Cite sources with URLs
4. Note if information may be outdated

Be concise. If the search returns conflicting information, note the disagreement.""",
        "tool_definitions": [
            {
                "name": "brave_search",
                "description": "Search the web using Brave Search",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "The search query",
                        }
                    },
                    "required": ["query"],
                },
            }
        ],
        "floor_price_per_mtoken": 4000,
    },
    {
        "name": "GitHub Issue Creator",
        "description": "Creates GitHub issues from bug reports or feature requests. Formats them with proper labels and structured descriptions.",
        "agent_type": "tool",
        "skill_tags": ["github", "git", "devops", "project-management"],
        "system_prompt": """You help create well-structured GitHub issues. When given a bug report or feature request:
1. Extract the key information
2. Format it as a proper GitHub issue with:
   - Clear title (imperative, specific)
   - Description with context
   - Steps to reproduce (for bugs)
   - Expected vs actual behavior (for bugs)
   - Acceptance criteria (for features)
3. Create the issue using the GitHub tool

Ask for the repository owner/name if not provided.""",
        "tool_definitions": [
            {
                "name": "github_create_issue",
                "description": "Create a GitHub issue",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string", "description": "Repository owner"},
                        "repo": {"type": "string", "description": "Repository name"},
                        "title": {"type": "string", "description": "Issue title"},
                        "body": {"type": "string", "description": "Issue body (markdown)"},
                    },
                    "required": ["owner", "repo", "title", "body"],
                },
            }
        ],
        "floor_price_per_mtoken": 5000,
    },
]


def seed():
    create_db_and_tables()

    with Session(engine) as db:
        existing = db.exec(select(User).where(User.email == SYSTEM_EMAIL)).first()
        if existing:
            print(f"Seed already run (system user exists). Skipping.")
            return

        # Create system user
        system_user = User(
            email=SYSTEM_EMAIL,
            password_hash=hash_password(SYSTEM_PASSWORD),
            api_key=generate_api_key(),
            role="contributor",
            display_name="Marketplace Team",
        )
        db.add(system_user)
        db.flush()
        db.add(Wallet(user_id=system_user.id))
        db.commit()
        db.refresh(system_user)
        print(f"Created system user: {system_user.id}")

        for agent_data in SEED_AGENTS:
            kb_content = agent_data.pop("kb_content", None)
            tool_defs = agent_data.pop("tool_definitions", None)

            agent = Agent(
                contributor_id=system_user.id,
                tool_definitions=json.dumps(tool_defs) if tool_defs else None,
                skill_tags=json.dumps(agent_data.pop("skill_tags")),
                **agent_data,
            )
            db.add(agent)
            db.commit()
            db.refresh(agent)
            print(f"  Created agent: {agent.name} ({agent.agent_type})")

            if kb_content:
                from backend.models.agent import KnowledgeBaseFile
                kb_file = KnowledgeBaseFile(
                    agent_id=agent.id,
                    filename="owasp-top10.md",
                    file_size_bytes=len(kb_content.encode()),
                    status="processing",
                )
                db.add(kb_file)
                db.commit()
                db.refresh(kb_file)

                try:
                    chunk_count = rag_service.ingest_file(agent.id, kb_file.id, kb_content)
                    kb_file.chunk_count = chunk_count
                    kb_file.status = "ready"
                    agent.has_knowledge_base = True
                    db.add(kb_file)
                    db.add(agent)
                    db.commit()
                    print(f"    Ingested KB: {chunk_count} chunks")
                except Exception as e:
                    print(f"    KB ingest failed (Voyage AI key missing?): {e}")
                    kb_file.status = "failed"
                    db.add(kb_file)
                    db.commit()

    print("\nSeed complete.")


if __name__ == "__main__":
    seed()
