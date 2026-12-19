from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from backend.app.services.llm_usage import CallUsage
from backend.app.config import GROQ_API_KEY, LLM_MODEL, LLM_MAX_TOKENS, LLM_REASONING_EFFORT


# =============================================
#   LLM Setup
#   - Creates a Groq-powered LLM instance
# =============================================
def get_llm(http_client=None) -> ChatGroq:
    """
    Creates and configures the Groq LLM.

    Returns:
        ChatGroq: Configured LLM object
    """

    llm = ChatGroq(
        http_client=http_client,
        api_key=GROQ_API_KEY,
        model_name=LLM_MODEL,      # Example: llama3-70b-8192
        temperature=0.2,           # Low = focused answers, High = creative answers
        max_tokens=LLM_MAX_TOKENS,
        reasoning_effort=LLM_REASONING_EFFORT or None,
    )

    return llm


# =============================================
#   Prompt Template
#   - Defines instructions for the LLM
# =============================================
def get_prompt_template() -> ChatPromptTemplate:
    """
    Creates the prompt template used by the LLM.

    Returns:
        ChatPromptTemplate: Prompt template object
    """

    template = """
You are a helpful assistant that answers questions based on the provided document context.

INSTRUCTIONS:
- Answer ONLY based on the provided context
- If the answer is not in the context, say "I could not find this information in the provided documents"
- Be concise and accurate
- When passages have IDs such as [S1], append the exact ID of each supporting passage
  to the claim it supports. For a calculation, cite the passages for all inputs.
  Write multiple IDs separately, for example [S1][S3]. Do not write filenames or
  page numbers yourself. Omit IDs when the information is unavailable.
- For context without passage IDs, mention the source and page when possible.

CONTEXT FROM DOCUMENTS:
{context}

USER QUESTION:
{question}

ANSWER:
"""

    prompt = ChatPromptTemplate.from_template(template)

    return prompt


# =============================================
#   Generate Answer
#   - Uses context and question to generate a response
# =============================================
def invoke_prompt(prompt, values: dict, usage: CallUsage | None = None):
    if usage is None:
        return (prompt | get_llm()).invoke(values)
    with usage.client() as client:
        response = (prompt | get_llm(http_client=client)).invoke(values)
        usage.record_response(response)
        return response


def generate_answer(context: str, question: str, usage: CallUsage | None = None) -> str:
    """
    Generates an answer using the provided context and question.

    Args:
        context: Output from retriever.format_context()
        question: Original user question

    Returns:
        str: Generated answer from the LLM
    """

    response = invoke_prompt(get_prompt_template(), {"context": context, "question": question}, usage)

    # Return only the generated text
    return response.content
