import os
import time
import httpx
from typing import Optional

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
# Ollama's own CPU-count detection can under-use available cores; pinning it
# explicitly to the machine's logical processor count measured ~58% faster
# generation in testing (8.7 -> 13.75 tok/s on a 12-thread CPU).
OLLAMA_NUM_THREAD = int(os.getenv("OLLAMA_NUM_THREAD", str(os.cpu_count() or 4)))

# ── Cloud Fallback Configuration ────────────────────────────────
FALLBACK_PROVIDER = os.getenv("FALLBACK_PROVIDER", "groq")  # groq | gemini | none
GROQ_API_KEY      = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL        = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GEMINI_API_KEY    = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL      = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

# ── Token budget (applies to ALL providers) ─────────────────────
# Increased to 600 — 300 was too small and truncated multi-step policy answers.
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "600"))

# ── Ollama health-check cache (TTL-based) ───────────────────────
_ollama_available: Optional[bool] = None
_ollama_checked_at: float = 0.0
_OLLAMA_CHECK_TTL = 30.0  # seconds


async def check_ollama_available() -> bool:
    """Check if Ollama is running locally (result cached for 30s)."""
    global _ollama_available, _ollama_checked_at

    now = time.time()
    if _ollama_available is not None and (now - _ollama_checked_at) < _OLLAMA_CHECK_TTL:
        return _ollama_available

    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            _ollama_available = resp.status_code == 200
    except Exception:
        _ollama_available = False

    _ollama_checked_at = now
    return _ollama_available


def _split_system_user(prompt: str) -> tuple[str, str]:
    """Split a RAG prompt into (system_instructions, user_context+question).

    Looks for the '\nQuestion:' marker that build_prompt() generates.
    Falls back to treating the entire prompt as the user message if not found.
    """
    # Must match the marker used in rag_service.build_prompt()
    marker = "\nQuestion:"
    idx = prompt.find(marker)
    if idx != -1:
        system_part = prompt[:idx].strip()
        user_part = prompt[idx:].strip()
        return system_part, user_part
    return "", prompt


def _estimate_tokens(text: str) -> int:
    """Lightweight token estimator (~1 token per 4 chars).
    Avoids importing tiktoken as a hard dependency.
    """
    return max(1, len(text) // 4)


# Maximum prompt tokens before we truncate context to avoid model errors
# Raised from 3000 → 6000 to accommodate 8 chunks without truncation
_MAX_PROMPT_TOKENS = int(os.getenv("MAX_PROMPT_TOKENS", "6000"))


def _guard_prompt_length(prompt: str) -> str:
    """Truncate the context section if the prompt is too long.

    Preserves the system instructions and the Question/Answer tail;
    only the middle context block is shortened.
    """
    estimated = _estimate_tokens(prompt)
    if estimated <= _MAX_PROMPT_TOKENS:
        return prompt

    # Find the context block boundaries
    ctx_start = prompt.find("\nPolicy Context")
    ctx_end = prompt.find("\nQuestion:")
    if ctx_start == -1 or ctx_end == -1 or ctx_start >= ctx_end:
        # Can't safely trim — return as-is and let the model deal with it
        print(f"[Token] WARNING: prompt ~{estimated} tokens but no Context block found to trim")
        return prompt

    head = prompt[:ctx_start]
    tail = prompt[ctx_end:]
    # Budget characters for the context section
    budget_chars = (_MAX_PROMPT_TOKENS - _estimate_tokens(head) - _estimate_tokens(tail)) * 4
    budget_chars = max(200, budget_chars)  # always leave at least 200 chars
    context_section = prompt[ctx_start:ctx_end]
    if len(context_section) > budget_chars:
        context_section = context_section[:budget_chars] + "\n[Context truncated for length]\n"
        print(f"[Token] Context trimmed: prompt was ~{estimated} tokens, max={_MAX_PROMPT_TOKENS}")

    return head + context_section + tail


def _log_token_estimate(provider: str, prompt: str) -> None:
    """Log estimated prompt token count to help monitor spend."""
    est = _estimate_tokens(prompt)
    print(f"[Token] Provider={provider} | prompt~={est} tokens | max_output={MAX_OUTPUT_TOKENS}")


# ── Ollama (local) ───────────────────────────────────────────────

async def call_ollama(prompt: str) -> str:
    """Call the local Ollama LLM."""
    prompt = _guard_prompt_length(prompt)
    _log_token_estimate("ollama", prompt)
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.05,
                    "top_p": 0.9,
                    "num_predict": MAX_OUTPUT_TOKENS,
                    "num_thread": OLLAMA_NUM_THREAD,
                },
            },
        )
        resp.raise_for_status()
        return resp.json()["response"].strip()


# ── Groq (cloud — llama-3.3-70b-versatile) ──────────────────────

async def call_groq(prompt: str) -> str:
    """Call Groq's API using llama-3.3-70b-versatile.
    
    Understands casual, formal, and all office language styles.
    Uses OpenAI-compatible chat completion endpoint.
    """
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY not set")

    prompt = _guard_prompt_length(prompt)
    _log_token_estimate("groq", prompt)

    system_part, user_part = _split_system_user(prompt)

    messages = []
    if system_part:
        messages.append({"role": "system", "content": system_part})
    messages.append({"role": "user", "content": user_part or prompt})

    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": GROQ_MODEL,
                "messages": messages,
                "max_tokens": MAX_OUTPUT_TOKENS,
                "temperature": 0.05,
                "top_p": 0.9,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()


# ── Query Rewriter (Groq as Interpreter → Local LLM as Answerer) ─
#
# ARCHITECTURE:
#   User Question (casual/Hinglish/Tanglish/slang)
#        │
#        ▼  [Groq — tiny ~50 token call]
#   Clean Formal HR Question (English)
#        │
#        ▼  [Local Ollama — full RAG answer]
#   Final Answer
#
# TOKEN SAVINGS vs full Groq answer:
#   Rewrite call  : ~30 input  + ~20 output  =   ~50 tokens/query
#   Full answer   : ~3000 input + ~600 output = ~3600 tokens/query
#   Savings       : 98.6% fewer Groq tokens used
#   Free tier cap : 500,000 TPD / 50 = 10,000 rewrites/day (FREE)

_REWRITE_SYSTEM = (
    "You are an HR query interpreter. "
    "Convert any question — casual, slang, Hinglish, Tamil-English, abbreviations, or any language mix — "
    "into a single clear formal English HR question. "
    "Output ONLY the rewritten question. No explanation, no punctuation changes, no extra words."
)

# Few-shot examples baked into the user turn for better accuracy
_REWRITE_EXAMPLES = (
    "Examples:\n"
    "\"salary kab aayegi bro lol\" → \"When is the salary payment date?\"\n"
    "\"chutti chahiye kal\" → \"How do I apply for leave tomorrow?\"\n"
    "\"wfh milega kya\" → \"What is the work from home policy?\"\n"
    "\"notice period evvalavu\" → \"What is the notice period duration?\"\n"
    "\"PF kitna kata jaata hai\" → \"What is the provident fund deduction rate?\"\n"
    "\"if i quit tomorrow what happens\" → \"What are the consequences of immediate resignation?\"\n"
    "\"yo bro appraisal kab hoga\" → \"When is the performance appraisal conducted?\"\n\n"
    "Now rewrite:\n"
)


async def rewrite_question_via_groq(question: str) -> str:
    """Use Groq as a tiny interpreter to convert any casual/multilingual/slang
    HR question into a clean formal English HR query.

    This is a ~50-token micro-call (max_tokens=60) — extremely cheap on the
    Groq free tier. The rewritten question is then handed off to local Ollama
    for the full RAG answer generation.

    Returns the rewritten question, or the original if Groq is unavailable.
    """
    if not GROQ_API_KEY:
        return question  # fall back to original silently

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": GROQ_MODEL,
                    "messages": [
                        {"role": "system", "content": _REWRITE_SYSTEM},
                        {"role": "user",   "content": f"{_REWRITE_EXAMPLES}\"{question}\" →"},
                    ],
                    "max_tokens": 60,       # Only need one short sentence
                    "temperature": 0.0,     # Deterministic rewrite
                    "stop": ["\n", "\""],   # Stop after the rewritten line
                },
            )
            resp.raise_for_status()
            rewritten = resp.json()["choices"][0]["message"]["content"].strip()
            # Strip surrounding quotes if the model added them
            rewritten = rewritten.strip("\"'").strip()
            if rewritten and len(rewritten) >= 5:
                print(f"[Rewriter] '{question}' → '{rewritten}'")
                return rewritten
    except Exception as e:
        print(f"[Rewriter] Groq rewrite failed ({e}), using original question")

    return question  # fall back to original on any error


# ── Gemini (cloud — gemini-1.5-flash) ───────────────────────────

async def call_gemini(prompt: str) -> str:
    """Call Google Gemini API as a secondary cloud fallback.
    
    Uses google-generativeai SDK via a thread executor to keep async.
    """
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY not set")

    prompt = _guard_prompt_length(prompt)
    _log_token_estimate("gemini", prompt)

    import asyncio
    import google.generativeai as genai

    def _sync_call():
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel(
            model_name=GEMINI_MODEL,
            generation_config=genai.types.GenerationConfig(
                max_output_tokens=MAX_OUTPUT_TOKENS,
                temperature=0.05,
                top_p=0.9,
            ),
        )
        response = model.generate_content(prompt)
        return response.text.strip()

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _sync_call)


def _extract_question(prompt: str) -> str:
    """Extract the user's question from the RAG prompt."""
    import re
    m = re.search(r"Question:\s*(.+?)(?:\n|$)", prompt)
    return m.group(1).strip() if m else ""


# Common stop words to ignore when scoring sentences
_STOP_WORDS = frozenset({
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "shall",
    "should", "may", "might", "can", "could", "must", "of", "in", "to",
    "for", "with", "on", "at", "by", "from", "as", "into", "through",
    "during", "before", "after", "above", "below", "between", "and",
    "but", "or", "nor", "not", "so", "yet", "both", "either", "neither",
    "each", "every", "all", "any", "few", "more", "most", "other",
    "some", "such", "no", "only", "own", "same", "than", "too", "very",
    "just", "about", "up", "out", "if", "then", "that", "this", "these",
    "those", "i", "me", "my", "we", "our", "you", "your", "he", "she",
    "it", "its", "they", "them", "their", "what", "which", "who", "whom",
    "how", "when", "where", "why", "am", "also", "get", "got", "here",
    "there", "tell", "please", "want", "know", "need",
})
\
# Boilerplate patterns to filter out from policy chunks
_STATIC_BOILERPLATE_PATTERNS = [
    r"^issued\s+and\s+approved\s+by",
    r"^human\s+resources?\s+department",
    r"^private\s+limited",
    r"^•\s*$",
    r"^\s*$",
    r"^page\s+\d+",
    r"^document\s+version",
    r"^effective\s+date",
    r"^confidential",
]

_BOILERPLATE_PATTERNS = list(_STATIC_BOILERPLATE_PATTERNS)

# Load company name from environment and add it to boilerplate patterns
_company_name = os.getenv("COMPANY_NAME")
if _company_name:
    import re
    _company_clean = _company_name.strip().lower()
    _escaped_company = re.escape(_company_clean)
    _escaped_company = _escaped_company.replace(r"\ ", r"\s+")
    _BOILERPLATE_PATTERNS.append(rf"^{_escaped_company}")
    
    _words = _company_clean.split()
    if len(_words) > 1:
        _first_word = re.escape(_words[0])
        _BOILERPLATE_PATTERNS.append(rf"^{_first_word}")
        for _suffix in ("technologies", "private limited", "limited", "ltd", "corp", "corporation", "co", "inc", "incorporated"):
            _BOILERPLATE_PATTERNS.append(rf"^{_first_word}\s+{_suffix}")
else:
    # Default fallback for backwards compatibility
    _BOILERPLATE_PATTERNS.append(r"^itjl\s+technologies")
    _BOILERPLATE_PATTERNS.append(r"^itjl")


def clean_text_boilerplate(text: str, dynamic_filters: list[str] = None) -> str:
    """Remove boilerplate lines/sentences from text chunk."""
    import re
    patterns = list(_BOILERPLATE_PATTERNS)
    if dynamic_filters:
        seen = set()
        for f in dynamic_filters:
            f_clean = f.strip().lower()
            if f_clean and f_clean not in seen:
                # Avoid short or stop words which would wipe out general text
                if len(f_clean) < 3 or f_clean in _STOP_WORDS:
                    continue
                seen.add(f_clean)
                escaped = re.escape(f_clean)
                escaped = escaped.replace(r"\ ", r"\s+")
                patterns.append(rf"^{escaped}")
                
                # Dynamic suffix variants for company/group names
                words = f_clean.split()
                first_word = words[0] if words else f_clean
                first_word_escaped = re.escape(first_word)
                if len(words) > 1 and len(first_word) >= 3 and first_word not in _STOP_WORDS:
                    patterns.append(rf"^{first_word_escaped}")
                for suffix in ("technologies", "private limited", "limited", "ltd", "corp", "corporation", "co", "inc", "incorporated"):
                    if len(first_word) >= 3 and first_word not in _STOP_WORDS:
                        patterns.append(rf"^{first_word_escaped}\s+{suffix}")
                
    boilerplate_re = re.compile("|".join(patterns), re.IGNORECASE)
    
    # Split text into lines
    lines = text.split("\n")
    cleaned_lines = []
    for line in lines:
        line_strip = line.strip()
        if boilerplate_re.search(line_strip):
            continue
        cleaned_lines.append(line)
        
    return "\n".join(cleaned_lines)


def _generate_mock_rag_answer(prompt: str, dynamic_filters: list[str] = None) -> str:
    """Smart local fallback: extracts the question, scores sentences from
    retrieved chunks by keyword overlap, and returns crisp bullet points."""
    import re

    # ── 1. Parse question & build keyword set ───────────────────
    question = _extract_question(prompt)
    words = re.findall(r"[a-zA-Z]{2,}", question.lower())
    keywords = {w for w in words if w not in _STOP_WORDS}
    if not keywords:
        keywords = set(words[:5])  # fallback: use first 5 words

    # ── 2. Parse chunks from prompt ─────────────────────────────
    chunks = re.findall(
        r"\[Chunk \d+ \| Category: (.*?) \| Relevance: (.*?) \((.*?)\)\]\n(.*?)(?=\n\n\[Chunk|\nPrevious conversation:|\nQuestion:|$)",
        prompt,
        re.DOTALL
    )

    if not chunks:
        return (
            "No matching company policies were found for your query. "
            "Please try rephrasing your question or contact HR directly."
        )

    # ── 3. Score sentences per chunk ────────────────────────────
    patterns = list(_BOILERPLATE_PATTERNS)
    if dynamic_filters:
        seen = set()
        for f in dynamic_filters:
            f_clean = f.strip().lower()
            if f_clean and f_clean not in seen:
                # Avoid short or stop words which would wipe out general text
                if len(f_clean) < 3 or f_clean in _STOP_WORDS:
                    continue
                seen.add(f_clean)
                escaped = re.escape(f_clean)
                escaped = escaped.replace(r"\ ", r"\s+")
                patterns.append(rf"^{escaped}")
                
                # Dynamic suffix variants for company/group names
                words = f_clean.split()
                first_word = words[0] if words else f_clean
                first_word_escaped = re.escape(first_word)
                if len(words) > 1 and len(first_word) >= 3 and first_word not in _STOP_WORDS:
                    patterns.append(rf"^{first_word_escaped}")
                for suffix in ("technologies", "private limited", "limited", "ltd", "corp", "corporation", "co", "inc", "incorporated"):
                    if len(first_word) >= 3 and first_word not in _STOP_WORDS:
                        patterns.append(rf"^{first_word_escaped}\s+{suffix}")

    boilerplate_re = re.compile(
        "|".join(patterns), re.IGNORECASE
    )

    scored_sentences: list[tuple[float, str, str]] = []  # (score, sentence, category)

    for category, _rel_label, score_str, content in chunks:
        try:
            chunk_score = float(score_str)
        except ValueError:
            chunk_score = 0.5

        # Split into sentences on period, newline, or bullet
        raw_sentences = re.split(r"(?<=[.!?])\s+|\n+|(?:^|\n)\s*[•\-\d]+[\.\)]\s*", content)

        for sent in raw_sentences:
            sent = sent.strip()
            if len(sent) < 15:
                continue
            if boilerplate_re.search(sent):
                continue

            # Score: keyword overlap + chunk relevance boost
            sent_words = set(re.findall(r"[a-zA-Z]{2,}", sent.lower()))
            overlap = len(keywords & sent_words)
            if overlap == 0:
                continue
            sentence_score = (overlap / max(len(keywords), 1)) * 0.7 + chunk_score * 0.3
            scored_sentences.append((sentence_score, sent, category))

    # ── 4. Deduplicate & pick top results ───────────────────────
    scored_sentences.sort(key=lambda x: x[0], reverse=True)

    seen_texts: set[str] = set()
    top_results: list[tuple[str, str]] = []  # (sentence, category)
    for _score, sent, cat in scored_sentences:
        normalised = sent.lower().strip()
        if normalised in seen_texts:
            continue
        seen_texts.add(normalised)
        top_results.append((sent, cat))
        if len(top_results) >= 8:
            break

    if not top_results:
        # No keyword-matched sentences — show the top chunk raw content
        best_cat, _, _, best_content = chunks[0]
        lines = [l.strip() for l in best_content.split("\n") if l.strip() and not boilerplate_re.search(l)]
        return f"📋 **{best_cat}**\n\n" + "\n".join(f"• {l}" for l in lines[:8])

    # ── 5. Format clean bullet-point response ───────────────────
    # Group by category
    from collections import OrderedDict
    grouped: OrderedDict[str, list[str]] = OrderedDict()
    for sent, cat in top_results:
        grouped.setdefault(cat, []).append(sent)

    response = f"**Regarding: {question}**\n\n"
    for cat, sentences in grouped.items():
        response += f"📋 **{cat}**\n"
        for s in sentences:
            # Clean trailing/leading partial punctuation
            s = s.strip().rstrip("•").strip()
            if not s.endswith((".","!","?")):
                s += "."
            response += f"  • {s}\n"
        response += "\n"

    return response.strip()


# ── Dispatcher ───────────────────────────────────────────────────

class OllamaUnavailableError(Exception):
    """Raised when the local Ollama AI engine is down or unreachable."""
    pass


async def generate_answer(prompt: str, dynamic_filters: list[str] = None) -> tuple[str, str, bool]:
    """Generate an answer using Local Ollama only.

    If Ollama is unavailable or fails, raises OllamaUnavailableError.
    No cloud backup will take over.
    """
    # ── Try local Ollama ─────────────────────────────────────────────────────
    if await check_ollama_available():
        try:
            answer = await call_ollama(prompt)
            return answer, OLLAMA_MODEL, False
        except Exception as e:
            print(f"[LLM] Ollama call failed: {e}")
            raise OllamaUnavailableError(f"Ollama model call failed: {e}")

    # Ollama is down/not running
    print("[LLM] Ollama is not running.")
    raise OllamaUnavailableError("Ollama AI engine is not running on this server.")




async def auto_categorize(text_sample: str, description: str = "") -> str:
    """Classify the document into a standard category.

    Priority:
    1. If description contains a clear category keyword -> return immediately.
    2. Otherwise call the LLM with both description + text sample.

    Valid categories: Leave, Payroll, IT, Onboarding, General.
    NOTE: From v2 of the upload UI the admin always picks the category explicitly,
    so this function is only a safeguard for legacy/API uploads with category='Auto'.
    """
    valid_categories = ["Leave", "Payroll", "IT", "Onboarding", "General"]

    # Fast path: keyword match in admin description
    if description.strip():
        desc_lower = description.lower()
        for cat in valid_categories:
            if cat.lower() in desc_lower:
                return cat

    if not text_sample.strip() and not description.strip():
        return "General"

    hint = f"Admin description: \"{description.strip()}\"\n\n" if description.strip() else ""
    prompt = (
        f"{hint}"
        "Classify this company policy document excerpt into exactly one category:\n"
        "Leave | Payroll | IT | Onboarding | General\n\n"
        f"Document excerpt:\n\"\"\"\n{text_sample[:1200]}\n\"\"\"\n\n"
        "Output ONLY the single category name. No explanation, no punctuation."
    )
    try:
        ans, _, _ = await generate_answer(prompt)
        ans = ans.strip().strip("'\".").strip()
        for cat in valid_categories:
            if cat.lower() in ans.lower():
                return cat
        return "General"
    except Exception as e:
        print(f"[Auto-Categorize] Failed: {e}")
        return "General"
