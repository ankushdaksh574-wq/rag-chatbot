from fastapi import APIRouter, HTTPException
from backend.app.models.request_models import ChatRequest, MultiChatRequest   # Import multi-PDF model too
from backend.app.services.vector_store import search_chunks, search_multiple_collections   # Import multi-search function
from backend.app.services.llm import generate_answer
from backend.app.services.llm import get_llm
from langchain_core.prompts import ChatPromptTemplate

router = APIRouter()


# =============================================
#   Generate Follow-up Questions
#   - Answer ke baad 3 related questions generate karta hai
#   - Groq LLM use karta hai
#   - Returns list of 3 questions
# =============================================
def generate_followup_questions(question: str, answer: str) -> list[str]:
    """
    User ke question aur bot ke answer ke basis pe
    3 related follow-up questions generate karta hai.

    Args:
        question : User ka original question
        answer   : Bot ka generated answer

    Returns:
        list[str] : 3 follow-up questions
    """
    try:
        llm = get_llm()

        # Prompt — LLM ko sirf 3 questions return karne hain
        prompt = ChatPromptTemplate.from_template("""
Based on this question and answer, generate exactly 3 short follow-up questions.

Original Question: {question}
Answer: {answer}

RULES:
- Return ONLY 3 questions, one per line
- Each question should be short (max 10 words)
- Questions should be related to the answer
- No numbering, no bullet points, no extra text
- Just 3 plain questions on separate lines
""")

        chain    = prompt | llm
        response = chain.invoke({
            "question" : question,
            "answer"   : answer
        })

        # Response se 3 questions nikalo
        lines = [
            line.strip()
            for line in response.content.strip().split("\n")
            if line.strip() and "?" in line   # Sirf questions lao
        ]

        # Max 3 questions return karo
        return lines[:3]

    except Exception:
        # Agar kuch galat ho toh empty list return karo
        return []


# =============================================
#   Chat Endpoint
#   POST /chat
#   - Takes user question
#   - Searches relevant chunks from ChromaDB
#   - Generates answer using Groq LLM
#   - Generates 3 follow-up questions
#   - Returns answer + sources + follow-up questions
# =============================================
@router.post("/chat")
async def chat(request: ChatRequest):

    # ── Step 1: Validate Question ─────────────────────────
    if not request.question.strip():
        raise HTTPException(
            status_code = 400,
            detail      = "Question cannot be empty."
        )

    try:
        # ── Step 2: Retrieve Relevant Chunks ──────────────
        # Search ChromaDB for top 3 most relevant chunks
        # Change top_k to get more or fewer results
        relevant_chunks = search_chunks(
            query           = request.question,
            collection_name = request.collection_name,
            top_k           = 3
        )

        # ── Step 3: Handle Empty Results ──────────────────
        if not relevant_chunks:
            return {
                "question"          : request.question,
                "answer"            : "No relevant information found. Please upload a PDF first.",
                "sources"           : [],
                "followup_questions": []
            }

        # ── Step 4: Build Context String ──────────────────
        context = "\n\n".join([chunk["text"] for chunk in relevant_chunks])

        # ── Step 5: Generate Answer via LLM ───────────────
        answer = generate_answer(
            context  = context,
            question = request.question
        )

       # ── Step 6: Collect Sources with Preview Text ─────
        seen = set()
        sources = []
        for chunk in relevant_chunks:
            key = f"{chunk['source']}_page_{chunk['page_number']}"
            if key not in seen:
                seen.add(key)
                sources.append({
                    "file"    : chunk["source"],
                    "page"    : chunk["page_number"],
                    "preview" : chunk["text"][:200].strip(),  # First 200 chars
                    "score"   : round(chunk.get("rerank_score", 0), 3)
                })

        # ── Step 7: Generate Follow-up Questions ──────────
        # Answer ke baad 3 related questions generate karo
        followup_questions = generate_followup_questions(
            question = request.question,
            answer   = answer
        )

        # ── Step 8: Return Response ────────────────────────
        return {
            "question"           : request.question,
            "answer"             : answer,
            "sources"            : sources,
            "followup_questions" : followup_questions   # ✅ New field!
        }

    except Exception as e:
        raise HTTPException(
            status_code = 500,
            detail      = f"Chat error: {str(e)}"
        )
    

# =============================================
#   Multi-PDF Chat Endpoint (NEW)
#   POST /chat-multi
#   - Takes a question + list of selected document collections
#   - Searches ALL selected documents together
#   - Merges and re-ranks results from every document
#   - Generates ONE answer using context pulled from multiple PDFs
#   - Sources clearly show WHICH document each answer part came from
# =============================================
@router.post("/chat-multi")
async def chat_multi(request: MultiChatRequest):

    # ── Step 1: Validate Question ─────────────────────────
    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    # ── Step 2: Validate Document Selection ───────────────
    if not request.collection_names or len(request.collection_names) == 0:
        raise HTTPException(
            status_code=400,
            detail="Please select at least one document."
        )

    try:
        # ── Step 3: Search Across ALL Selected Documents ──
        relevant_chunks = search_multiple_collections(
            query=request.question,
            collection_names=request.collection_names,
            top_k=5   # slightly higher than single-PDF since context spans multiple docs
        )

        # ── Step 4: Handle Empty Results ──────────────────
        if not relevant_chunks:
            return {
                "question": request.question,
                "answer": "No relevant information found in the selected documents.",
                "sources": [],
                "followup_questions": []
            }

        # ── Step 5: Build Context String ──────────────────
        # Tag each chunk with its source filename so the LLM
        # knows which document each piece of information came from
        context = "\n\n".join([
            f"[From {chunk['source']}]: {chunk['text']}"
            for chunk in relevant_chunks
        ])

        # ── Step 6: Generate Answer via LLM ───────────────
        answer = generate_answer(
            context=context,
            question=request.question
        )

        # ── Step 7: Collect Sources with Preview Text ─────
        # Deduplicate by file + page, so the same chunk doesn't appear twice
        seen = set()
        sources = []
        for chunk in relevant_chunks:
            key = f"{chunk['source']}_page_{chunk['page_number']}"
            if key not in seen:
                seen.add(key)
                sources.append({
                    "file": chunk["source"],
                    "page": chunk["page_number"],
                    "preview": chunk["text"][:200].strip(),
                    "score": round(chunk.get("rerank_score", 0), 3)
                })

        # ── Step 8: Generate Follow-up Questions ──────────
        followup_questions = generate_followup_questions(
            question=request.question,
            answer=answer
        )

        # ── Step 9: Return Response ────────────────────────
        return {
            "question": request.question,
            "answer": answer,
            "sources": sources,
            "followup_questions": followup_questions
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Multi-document chat error: {str(e)}"
        )
