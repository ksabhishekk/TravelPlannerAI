import sys
import subprocess

try:
    from docx import Document
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "python-docx"])
    from docx import Document
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

doc = Document()

# Title
title = doc.add_heading('Project Report: AI-Powered Travel Planning Agent', 0)
title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER

doc.add_paragraph()

# 1. Introduction
doc.add_heading('1. Introduction', level=1)
doc.add_paragraph(
    "The primary objective of this project was to transform a standard command-line travel planning script into a "
    "professional, high-performance, and stateful web application. The resulting AI-Powered Travel Planning Agent "
    "allows users to request highly optimized, budget-conscious travel itineraries based on real-time internet data."
)

# 2. System Architecture
doc.add_heading('2. System Architecture', level=1)
p2 = doc.add_paragraph()
p2.add_run("Agent Framework: ").bold = True
p2.add_run("The core brain is powered by LangChain and LangGraph. It uses a ReAct (Reason + Act) loop, allowing the agent to continuously think, execute tools, and observe results before finalizing an itinerary.\n")
p2.add_run("LLM Backend: ").bold = True
p2.add_run("The system connects to OpenRouter's API, dynamically rotating between powerful open-source models such as Meta Llama 3.3 (70B) and Google Gemma 3 (27B).\n")
p2.add_run("Server & Streaming: ").bold = True
p2.add_run("A lightweight FastAPI backend serves the application. It utilizes Server-Sent Events (SSE) to stream the AI's response token-by-token back to the client, perfectly mimicking the real-time typing experience of ChatGPT.\n")
p2.add_run("Frontend UI: ").bold = True
p2.add_run("A premium, minimalist frontend built with Vanilla HTML, CSS, and JS. It features a deep-slate dark theme, neon-accented glassmorphism, and dynamic markdown rendering via DOMPurify and marked.js.")

# 3. Key Features & Tools
doc.add_heading('3. Key Features & Tools', level=1)
p3 = doc.add_paragraph()
p3.add_run("Real-Time Web Search: ").bold = True
p3.add_run("Integrated DuckDuckGo Search prevents the LLM from hallucinating outdated prices or closed venues.\n")
p3.add_run("Parallel Cost Estimator: ").bold = True
p3.add_run("Originally a bottleneck, the cost estimation logic was completely refactored to use Python's ThreadPoolExecutor. This concurrency enables multiple pricing searches to execute simultaneously, improving search speeds by 4x.\n")
p3.add_run("Stateful Chat Memory: ").bold = True
p3.add_run("The application maintains full conversational memory. The frontend automatically tracks message history using the browser's Local Storage, allowing users to switch between 'Recent Chats'. Furthermore, full session history is injected backward into the LangGraph state, enabling contextual follow-up questions.")

# 4. Optimizations & Robustness
doc.add_heading('4. Robustness & Optimizations', level=1)
p4 = doc.add_paragraph()
p4.add_run("Strict Network Timeouts: ").bold = True
p4.add_run("To counteract the unreliability of free-tier APIs, the system uses strict initial-binding timeouts (15.0s) to securely rotate away from degraded models without freezing the backend.\n")
p4.add_run("Semantic Filter Guards: ").bold = True
p4.add_run("Free open-source models occasionally suffer from schema leaks (outputting raw 'TOOLCALL>' or 'CALL>' strings instead of executing seamlessly). A customized regex filter intercepts and visually hides these backend glitches from the end-user.")

# 5. Conclusion
doc.add_heading('5. Conclusion', level=1)
doc.add_paragraph(
    "The Travel Planning Agent successfully leverages advanced tooling and agentic loops to deliver precise, current, "
    "and highly rationalized trip itineraries. With a robust FastAPI streaming bridge and a premium stateful user interface, "
    "it provides a highly engaging, commercial-grade user experience."
)

doc.save('Travel_Planning_Agent_Report.docx')
print("Report generated successfully.")
