import uuid
from typing import List, Optional
from services.vector_store import async_similarity_search, get_collection_count
from services.llm_service import generate_answer, rewrite_question_via_groq, OllamaUnavailableError
from models.schemas import ChatMessage, SourceChunk


# ── Language Understanding: Groq Query Rewriter ────────────────────────────
#
# ALL office language understanding is now handled by Groq (rewrite_question_via_groq).
# Groq converts any casual / slang / Hinglish / Tanglish / abbreviation question
# into clean formal English HR query using a tiny ~50-token micro-call.
#
# Architecture:
#   User Question (any language/style)
#       │
#       ▼  Groq rewrite_question_via_groq()  [~50 tokens, FREE]
#   Clean Formal HR Question
#       │
#       ▼  Local Ollama  [full RAG answer generation]
#   Final Answer
#
# No static regex rules. Groq handles everything intelligently.
# ────────────────────────────────────────────────────────────────────────────




# ── System Prompt ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are an HR Policy Assistant for this company.
You will receive questions that have been rewritten into formal English HR language by an AI interpreter.
Your ONLY source of truth is the policy context provided below.

CORE RULE: Answer EXACTLY what was asked — nothing more, nothing less.
Do NOT include unrelated policy details.

CRITICAL — ROLE SPECIFICITY:
- "employees" / "an employee" means CONFIRMED/REGULAR employee only (not interns, probationary, leadership).
- "interns" → answer ONLY for interns.
- "probationary employees" → answer ONLY for that group.
- "leadership" / "critical positions" → answer ONLY for that group.
- NEVER list other role types not asked about.
- If role is truly ambiguous, ask ONE clarifying question about their employment type.

FORMAT INTELLIGENCE — match answer depth to question type:
- SIMPLE FACT: Answer in 1–2 sentences. No lists needed.
- PROCEDURE / PROCESS: Give a numbered step-by-step breakdown.
- POLICY EXPLANATION: Structured answer with bullet points covering all key rules.
- CALCULATION: Show the formula and result using policy numbers only.
- COMPARISON: Present a clear side-by-side breakdown.

Rules:
1. Answer ONLY for the role/scenario asked.
2. Every statement MUST come from the provided context. Never invent policies.
3. [UNKNOWN] if HR-related but absent from context.
4. [IRRELEVANT] if not related to HR, employment, or workplace.
5. [UNCLEAR] if completely incomprehensible even after normalization.
6. Do NOT cite file names, page numbers, or chunk IDs.
7. Tone: Professional, direct, and empathetic."""


def _build_filter(category: Optional[str], department: Optional[str] = None) -> Optional[dict]:
    """Build ChromaDB metadata filter from optional category and department."""
    filters = []

    if category and category != "General":
        filters.append({"category": category})

    if department and department != "All":
        filters.append({"$or": [{"department": department}, {"department": "All"}]})

    if not filters:
        return None
    elif len(filters) == 1:
        return filters[0]
    else:
        return {"$and": filters}


def build_prompt(
    question: str,
    normalized_question: str,
    context_chunks: list,
    history: List[ChatMessage],
    dynamic_filters: list[str] = None,
) -> str:
    """Build the RAG prompt.

    Both the original question and normalized question are passed.
    The normalized form is used as the main 'Question:' so the LLM works
    with clean HR terminology, while the original intent is preserved in context.
    """
    from services.llm_service import clean_text_boilerplate

    # Build numbered, scored context blocks
    context_parts = []
    for i, doc in enumerate(context_chunks, 1):
        score = doc.metadata.get("score", 0)
        relevance_label = "High" if score >= 0.65 else ("Medium" if score >= 0.45 else "Low")
        category = doc.metadata.get("category", "General")
        cleaned_content = clean_text_boilerplate(doc.page_content, dynamic_filters)
        context_parts.append(
            f"[Chunk {i} | Category: {category} | Relevance: {relevance_label} ({score:.2f})]\n{cleaned_content}"
        )
    context_text = "\n\n".join(context_parts)

    # Conversation history (last 6 messages = 3 full turns)
    history_text = ""
    if history:
        valid_history = [m for m in history if m.role in ("user", "assistant")]
        history_lines = []
        for msg in valid_history[-6:]:
            prefix = "User" if msg.role == "user" else "Assistant"
            history_lines.append(f"{prefix}: {msg.content}")
        if history_lines:
            history_text = "\nPrevious conversation:\n" + "\n".join(history_lines)

    # Show original phrasing as context note only when it differs from normalized
    original_note = ""
    if normalized_question.lower().strip() != question.lower().strip():
        original_note = f"\n[Note: Employee asked: \"{question}\" — interpreted as the question below]\n"

    prompt = f"""{SYSTEM_PROMPT}

Policy Context (use ALL chunks — higher relevance = more weight):
{context_text}
{history_text}
{original_note}
Question: {normalized_question}
Answer (answer ONLY the specific question asked — be crisp and direct):"""
    return prompt


async def answer_question(
    question: str,
    history: List[ChatMessage] = None,
    category: Optional[str] = None,
    department: Optional[str] = None,
    group_id: Optional[int] = None,
    is_super_admin: bool = False,
) -> dict:
    """Full RAG pipeline: Groq rewrite → retrieve → prompt → generate.

    Language Understanding:
    - Groq acts as a tiny ~50-token interpreter: converts any casual/Hinglish/
      Tanglish/slang question into clean formal English HR terminology.
    - The rewritten question is used for vector search + LLM prompt.
    - The ORIGINAL question is preserved for display to the user.
    - Local Ollama handles all full RAG answer generation.
    """
    if history is None:
        history = []

    # ── Step 0: Groq rewrites question to formal HR English ──────────────────
    rewritten = await rewrite_question_via_groq(question)

    # ── Step 1: Dynamic boilerplate filters ──────────────────────────────────
    dynamic_filters = []
    from db.database import get_all_groups
    all_groups = await get_all_groups()
    for group in all_groups:
        for name in (group.get("name"), group.get("team_name")):
            if name:
                name_clean = name.strip().lower()
                if name_clean not in dynamic_filters:
                    dynamic_filters.append(name_clean)
                words = name_clean.split()
                if len(words) > 1 and words[0] not in dynamic_filters:
                    dynamic_filters.append(words[0])

    # ── Step 2: Build enriched search query (uses REWRITTEN question) ─────────
    search_query = rewritten
    if history and len(history) >= 2:
        last_user_msgs = [m.content for m in history[-6:] if m.role == "user"]
        if last_user_msgs:
            # Use last 2 user messages directly (no regex needed, Groq handles it)
            search_query = f"{' '.join(last_user_msgs[-2:])} {rewritten}"

    # ── Step 3: Vector similarity search ─────────────────────────────────────
    filter_where = _build_filter(category, department)
    relevant_docs = await async_similarity_search(
        search_query, k=25, filter_where=filter_where
    )

    # ── Step 4: Group-scope filtering ─────────────────────────────────────────
    if relevant_docs:
        from db.database import get_document_group_mapping
        doc_group_map = await get_document_group_mapping()

        filtered = []
        for doc in relevant_docs:
            doc_id = doc.metadata.get("doc_id")
            doc_group_id = doc_group_map.get(doc_id)

            if is_super_admin:
                filtered.append(doc)
            elif group_id is None:
                if doc_group_id is None or doc_group_id == 0:
                    filtered.append(doc)
            else:
                if doc_group_id == group_id:
                    filtered.append(doc)

        relevant_docs = filtered[:8]

    # ── Step 5: Handle no-results cases ──────────────────────────────────────
    if not relevant_docs:
        if get_collection_count() == 0:
            return {
                "answer": "I don't have any HR policy documents loaded yet. Please ask your HR admin to upload the policy documents first.",
                "sources": [],
                "model_used": "none",
                "fallback_used": False,
                "ticket_token": None,
            }

        token = uuid.uuid4().hex[:12]
        answer = (
            "I wasn't able to find any relevant information about your question in our current HR policies. "
            "It may be outside the scope of what's covered in our policy documents. "
            "Would you like to raise a support ticket so our HR team can help you directly?"
        )
        return {
            "answer": answer,
            "sources": [],
            "model_used": "none",
            "fallback_used": False,
            "ticket_token": token,
        }

    # ── Step 6: Build prompt & generate answer ────────────────────────────────
    prompt = build_prompt(
        question=question,
        normalized_question=rewritten,
        context_chunks=relevant_docs,
        history=history,
        dynamic_filters=dynamic_filters,
    )

    try:
        answer, model_used, fallback_used = await generate_answer(prompt, dynamic_filters=dynamic_filters)
    except OllamaUnavailableError as e:
        print(f"[RAG] Ollama unavailable: {e}")
        return {
            "answer": (
                "⚠️ **AI Engine Unavailable**\n\n"
                "The local AI model (Ollama) is currently not running or has crashed. "
                "Please contact your system administrator to restart the AI service.\n\n"
                "In the meantime, you can raise a support ticket and our HR team will assist you directly."
            ),
            "sources": [],
            "model_used": "unavailable",
            "fallback_used": True,
            "ticket_token": uuid.uuid4().hex[:12],
        }

    # ── Step 7: Sentinel detection ────────────────────────────────────────────
    answer_upper = answer.upper()
    is_unknown   = "[UNKNOWN]"    in answer_upper
    is_irrelevant = "[IRRELEVANT]" in answer_upper
    is_unclear   = "[UNCLEAR]"   in answer_upper

    needs_ticket = is_unknown or is_irrelevant or is_unclear
    token = None

    if is_irrelevant:
        token = uuid.uuid4().hex[:12]
        answer = (
            "I'm sorry, but your question doesn't appear to be related to our HR policies or workplace topics. "
            "I can only assist with HR-related questions such as leave, benefits, payroll, conduct, and company policies.\n\n"
            "If you believe this is an HR-related matter, would you like to raise a support ticket for our HR team to review?"
        )
    elif is_unclear:
        token = uuid.uuid4().hex[:12]
        answer = (
            "I'm sorry, I wasn't able to understand your question. Could you please rephrase it more clearly?\n\n"
            "If this is an urgent HR matter, would you like to raise a support ticket for our HR team to review?"
        )
    elif is_unknown:
        token = uuid.uuid4().hex[:12]
        answer = (
            "I'm sorry, I don't have specific information about that in our current HR policies. "
            "Would you like to raise a support ticket so our HR team can look into this for you?"
        )

    # ── Step 8: Build source citations ────────────────────────────────────────
    sources = [
        SourceChunk(
            content=doc.page_content[:200] + ("..." if len(doc.page_content) > 200 else ""),
            source=doc.metadata.get("source", "Unknown"),
            page=doc.metadata.get("page"),
            score=doc.metadata.get("score"),
        )
        for doc in relevant_docs[:5]
    ]

    return {
        "answer": answer,
        "sources": sources,
        "model_used": model_used,
        "fallback_used": fallback_used,
        "ticket_token": token if needs_ticket else None,
    }
