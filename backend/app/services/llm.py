from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from backend.app.config import GROQ_API_KEY, LLM_MODEL


# =============================================
#   LLM Setup
#   - Creates a Groq-powered LLM instance
# =============================================
def get_llm() -> ChatGroq:
    """
    Creates and configures the Groq LLM.

    Returns:
        ChatGroq: Configured LLM object
    """

    llm = ChatGroq(
        api_key=GROQ_API_KEY,
        model_name=LLM_MODEL,      # Example: llama3-70b-8192
        temperature=0.2,           # Low = focused answers, High = creative answers
        max_tokens=1024            # Maximum response length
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
- Mention the source and page number when possible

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
def generate_answer(context: str, question: str) -> str:
    """
    Generates an answer using the provided context and question.

    Args:
        context: Output from retriever.format_context()
        question: Original user question

    Returns:
        str: Generated answer from the LLM
    """

    llm = get_llm()
    prompt = get_prompt_template()

    # Create a LangChain pipeline
    # Prompt -> LLM
    chain = prompt | llm

    # Generate response
    response = chain.invoke({
        "context": context,
        "question": question
    })

    # Return only the generated text
    return response.content
