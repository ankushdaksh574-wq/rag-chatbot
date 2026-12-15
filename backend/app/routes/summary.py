import json
import re
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.app.services.retriever import retrieve_chunks, format_context
from backend.app.services.llm import get_llm
from langchain_core.prompts import ChatPromptTemplate

router = APIRouter()

class SummaryRequest(BaseModel): 
    collection_name: str
    filename: str


@router.post("/summary")
async def generate_summary(request: SummaryRequest):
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
            raise ValueError("No JSON in response")

        data = json.loads(match.group())
        return data

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Summary error: {str(e)}") 