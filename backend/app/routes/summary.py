import logging
import re
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError
from backend.app.services.retriever import retrieve_chunks, format_context
from backend.app.services.llm import get_llm
from langchain_core.prompts import ChatPromptTemplate

router = APIRouter()

class SummaryRequest(BaseModel): 
    collection_name: str
    filename: str


class SummaryResponse(BaseModel):
    tldr: str
    topics: list[str]
    entities: list[str]
    dates: list[str]
    difficulty: str
    doc_type: str
    language: str


@router.post("/summary", response_model=SummaryResponse)
def generate_summary(request: SummaryRequest):
    try:
        chunks = retrieve_chunks(
            query="main topic overview introduction summary",
            collection_name=request.collection_name,
            top_k=5
        )

        if not chunks:
            raise HTTPException(status_code=404, detail="No chunks found.")

        context = format_context(chunks, with_labels=False)
        llm     = get_llm()

        prompt = ChatPromptTemplate.from_template(
            "Analyze this document and respond ONLY with valid JSON:\n\n"
            "{{\n"
            '  "tldr": "One sentence summary (max 20 words)",\n'
            '  "topics": ["topic1", "topic2", "topic3"],\n'
            '  "entities": ["entity1", "entity2"],\n'
            '  "dates": ["date1", "date2"],\n'
            '  "difficulty": "Technical",\n'
            '  "doc_type": "Report",\n'
            '  "language": "English"\n'
            "}}\n\n"
            "Document:\n{context}\n\nFilename: {filename}"
        )

        chain    = prompt | llm
        response = chain.invoke({
            "context" : context,
            "filename": request.filename
        })

        text  = response.content.strip()
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if not match:
            raise HTTPException(status_code=502, detail="Invalid summary response.")

        return SummaryResponse.model_validate_json(match.group())

    except ValidationError:
        raise HTTPException(status_code=502, detail="Invalid summary response.") from None
    except HTTPException:
        raise
    except Exception as error:
        logging.getLogger(__name__).error("Summary generation failed (%s)", type(error).__name__)
        raise HTTPException(status_code=500, detail="Could not generate summary.") from None 