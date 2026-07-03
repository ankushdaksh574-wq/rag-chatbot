from fastapi import APIRouter, HTTPException
from backend.app.models.request_models import ChatRequest
from backend.app.services.vector_store import search_chunks
from backend.app.services.llm import generate_answer, get_llm
from langchain_core.prompts import ChatPromptTemplate

import logging

logger = logging.getLogger(__name__)

router = APIRouter()


# =============================================
#   Generate Follow-up Questions
# =============================================
def generate_followup_questions(question: str, answer: str) -> list[str]:
    """
    User ke question aur bot ke answer ke basis pe
    3 related follow-up questions generate karta hai.
    """
    try:
        llm = get_llm()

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

        chain = prompt | llm

        response = chain.invoke({
            "question": question,
            "answer": answer
        })

        lines = [
            line.strip()
            for line in response.content.strip().split("\n")
            if line.strip() and "?" in line
        ]

        return lines[:3]

    except Exception:
        return []


# =============================================
#   Chat Endpoint
# =============================================
@router.post("/chat")
async def chat(request: ChatRequest):

    # ── Step 1: Validate Question ─────────────────────────
    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    try:
        # ── Chat Request Log ───────────────────────────────
        logger.info(
            f"💬 Chat request | Collection: {request.collection_name} | "
            f"Question: {request.question}"
        )

        # ── Step 2: Retrieve Relevant Chunks ──────────────
        relevant_chunks = search_chunks(
            query=request.question,
            collection_name=request.collection_name,
            top_k=3
        )

        # ── Vector Search Log ─────────────────────────────
        logger.info(
            f"🔍 Retrieved {len(relevant_chunks)} chunks "
            f"from collection '{request.collection_name}'"
        )

        # ── Step 3: Handle Empty Results ──────────────────
        if not relevant_chunks:
            return {
                "question": request.question,
                "answer": "No relevant information found. Please upload a PDF first.",
                "sources": [],
                "followup_questions": []
            }

        # ── Step 4: Build Context ─────────────────────────
        context = "\n\n".join(
            [chunk["text"] for chunk in relevant_chunks]
        )

        # ── Step 5: Generate Answer ──────────────────────
        answer = generate_answer(
            context=context,
            question=request.question
        )

        # ── LLM Success Log ───────────────────────────────
        logger.info("🤖 Answer generated successfully")

        # ── Step 6: Collect Sources ──────────────────────
        sources = list({
            f"{chunk['source']} (Page {chunk['page_number']})"
            for chunk in relevant_chunks
        })

        # ── Step 7: Generate Follow-up Questions ─────────
        followup_questions = generate_followup_questions(
            question=request.question,
            answer=answer
        )

        # ── Step 8: Return Response ──────────────────────
        return {
            "question": request.question,
            "answer": answer,
            "sources": sources,
            "followup_questions": followup_questions
        }

    except Exception as e:
        # ── Error Log ────────────────────────────────────
        logger.exception(f"❌ Chat failed: {e}")

        raise HTTPException(
            status_code=500,
            detail=f"Chat error: {str(e)}"
        )
