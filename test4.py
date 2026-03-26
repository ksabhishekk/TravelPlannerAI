from langchain_openai import ChatOpenAI
from langchain_core.tools import tool

@tool
def dummy():
    """Dummy"""
    pass

OPENROUTER_API_KEY = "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"
MODELS = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "google/gemma-3-27b-it:free",
    "openrouter/free",
]

for m in MODELS:
    print(f"Testing {m}")
    try:
        llm = ChatOpenAI(
            model=m, 
            api_key=OPENROUTER_API_KEY, 
            base_url="https://openrouter.ai/api/v1",
            request_timeout=15.0,
            max_retries=1
        )
        bound = llm.bind_tools([dummy])
        res = bound.invoke("test")
        print("Success:", res)
    except Exception as e:
        print("Error:", e)
