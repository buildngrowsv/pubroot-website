"""
Secret Scrubber — Pubroot Security Hardening

PURPOSE:
    Sanitize text content to prevent accidental exposure of secrets in public
    issue comments, review.json files, and other published artifacts. This is
    a defense-in-depth measure against the symlink exfiltration vulnerability
    (B1) and any future bugs that might expose sensitive data.

APPROACH:
    - Pattern-based detection of common secret formats (API keys, tokens, AWS keys).
      Real-format keys are caught everywhere, including inside URLs and code blocks.
    - A generic 50+ character catch-all for unknown long tokens, applied to PROSE ONLY.
      It never runs inside URLs, bare URLs or markdown/HTML link and image
      destinations (it used to, and mangled 1,154 destinations in published papers:
      commit-pinned GitHub links and long arXiv/DOI URLs became "[REDACTED_SECRET]").
    - Credential-named URL query parameters (?key=, ?token=, ...): only the value is redacted.
    - Environment variable value scrubbing (redact any env var values found in text)
    - Configurable redaction string for clear audit trails
    - Conservative: if something looks like a secret, redact it

CALLED BY:
    stage_6_post_review_and_decide.py — before posting issue comments or committing files
    Any other module that generates user-facing or public content

SECURITY CONTEXT:
    This was added as part of the fix for B1 (Critical): a malicious submitter could
    create a repo with symlinks to /proc/self/environ, .git/config, or other files
    containing secrets (GEMINI_API_KEY, GITHUB_TOKEN). Even with symlink blocking in
    stage 3, this scrubber provides an additional safety layer before any content
    reaches the LLM prompt, issue comments, or the public repository.

COST:
    $0 — pure regex and string operations, no API calls.
"""

import re
import os
from typing import Optional, Set


# ---------------------------------------------------------------------------
# SPECIFIC (real-format) SECRET PATTERNS
# ---------------------------------------------------------------------------
# These match the documented formats of real credentials. They run over the WHOLE
# text, including inside URLs, link/image destinations and code blocks, because a
# real key in a URL (for example "?key=sk-..." or "https://x/ghp_...") is still a
# leaked key. Only the matched key value is replaced; the rest of a URL is kept.
SPECIFIC_SECRET_PATTERNS = [
    # GitHub tokens: ghp_, gho_, ghu_, ghs_, ghr_ prefixes (Personal, OAuth, User, Server, Refresh)
    # These are 32+ chars of alphanumeric and underscores after the prefix
    # Real tokens are alphanumeric only, but we include underscore to catch test tokens
    re.compile(r'\bgh[pousr]_[A-Za-z0-9_]{32,}\b'),

    # GitHub fine-grained personal access tokens
    re.compile(r'\bgithub_pat_[A-Za-z0-9_]{22,}\b'),

    # Google/Gemini API keys: typically start with AIza, followed by 35+ chars of alphanumeric, underscore, hyphen
    # Example: AIzaSyABCDEF1234567890_abcdefghijk-XYZ
    re.compile(r'\bAIza[A-Za-z0-9_-]{31,}\b'),

    # OpenRouter API keys: start with sk-or-v1- followed by 32+ chars of alphanumeric
    # Example: sk-or-v1-1234567890abcdef1234567890abcdef
    re.compile(r'\bsk-or-v1-[A-Za-z0-9]{32,}\b'),

    # OpenAI / Anthropic style keys: sk-..., sk-proj-..., sk-ant-...
    # Needs 32+ chars after "sk-" and at least one digit, so ordinary hyphenated
    # words ("sk-learn-style-names") are not matched.
    re.compile(r'\bsk-(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{32,}\b'),

    # Stripe secret / restricted keys: sk_live_, sk_test_, rk_live_, rk_test_
    re.compile(r'\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}\b'),

    # AWS Access Key IDs (AKIA... long-lived, ASIA... temporary)
    re.compile(r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),

    # Slack tokens: xoxa-, xoxb-, xoxp-, xoxr-, xoxs-
    re.compile(r'\bxox[abprs]-[A-Za-z0-9-]{10,}\b'),

    # Bearer tokens in Authorization headers
    re.compile(r'\bBearer\s+[A-Za-z0-9._-]{20,}\b', re.IGNORECASE),

    # Basic auth credentials (base64 encoded username:password)
    re.compile(r'\bBasic\s+[A-Za-z0-9+/=]{20,}\b', re.IGNORECASE),

    # Private keys (PEM format markers)
    re.compile(r'-----BEGIN [A-Z ]+PRIVATE KEY-----[\s\S]*?-----END [A-Z ]+PRIVATE KEY-----'),

    # JWT tokens (three base64 segments separated by dots)
    re.compile(r'\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b'),

    # Semantic Scholar API keys (if they have a known format — this is a placeholder)
    re.compile(r'\bs2_[A-Za-z0-9]{32,}\b', re.IGNORECASE),
]

# Secret-looking VALUES of credential-named URL query parameters, for example
# "?key=<value>", "&token=<value>", "?api_key=<value>". Only group 2 (the value) is
# replaced, so the host, path and the other parameters stay intact. Values shorter
# than 20 characters are left alone (ordinary short parameters such as ?key=value).
QUERY_PARAM_SECRET_PATTERN = re.compile(
    r'(?i)([?&;](?:api[_-]?key|apikey|key|access[_-]?token|auth[_-]?token|token|'
    r'client[_-]?secret|secret|password|passwd)=)([A-Za-z0-9_\-.~+/%=]{20,})'
)

# ---------------------------------------------------------------------------
# GENERIC 50+ CHARACTER CATCH-ALL (prose only)
# ---------------------------------------------------------------------------
# Catches base64/hex-looking blobs that have no known format. This is a heuristic
# and it matches long URL paths (pinned commit SHAs, long arXiv/DOI paths), so it
# must NEVER run inside URLs or link/image destinations: on 2026-12-08 it was found
# to have mangled 1,154 link/image destinations in 119 published papers (B28).
GENERIC_LONG_STRING_PATTERN = re.compile(r'\b[A-Za-z0-9_/+=]{50,}\b')

# Spans of text that are URLs or link/image destinations. The generic catch-all is
# skipped inside these spans.
URL_SPAN_PATTERN = re.compile(
    r'(?:'
    # Markdown inline link / image destination: ](dest) or ](<dest>) (balanced parens allowed)
    r'\]\(\s*<?(?:[^\s()<>]|\([^\s()]*\))*'
    # Markdown reference definition: [label]: dest
    r'|(?m:^[ ]{0,3}\[[^\]\n]+\]:[ \t]*<?\S+)'
    # HTML attribute destinations
    r'|(?i:\b(?:href|src|srcset|poster|cite|action|data)\s*=\s*(?:"[^"]*"|\'[^\']*\'))'
    # Bare URLs with a scheme (http://, https://, ftp://, git+ssh:// ...)
    r'|[A-Za-z][A-Za-z0-9+.-]*://[^\s<>"`]+'
    # Bare www. URLs
    r'|\bwww\.[^\s<>"`]+'
    # Scheme-less host/path such as github.com/org/repo/tree/<sha> or arxiv.org/abs/...
    r'|\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+/[^\s<>"`)\]]*'
    r')'
)

# Backwards-compatible name: the full list of built-in patterns (specific ones plus
# the generic catch-all). Callers/tests that introspect it still work, but
# scrub_secrets() applies the catch-all only outside URLs.
SECRET_PATTERNS = SPECIFIC_SECRET_PATTERNS + [GENERIC_LONG_STRING_PATTERN]


def _scrub_generic_outside_urls(text: str, redaction_string: str) -> str:
    """Apply the generic 50+ char catch-all to prose only, skipping URL spans."""
    out = []
    pos = 0
    for m in URL_SPAN_PATTERN.finditer(text):
        if m.start() > pos:
            out.append(GENERIC_LONG_STRING_PATTERN.sub(redaction_string, text[pos:m.start()]))
        out.append(m.group(0))  # URL / link destination: left untouched
        pos = m.end()
    out.append(GENERIC_LONG_STRING_PATTERN.sub(redaction_string, text[pos:]))
    return ''.join(out)


def scrub_secrets(
    text: str,
    redaction_string: str = "[REDACTED_SECRET]",
    additional_patterns: Optional[list] = None,
) -> str:
    """
    Scrub known secret patterns from text.
    
    This function applies pattern-based redaction to prevent secrets from appearing
    in public outputs. It's intentionally conservative: better to redact too much
    than to miss a real secret.
    
    Args:
        text: The text to scrub (e.g., LLM output, review comment, file content)
        redaction_string: What to replace secrets with. Defaults to [REDACTED_SECRET].
                         Using a clear marker makes it obvious in audits that redaction occurred.
        additional_patterns: Optional list of extra regex patterns to check (compiled regex objects)
    
    Returns:
        The scrubbed text with all detected secrets replaced by redaction_string.
    
    Example:
        >>> scrub_secrets("Here is my token: ghp_1234567890abcdefghijklmnopqrstuvwxyz")
        "Here is my token: [REDACTED_SECRET]"
    """
    if not text:
        return text
    
    scrubbed = text

    # 1. Real-format keys: everywhere (prose, code blocks, URLs, link destinations).
    for pattern in SPECIFIC_SECRET_PATTERNS:
        scrubbed = pattern.sub(redaction_string, scrubbed)

    # 2. Credential-named URL query parameters: redact only the value.
    scrubbed = QUERY_PARAM_SECRET_PATTERN.sub(
        lambda m: m.group(1) + redaction_string, scrubbed
    )

    # 3. Generic 50+ char catch-all: prose only, never inside URLs/link destinations.
    scrubbed = _scrub_generic_outside_urls(scrubbed, redaction_string)

    # Apply any additional patterns provided by the caller
    if additional_patterns:
        for pattern in additional_patterns:
            scrubbed = pattern.sub(redaction_string, scrubbed)
    
    return scrubbed


def scrub_environment_variables(
    text: str,
    redaction_string: str = "[REDACTED_SECRET]",
    env_var_names: Optional[Set[str]] = None,
) -> str:
    """
    Scrub the VALUES of environment variables from text.
    
    This function looks for the actual values of environment variables (not their names)
    in the text and redacts them. Useful for catching secrets that were read from
    /proc/self/environ or otherwise leaked into text.
    
    IMPORTANT: This only scrubs the VALUES. The variable names (like "GEMINI_API_KEY")
    are public knowledge and safe to appear in logs/comments. Only the actual key itself
    needs to be redacted.
    
    Args:
        text: The text to scrub
        redaction_string: What to replace secret values with
        env_var_names: Optional set of env var names to check. If None, checks all
                      environment variables that look like they might contain secrets
                      (anything with KEY, TOKEN, SECRET, PASSWORD, CREDENTIAL in the name).
    
    Returns:
        The scrubbed text with environment variable values redacted.
    
    Example:
        # Assuming GEMINI_API_KEY="AIzaSyABC123..."
        >>> scrub_environment_variables("The key is: AIzaSyABC123...")
        "The key is: [REDACTED_SECRET]"
    """
    if not text:
        return text
    
    scrubbed = text
    
    # Determine which env vars to check
    if env_var_names is None:
        # Auto-detect: check env vars that look like they hold secrets
        # This is a security-conscious default: we check anything that might be sensitive
        sensitive_keywords = {"KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "AUTH"}
        env_var_names = {
            name for name in os.environ.keys()
            if any(keyword in name.upper() for keyword in sensitive_keywords)
        }
    
    # For each sensitive env var, if it has a non-empty value, redact that value from text
    for var_name in env_var_names:
        value = os.environ.get(var_name)
        if value and len(value) > 8:  # Only redact values that are long enough to be real secrets
            # Escape special regex characters in the value to avoid regex injection
            escaped_value = re.escape(value)
            # Replace all occurrences of this secret value
            scrubbed = re.sub(escaped_value, redaction_string, scrubbed)
    
    return scrubbed


def scrub_all(
    text: str,
    redaction_string: str = "[REDACTED_SECRET]",
    additional_patterns: Optional[list] = None,
    env_var_names: Optional[Set[str]] = None,
) -> str:
    """
    Apply all scrubbing methods: pattern-based and environment variable based.
    
    This is the recommended function to use for maximum protection. It combines
    both pattern-based secret detection and environment variable value scrubbing.
    
    Args:
        text: The text to scrub
        redaction_string: What to replace secrets with
        additional_patterns: Optional extra regex patterns to check
        env_var_names: Optional set of env var names to check (default: auto-detect)
    
    Returns:
        Fully scrubbed text with all detected secrets redacted.
    
    Example:
        >>> scrub_all("Token: ghp_abc123... Key: AIzaSy...")
        "Token: [REDACTED_SECRET] Key: [REDACTED_SECRET]"
    """
    # First pass: pattern-based scrubbing
    scrubbed = scrub_secrets(text, redaction_string, additional_patterns)
    
    # Second pass: environment variable value scrubbing
    scrubbed = scrub_environment_variables(scrubbed, redaction_string, env_var_names)
    
    return scrubbed
