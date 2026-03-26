"""
=============================================================================
 TRAVEL PLANNING AGENT  -  Fully Web-Search Powered
 LangGraph + OpenRouter (Python 3.14 Compatible)
=============================================================================
 SETUP:
   pip install -U langchain-core langchain-openai langgraph langchain-community ddgs
 RUN:
   python travel_planning_agent.py
=============================================================================
"""

# -- Standard library ---------------------------------------------------------
import os
import json
import logging
import time
from typing import Annotated, TypedDict

# -- Suppress all noisy library warnings/logs ---------------------------------
logging.disable(logging.CRITICAL)
os.environ["PYTHONWARNINGS"] = "ignore"
import warnings
warnings.filterwarnings("ignore")

# -- LangChain / LangGraph ----------------------------------------------------
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_community.tools import DuckDuckGoSearchRun


# =============================================================================
#  API KEY  -  OpenRouter (free models, no billing needed)
#  Get yours at: https://openrouter.ai/keys
# =============================================================================

OPENROUTER_API_KEY = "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"  # ADD API KEY HERE


# =============================================================================
#  SHARED SEARCH ENGINE  (used by both tools)
# =============================================================================

_search = DuckDuckGoSearchRun()

def do_search(query: str) -> str:
    """Run a single DuckDuckGo search and return results (max 600 chars)."""
    try:
        result = _search.run(query)
        return result[:600] if result else "No results found."
    except Exception as e:
        return f"Search error: {e}"


# =============================================================================
#  TOOL 1  -  Web Search
#  Purpose : Find attractions, activities, culture info, local tips
# =============================================================================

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


# =============================================================================
#  TOOL 2  -  Cost Estimator (100% web-search powered, NO hardcoded data)
#  Purpose : Search the web for REAL current prices and return a cost summary
# =============================================================================

@tool
def cost_estimator(destination_and_days: str) -> str:
    """
    Search the web for REAL, up-to-date travel costs for a destination.
    Input format : '<destination>, <number_of_days>'   e.g. 'Tokyo, 5'
    Output       : live cost research from the web covering hotel, food,
                   transport, activities, and flights in USD.
    """
    # -- Parse input ----------------------------------------------------------
    try:
        parts       = destination_and_days.split(",")
        destination = parts[0].strip()
        days        = int(parts[1].strip()) if len(parts) > 1 else 3
    except (ValueError, IndexError):
        return "Invalid input. Please use format: '<destination>, <days>'  e.g. 'Paris, 7'"

    # -- 4 targeted web searches for each cost category ----------------------
    searches = {
        "Hotel"    : f"average hotel price per night {destination} 2025 budget mid-range USD",
        "Food"     : f"average daily food cost tourist {destination} 2025 USD meals",
        "Transport": f"public transport daily cost {destination} 2025 metro bus tourist",
        "Flights"  : f"cheapest round trip flights to {destination} 2025 USD",
    }

    cost_data = {}
    for category, query in searches.items():
        cost_data[category] = do_search(query)

    # -- Format a structured report for the LLM to interpret -----------------
    report = (
        f"=== LIVE COST RESEARCH: {destination.upper()} ({days} DAYS) ===\n\n"
    )

    for category, result in cost_data.items():
        report += f"[{category} Costs]\n{result}\n\n"

    report += (
        f"=== INSTRUCTIONS ===\n"
        f"Using ONLY the search results above, produce a cost breakdown table:\n"
        f"  - Average hotel cost per night (USD)\n"
        f"  - Average daily food cost (USD)\n"
        f"  - Average daily transport cost (USD)\n"
        f"  - Average daily activities cost (USD)\n"
        f"  - Estimated round-trip flight cost (USD)\n"
        f"  - Total estimated trip cost for {days} days (USD)\n"
        f"If exact numbers are unavailable, give a realistic range.\n"
        f"Destination: {destination} | Duration: {days} days"
    )

    return report


# =============================================================================
#  LLM SETUP  -  Auto-fallback across free OpenRouter models
# =============================================================================

FREE_MODELS = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "google/gemma-3-27b-it:free",
    "openrouter/free",                          # catch-all: picks any free model
]

def create_llm(model: str) -> ChatOpenAI:
    return ChatOpenAI(
        model=model,
        temperature=0.3,
        openai_api_key=OPENROUTER_API_KEY,
        openai_api_base="https://openrouter.ai/api/v1",
    )

def get_llm():
    """Silently probe each model; return the first one that is available."""
    for model in FREE_MODELS:
        try:
            llm = create_llm(model)
            llm.invoke("hi", max_tokens=1)
            return llm, model
        except Exception as e:
            if "429" in str(e) or "rate" in str(e).lower():
                time.sleep(1)
            continue
    # Last resort — return without probing
    return create_llm(FREE_MODELS[-1]), FREE_MODELS[-1]


# =============================================================================
#  LANGGRAPH  -  ReAct Agent (Reason -> Act -> Observe loop)
# =============================================================================

tools = [web_search, cost_estimator]

SYSTEM_PROMPT = """You are an expert AI Travel Planner.
Your job is to create a detailed, accurate, and well-structured travel itinerary.

Follow these steps for EVERY request:
1. Use web_search to find top attractions, food spots, and tips for the destination.
2. Use web_search again for transport options and neighbourhood recommendations.
3. Use cost_estimator to get REAL current prices from the web.
4. Synthesize everything into a complete itinerary using this exact structure:

   ## Trip Summary
   ## Cost Breakdown  (use real numbers from cost_estimator)
   ## Day-by-Day Itinerary  (Morning / Afternoon / Evening for each day)
   ## Food Recommendations
   ## Transport Guide
   ## Practical Tips  (visa, currency, weather, safety, connectivity)

Always base cost figures on the web search results from cost_estimator.
Never invent prices from memory.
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


# =============================================================================
#  CONSOLE OUTPUT  -  Clean, structured, Windows-safe (no emojis)
# =============================================================================

DIVIDER     = "=" * 62
THIN_DIV    = "-" * 62

TOOL_LABELS = {
    "web_search"    : "[WEB SEARCH]",
    "cost_estimator": "[COST SEARCH]",
}
TOOL_DESC = {
    "web_search"    : "Searching the web for travel info",
    "cost_estimator": "Searching web for real-time costs",
}

def print_banner():
    print("\n" + DIVIDER)
    print("         >>  TRAVEL PLANNING AGENT  <<")
    print("      Powered by Live Web Search + AI Reasoning")
    print(DIVIDER)

def print_step(step: int, tool_name: str, detail: str = ""):
    label = TOOL_LABELS.get(tool_name, "[TOOL]")
    desc  = TOOL_DESC.get(tool_name, "Processing")
    info  = f" | {detail[:50]}" if detail else ""
    print(f"  {label}  Step {step}: {desc}{info}...", flush=True)

def print_itinerary(answer: str):
    print("\n" + DIVIDER)
    print("                  YOUR ITINERARY")
    print(DIVIDER)
    print(answer)
    print(DIVIDER + "\n")

def run_agent(user_request: str):
    """Run the full agent pipeline and display clean output."""

    print(f"\n  Preparing your trip plan...")
    print(f"  Request : {user_request}\n")

    llm, model = get_llm()
    print(f"  Model   : {model}")
    print(f"  Tools   : web_search (live), cost_estimator (live)")
    print(THIN_DIV)
    print("  Researching your trip...\n")

    graph       = build_graph(llm)
    init_state  = {"messages": [HumanMessage(content=user_request)]}

    final_state = None
    step        = 0
    seen        = set()

    for state in graph.stream(init_state, stream_mode="values"):
        final_state = state
        last_msg    = state["messages"][-1]

        if isinstance(last_msg, AIMessage) and last_msg.tool_calls:
            for tc in last_msg.tool_calls:
                uid = f"{tc['name']}|{json.dumps(tc['args'], sort_keys=True)}"
                if uid not in seen:
                    seen.add(uid)
                    step += 1
                    # Show the actual search query being used
                    detail = list(tc["args"].values())[0] if tc["args"] else ""
                    print_step(step, tc["name"], str(detail))

    print(f"\n  Done! {step} web searches completed.")

    # Print the final itinerary
    if final_state:
        for msg in reversed(final_state["messages"]):
            if isinstance(msg, AIMessage) and msg.content:
                print_itinerary(msg.content)
                return

    print("\n  Could not generate itinerary. Please try again.\n")


# =============================================================================
#  MAIN  -  Interactive user input loop
# =============================================================================

if __name__ == "__main__":
    print_banner()
    print()
    print("  All costs are fetched live from the web - no hardcoded prices.")
    print("  Type 'quit' to exit.\n")
    print("  Example requests:")
    print("  - Plan a 5-day solo trip to Tokyo for culture, food and tech")
    print("  - 7-day family trip to Paris in July, 2 adults 2 kids, budget?")
    print("  - 4-day budget backpacker trip to Bali under $500")
    print("  - 10-day Europe trip covering Rome and London")
    print()

    while True:
        try:
            user_input = input("  Your request : ").strip()

            if not user_input:
                print("  Please enter a travel request.\n")
                continue

            if user_input.lower() in ("quit", "exit", "q"):
                print("\n  Safe travels! Goodbye.\n")
                break

            run_agent(user_input)

            again = input("  Plan another trip? (yes / no) : ").strip().lower()
            if again not in ("yes", "y"):
                print("\n  Safe travels! Goodbye.\n")
                break
            print()

        except KeyboardInterrupt:
            print("\n\n  Interrupted. Goodbye!\n")
            break