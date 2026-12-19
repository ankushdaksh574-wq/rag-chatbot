import json
import logging
import re

import groq
from fastapi import APIRouter, Depends, HTTPException, Response
from langchain_core.prompts import ChatPromptTemplate

from backend.app.models.request_models import ChatRequest, MultiChatRequest
from backend.app.services.llm import generate_answer, invoke_prompt
from backend.app.services.llm_usage import CallUsage, QuestionUsage
from backend.app.services.retriever import (
    retrieve_chunks,
    retrieve_chunks_from_many,
    format_context,
    resolve_citations,
    select_chat_context,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# =============================================
#   Follow-up questions
#   A second, small LLM call that suggests 3 next questions
# =============================================
FOLLOWUP_PROMPT = ChatPromptTemplate.from_template("""
Based on this question and answer, generate exactly 3 short follow-up questions.

Original Question: {question}
Answer: {answer}

RULES:
- Return ONLY 3 questions, one per line
- Each question should be short (max 10 words)
- Questions should be related to the answer
- Write the questions in the same language as the original question
- No numbering, no bullet points, no extra text
""")

# If the answer says nothing was found, follow-up questions are pointless
NOT_FOUND_TEXT = "could not find this information"


def track_question(response: Response):
    usage = QuestionUsage()
    response.headers["X-Request-ID"] = usage.request_id
    try:
        yield usage
    finally:
        logger.info("chat_usage %s", json.dumps(usage.summary()))


def generate_followup_questions(question: str, answer: str, usage: CallUsage) -> list[str]:
    """Return up to 3 follow-up questions. Returns [] if anything goes wrong."""
    try:
        response = invoke_prompt(FOLLOWUP_PROMPT, {"question": question, "answer": answer}, usage)

        questions = []
        for line in response.content.strip().split("\n"):
            # Remove "1." / "2)" / "-" / "*" in case the model adds them anyway
            line = re.sub(r"^\s*(\d+[.)]|[-*\u2022])\s*", "", line).strip()
            if "?" in line:
                questions.append(line)

        return questions[:3]

    except Exception as error:
        # The answer is already ready, so a failed follow-up call must not break the response
        logger.warning(f"Could not generate follow-up questions: {error}")
        return []


# =============================================
#   Shared logic for /chat and /chat-multi
# =============================================
def answer_from_chunks(question: str, chunks: list[dict], usage: QuestionUsage) -> dict:
    """Ask the LLM to answer from the chunks, and build the response for the UI."""
    chunks = select_chat_context(chunks)
    answer = generate_answer(context=format_context(chunks), question=question, usage=usage.answer)

    answer, sources = resolve_citations(answer, chunks)

    if NOT_FOUND_TEXT in answer.lower():
        followups = []   # saves one LLM call
    else:
        followups = generate_followup_questions(question=question, answer=answer, usage=usage.followup)

    return {
        "question": question,
        "answer": answer,
        "sources": sources,
        "followup_questions": followups,
    }


def empty_response(question: str, message: str) -> dict:
    """Response used when no chunk was found."""
    return {"question": question, "answer": message, "sources": [], "followup_questions": []}


def to_http_error(error: Exception) -> HTTPException:
    """
    Turn an internal error into a clear message for the user.
    The details go to the log only, never to the user.
    """
    if isinstance(error, groq.RateLimitError):
        logger.warning(f"Groq rate limit reached: {error}")
        return HTTPException(status_code=429, detail="The AI service is busy right now. Please try again in a minute.")

    if isinstance(error, groq.APITimeoutError):
        logger.warning(f"Groq request timed out: {error}")
        return HTTPException(status_code=504, detail="The AI service took too long to answer. Please try again.")

    if isinstance(error, groq.APIConnectionError):
        logger.warning(f"Could not reach Groq: {error}")
        return HTTPException(status_code=503, detail="Could not reach the AI service. Please try again.")

    logger.error("Chat failed", exc_info=error)
    return HTTPException(status_code=500, detail="Something went wrong while answering. Please try again.")


# =============================================
#   Chat with ONE PDF
#   POST /api/chat
#
#   "def" (not "async def") on purpose: FastAPI runs it in a worker thread, so
#   the slow embedding and LLM calls do not freeze the server for other users.
# =============================================
@router.post("/chat")
def chat(request: ChatRequest, usage: QuestionUsage = Depends(track_question)):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    try:
        chunks = retrieve_chunks(
            query=question,
            collection_name=request.collection_name,
            top_k=3,
        )

        if not chunks:
            return empty_response(question, "No relevant information found. Please upload a PDF first.")

        return answer_from_chunks(question, chunks, usage)

    except HTTPException:
        raise
    except Exception as error:
        raise to_http_error(error) from error


# =============================================
#   Chat with SEVERAL PDFs together
#   POST /api/chat-multi
#   Chunks from all selected PDFs are ranked together, and each source
#   shows which PDF it came from.
# =============================================
@router.post("/chat-multi")
def chat_multi(request: MultiChatRequest, usage: QuestionUsage = Depends(track_question)):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    # Remove repeated names but keep the order
    collection_names = list(dict.fromkeys(request.collection_names))
    if not collection_names:
        raise HTTPException(status_code=400, detail="Please select at least one document.")

    try:
        chunks = retrieve_chunks_from_many(
            query=question,
            collection_names=collection_names,
            top_k=5,   # a bit more than single-PDF, because the context comes from several documents
        )

        if not chunks:
            return empty_response(question, "No relevant information found in the selected documents.")

        return answer_from_chunks(question, chunks, usage)

    except HTTPException:
        raise
    except Exception as error:
        raise to_http_error(error) from error 