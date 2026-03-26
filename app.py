import os
import json
import logging
import time
from typing import Annotated, TypedDict
from concurrent.futures import ThreadPoolExecutor

import warnings
warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)
os.environ["PYTHONWARNINGS"] = "ignore"

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, AIMessage, AIMessageChunk, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_community.tools import DuckDuckGoSearchRun

# OpenRouter Key
OPENROUTER_API_KEY = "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"

_search = DuckDuckGoSearchRun()
search_executor = ThreadPoolExecutor(max_workers=4)

def do_search(query: str) -> str:
    print(f"-> Searching duckduckgo: {query}")
    try:
        # Prevent ThreadPoolExecutor from blocking by using a global executor
        future = search_executor.submit(_search.run, query)
        result = future.result(timeout=4.0)
        return result[:800] if result else "No results found."
    except TimeoutError:
        return "Search timed out due to rate limits. Rely on your general knowledge."
    except Exception as e:
        return f"Search error: {e}"

@tool
def web_search(query: str) -> str:
    """
    Search the web for travel information about a destination.
    Use this for: top attractions, things to do, local culture, food spots,
    neighbourhoods, transport options, visa info, weather, travel tips.
    Input : a specific search query string.
    Output: text summary from top web results.
    """
    return do_search(query)

@tool
def cost_estimator(destination_and_days: str) -> str:
    """
    Search the web for REAL, up-to-date travel costs for a destination.
    Input format : '<destination>, <number_of_days>'   e.g. 'Tokyo, 5'
    Output       : live cost research from the web covering hotel, food,
                   transport, activities, and flights in USD.
    """
    print(f"-> cost_estimator trigger for: {destination_and_days}")
    try:
        parts = destination_and_days.split(",")
        destination = parts[0].strip()
        days = int(parts[1].strip()) if len(parts) > 1 else 3
    except:
        return "Invalid input format: '<destination>, <days>'"

    query = f"average travel costs {destination} budget hotel food public transport 2025"
    cost_data = do_search(query)

    report = f"=== LIVE COST RESEARCH: {destination.upper()} ({days} DAYS) ===\n\n[Cost Data]\n{cost_data}\n\n"

    report += (
        "=== INSTRUCTIONS ===\n"
        "Using ONLY the search results above, produce a cost breakdown table:\n"
        "- Average hotel cost per night (USD)\n"
        "- Average daily food cost (USD)\n"
        "- Average daily transport cost (USD)\n"
        "- Average daily activities cost (USD)\n"
        "- Estimated round-trip flight cost (USD)\n"
        f"- Total estimated trip cost for {days} days (USD)\n"
        f"If exact numbers are unavailable, give a realistic range. Dest: {destination} | Duration: {days} days"
    )
    return report

FREE_MODELS = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "google/gemma-3-27b-it:free",
    "openrouter/free",
]

def create_llm(model: str) -> ChatOpenAI:
    return ChatOpenAI(
        model=model,
        temperature=0.3,
        openai_api_key=OPENROUTER_API_KEY,
        openai_api_base="https://openrouter.ai/api/v1",
    )

def get_llm():
    """Dynamically get an available model that supports tools."""
    for model_name in FREE_MODELS:
        try:
            print(f"Testing {model_name}...")
            # Use strict timeout for quick testing to prevent infinite hanging
            test_llm = ChatOpenAI(
                model=model_name, 
                api_key=OPENROUTER_API_KEY, 
                base_url="https://openrouter.ai/api/v1",
                request_timeout=15.0,
                max_retries=0
            )
            bound = test_llm.bind_tools(tools)
            bound.invoke("test") # Force it to output or fail quickly
            print(f"-> Selected {model_name}")
            
            # Return real instance with standard timeouts
            return ChatOpenAI(
                model=model_name, 
                api_key=OPENROUTER_API_KEY, 
                base_url="https://openrouter.ai/api/v1",
                request_timeout=60.0
            ), model_name
        except Exception as e:
            print(f"-> {model_name} unavailable: {e}")
            continue
            
    raise Exception("All AI models are currently busy or unavailable. Please try again.")

tools = [web_search, cost_estimator]

SYSTEM_PROMPT = """You are an expert AI Travel Planner with advanced reasoning capabilities.
Your job is to create a well-structured, highly optimized travel itinerary based ONLY on real-time data.

CRITICAL INSTRUCTIONS TO PREVENT CRASHES:
- DO NOT perform more than 2 or 3 web searches. Aggregate your queries into broad searches (e.g. "Rome top attractions neighborhoods public transport").
- Use cost_estimator exactly ONCE.
- If web searches give limited info, just rely on your internal knowledge. Do not endlessly search.

Use this exact structure for your final output:

## Reasoning & Optimization
(Explain your thought process here: How did you optimize the route? Why did you pick certain transport or neighborhoods? What tradeoffs or budget optimizations did you make?)

## Trip Summary
(A brief overview of the trip style and overall vibe)

## Cost Breakdown (Real numbers)
(Use the results from the cost_estimator tool to build a table)

## Day-by-Day Itinerary 
(Morning / Afternoon / Evening for each day)

## Food Recommendations
(Top dishes and specific spots picked up during search)

## Transport & Practical Tips
(Specific advice on airports, visas, transit passes, or local customs)
"""

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]

def build_graph(llm):
    llm_with_tools = llm.bind_tools(tools)
    def agent_node(state: AgentState) -> AgentState:
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}
    tool_node = ToolNode(tools)
    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)
    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", tools_condition)
    graph.add_edge("tools", "agent")
    return graph.compile()

app = FastAPI()

# Mount static folder for frontend resources
app.mount("/static", StaticFiles(directory="static"), name="static")

class MessageDict(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    query: str
    history: list[MessageDict] = []

async def generate_response(query: str, history: list[MessageDict]):
    try:
        llm, model = get_llm()
        graph = build_graph(llm)
        
        # Load historical context
        messages = []
        for h in history:
            if h.role == 'user':
                messages.append(HumanMessage(content=h.content))
            else:
                messages.append(AIMessage(content=h.content))
        
        messages.append(HumanMessage(content=query))
        init_state = {"messages": messages}
        
        yield f"data: {json.dumps({'type': 'info', 'message': f'Assigned Model: {model}'})}\n\n"

        for msg, metadata in graph.stream(init_state, stream_mode="messages"):
            if isinstance(msg, AIMessageChunk) and msg.content:
                content = msg.content
                if isinstance(content, list) and len(content) > 0 and 'text' in content[0]:
                    content = content[0]['text']
                if isinstance(content, str):
                    yield f"data: {json.dumps({'type': 'chunk', 'content': content})}\n\n"

        yield "data: [DONE]\n\n"
    except Exception as e:
        yield f"data: {json.dumps({'type': 'error', 'content': f'Agent Error: {str(e)}'})}\n\n"
        yield "data: [DONE]\n\n"

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    return StreamingResponse(generate_response(request.query, request.history), media_type="text/event-stream")

@app.get("/")
async def get_root():
    with open("static/index.html", "r") as f:
        return HTMLResponse(f.read())

if __name__ == "__main__":
    import uvicorn
    # run with `uvicorn app:app --reload`
    uvicorn.run(app, host="127.0.0.1", port=8000)
