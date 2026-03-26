from app import get_llm, build_graph
from langchain_core.messages import HumanMessage, AIMessageChunk
import asyncio

async def test():
    llm, _ = get_llm()
    graph = build_graph(llm)
    init = {"messages": [HumanMessage(content="Hello, give me a short 10 word story.")]}
    for chunk, metadata in graph.stream(init, stream_mode="messages"):
        if isinstance(chunk, AIMessageChunk) and chunk.content:
            print(chunk.content, end="", flush=True)

asyncio.run(test())
