const chatHistory = document.getElementById('chat-history');
const chatForm = document.getElementById('chat-form');
const userInput = document.getElementById('user-input');

function setText(text) {
    userInput.value = text;
    userInput.focus();
}

// Tab Switching Logic
const tabBtns = document.querySelectorAll('.tab-btn');
const uiChat = document.getElementById('ui-chat');
const uiItineraries = document.getElementById('ui-itineraries');

tabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
        tabBtns.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        if(btn.textContent.trim() === 'Chat') {
            uiChat.style.display = 'flex';
            uiItineraries.style.display = 'none';
        } else {
            uiChat.style.display = 'none';
            uiItineraries.style.display = 'flex';
        }
    });
});

// Chat Memory & Local Storage Logic
let chats = JSON.parse(localStorage.getItem('travel_chats')) || [];
let activeChatId = null;

function saveChats() {
    localStorage.setItem('travel_chats', JSON.stringify(chats));
    renderHistoryList();
}

function startNewChat() {
    activeChatId = Date.now().toString();
    chats.unshift({ id: activeChatId, title: "New Trip Plan", messages: [] });
    saveChats();
    chatHistory.innerHTML = `
        <div class="message assistant">
            <div class="msg-content">
                Hey! Tell me your destination, duration, and preferences, and I'll plan a customized, heavily optimized trip for you using real-time internet data and pricing. Ask me anything.
            </div>
        </div>
    `;
}

function renderHistoryList() {
    const list = document.getElementById('history-list');
    list.innerHTML = '';
    chats.forEach(chat => {
        const btn = document.createElement('button');
        btn.className = `history-item ${chat.id === activeChatId ? 'active' : ''}`;
        btn.textContent = chat.title;
        btn.onclick = () => loadChat(chat.id);
        list.appendChild(btn);
    });
}

function loadChat(id) {
    if (currentAbortController) currentAbortController.abort();
    activeChatId = id;
    const chat = chats.find(c => c.id === id);
    if (!chat) return;
    
    chatHistory.innerHTML = '';
    chat.messages.forEach(msg => {
        const div = document.createElement('div');
        div.className = `message ${msg.role}`;
        if (msg.role === 'user') {
            div.innerHTML = `<div class="msg-content">${msg.content}</div>`;
        } else {
            div.innerHTML = `<div class="msg-content">${DOMPurify.sanitize(marked.parse(msg.content))}</div>`;
        }
        chatHistory.appendChild(div);
    });
    chatHistory.scrollTop = chatHistory.scrollHeight;
    renderHistoryList();
}

document.getElementById('new-chat-btn').addEventListener('click', startNewChat);

let currentAbortController = null;

// Initialize UI
if (chats.length === 0) {
    startNewChat();
} else {
    loadChat(chats[0].id); // grab most recent
}

// Auto-resize textarea
userInput.addEventListener('input', function() {
    this.style.height = 'auto'; // default to shrink if text deleted
    this.style.height = (this.scrollHeight) + 'px'; // expand to fit content
});

// Submit on Enter, allow Shift+Enter for newlines
userInput.addEventListener('keydown', function(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        chatForm.dispatchEvent(new Event('submit'));
    }
});

chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();

    if (currentAbortController) {
        currentAbortController.abort();
        currentAbortController = null;
        document.getElementById('send-btn').innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg>`;
        document.querySelectorAll('.loading-dots').forEach(el => el.remove());
        if (!userInput.value.trim()) return;
    }

    const query = userInput.value.trim();
    if (!query) return;

    // Track active chat if it was deleted somehow
    let chat = chats.find(c => c.id === activeChatId);
    if (!chat) { startNewChat(); chat = chats[0]; }
    
    // Set title on first message
    if (chat.messages.length === 0) {
        chat.title = query.substring(0, 30) + (query.length > 30 ? "..." : "");
    }
    
    // Grab historical context before modifying array
    const historyPayload = chat.messages.map(m => ({ role: m.role, content: m.content }));
    
    // Save user message
    chat.messages.push({ role: 'user', content: query });
    saveChats();

    appendMessage(query, 'user');
    userInput.value = '';
    userInput.style.height = 'auto'; // reset height after send

    const botMsgDiv = document.createElement('div');
    botMsgDiv.className = 'message assistant';
    
    const containerDiv = document.createElement('div');
    containerDiv.className = 'msg-content';
    
    const contentDiv = document.createElement('div');
    containerDiv.appendChild(contentDiv);
    
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'loading-dots';
    loadingDiv.innerHTML = '<div class="dot"></div><div class="dot"></div><div class="dot"></div>';
    loadingDiv.style.marginTop = '8px';
    containerDiv.appendChild(loadingDiv);
    
    botMsgDiv.appendChild(containerDiv);
    
    chatHistory.appendChild(botMsgDiv);
    chatHistory.scrollTop = chatHistory.scrollHeight;

    document.getElementById('send-btn').innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="var(--bg-dark)" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12"></rect></svg>`;
    currentAbortController = new AbortController();

    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: query, history: historyPayload }),
            signal: currentAbortController.signal
        });

        const reader = response.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let buffer = '';
        let fullText = '';

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            let lines = buffer.split('\n');
            buffer = lines.pop(); 
            
            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const dataStr = line.replace('data: ', '').trim();
                    if (dataStr === '[DONE]') {
                        if (loadingDiv.parentNode) loadingDiv.remove();
                        break;
                    }
                    try {
                        const data = JSON.parse(dataStr);
                        if (data.type === 'chunk') {
                            fullText += data.content;
                            let displayText = fullText;
                            if (displayText.includes('CALL>')) {
                                displayText = displayText.split('CALL>')[0];
                            }
                            if (displayText.includes('<tool_call>')) {
                                displayText = displayText.split('<tool_call>')[0];
                            }
                            contentDiv.innerHTML = DOMPurify.sanitize(marked.parse(displayText));
                            chatHistory.scrollTop = chatHistory.scrollHeight;
                        } else if (data.type === 'error') {
                            if (loadingDiv.parentNode) loadingDiv.remove();
                            contentDiv.innerHTML += `<p style="color: #ef4444; margin-top: 10px;">${data.content}</p>`;
                        }
                    } catch (e) {
                         // silently ignore
                    }
                }
            }
        }
        
        // Finalize saving to history when complete
        if (fullText) {
            chat.messages.push({ role: 'assistant', content: fullText });
            saveChats();
        }
    } catch (err) {
        if (err.name === 'AbortError') {
            console.log('Generation stopped by user');
        } else {
            if (loadingDiv.parentNode) loadingDiv.remove();
            contentDiv.textContent = 'Oops! Connection failed. Is the server running?';
        }
    } finally {
        if (loadingDiv.parentNode) loadingDiv.remove();
        document.getElementById('send-btn').innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg>`;
        currentAbortController = null;
    }
});

function appendMessage(text, role) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${role}`;
    const contentDiv = document.createElement('div');
    contentDiv.className = 'msg-content';
    contentDiv.textContent = text;
    msgDiv.appendChild(contentDiv);
    chatHistory.appendChild(msgDiv);
    chatHistory.scrollTop = chatHistory.scrollHeight;
}
