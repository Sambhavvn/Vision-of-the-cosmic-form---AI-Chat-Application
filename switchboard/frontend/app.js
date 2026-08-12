const state = {
  conversations: JSON.parse(localStorage.getItem('sb_conversations') || '{}'),
  currentId: null,
  providerStatus: {},
  provider: 'auto',
  pinned: JSON.parse(localStorage.getItem('sb_pinned') || '[]'),
};

const chatWindow = document.getElementById('chatWindow');
const emptyState = document.getElementById('emptyState');
const composerForm = document.getElementById('composerForm');
const messageInput = document.getElementById('messageInput');
const sendBtn = document.getElementById('sendBtn');
const voiceBtn = document.getElementById('voiceBtn');
const conversationList = document.getElementById('conversationList');
const providerStatusEl = document.getElementById('providerStatus');
const providerSelect = document.getElementById('providerSelect');
const newChatBtn = document.getElementById('newChatBtn');
const statusIndicator = document.getElementById('statusIndicator');
const statusDot = statusIndicator.querySelector('.status-dot');
const statusText = statusIndicator.querySelector('.status-text');
const modeSelector = document.getElementById('modeSelector');

marked.setOptions({ breaks: true });

function uid() {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
}

function saveConversations() {
  localStorage.setItem('sb_conversations', JSON.stringify(state.conversations));
  localStorage.setItem('sb_pinned', JSON.stringify(state.pinned));
}

function currentConvo() {
  return state.conversations[state.currentId] || null;
}

function newChat() {
  const id = uid();
  state.conversations[id] = { id, title: 'New chat', messages: [], createdAt: Date.now() };
  state.currentId = id;
  saveConversations();
  renderConversationList();
  renderMessages();
  messageInput.focus();
  messageInput.value = '';
  messageInput.style.height = 'auto';
}

function renderConversationList() {
  conversationList.innerHTML = '';
  const list = Object.values(state.conversations).sort((a, b) => b.createdAt - a.createdAt);
  
  const pinned = list.filter(c => state.pinned.includes(c.id));
  const unpinned = list.filter(c => !state.pinned.includes(c.id));
  
  [...pinned, ...unpinned].forEach(c => {
    const el = document.createElement('div');
    el.className = 'conversation-item' + (c.id === state.currentId ? ' active' : '') + (state.pinned.includes(c.id) ? ' pinned' : '');
    
    const leftSection = document.createElement('div');
    leftSection.style.display = 'flex';
    leftSection.style.alignItems = 'center';
    leftSection.style.gap = '8px';
    leftSection.style.flex = '1';
    leftSection.style.minWidth = '0';
    
    const pinBtn = document.createElement('button');
    pinBtn.className = 'pin-btn';
    pinBtn.innerHTML = state.pinned.includes(c.id) ? '📌' : '📍';
    pinBtn.title = state.pinned.includes(c.id) ? 'Unpin conversation' : 'Pin conversation';
    pinBtn.onclick = (e) => {
      e.stopPropagation();
      togglePin(c.id);
    };
    
    const title = document.createElement('span');
    title.className = 'title';
    title.textContent = c.title || 'New chat';
    title.title = c.title || 'New chat';
    
    leftSection.appendChild(pinBtn);
    leftSection.appendChild(title);
    
    const deleteBtn = document.createElement('button');
    deleteBtn.className = 'delete-btn';
    deleteBtn.innerHTML = '×';
    deleteBtn.title = 'Delete conversation';
    deleteBtn.onclick = (e) => {
      e.stopPropagation();
      deleteConversation(c.id);
    };
    
    el.appendChild(leftSection);
    el.appendChild(deleteBtn);
    
    el.onclick = () => {
      state.currentId = c.id;
      renderConversationList();
      renderMessages();
    };
    conversationList.appendChild(el);
  });
}

function togglePin(id) {
  if (state.pinned.includes(id)) {
    state.pinned = state.pinned.filter(x => x !== id);
  } else {
    state.pinned.push(id);
  }
  saveConversations();
  renderConversationList();
}

function deleteConversation(id) {
  if (confirm('Delete this conversation?')) {
    delete state.conversations[id];
    if (state.currentId === id) {
      state.currentId = null;
    }
    saveConversations();
    renderConversationList();
    renderMessages();
  }
}

function renderMessages() {
  chatWindow.innerHTML = '';
  const convo = currentConvo();
  
  if (!convo || convo.messages.length === 0) {
    chatWindow.appendChild(emptyState);
    emptyState.style.display = 'block';
    return;
  }
  
  emptyState.style.display = 'none';
  
  convo.messages.forEach((m) => {
    const row = document.createElement('div');
    row.className = 'message-row ' + m.role;
    
    const bubble = document.createElement('div');
    bubble.className = 'bubble';
    
    if (m.role === 'assistant') {
      if (m.content) {
        bubble.innerHTML = marked.parse(m.content || '');
        
        bubble.querySelectorAll('pre code').forEach((block) => {
          hljs.highlightElement(block);
          
          const pre = block.parentElement;
          const copyBtn = document.createElement('button');
          copyBtn.className = 'copy-btn';
          copyBtn.innerHTML = '📋';
          copyBtn.onclick = () => {
            navigator.clipboard.writeText(block.textContent);
            copyBtn.innerHTML = '✓';
            setTimeout(() => copyBtn.innerHTML = '📋', 2000);
          };
          pre.appendChild(copyBtn);
        });
      }
      
      if (m.model) {
        const badge = document.createElement('div');
        badge.className = 'model-badge';
        const dotColor = state.providerStatus[m.provider]?.color || '#888';
        badge.innerHTML = `<span class="dot" style="background:${dotColor}"></span> ${m.model}`;
        bubble.appendChild(badge);
      }
      
      if (m.error) {
        const error = document.createElement('div');
        error.className = 'error-note';
        error.textContent = m.error;
        bubble.appendChild(error);
      }
    } else {
      bubble.textContent = m.content;
    }
    
    row.appendChild(bubble);
    chatWindow.appendChild(row);
  });
  
  chatWindow.scrollTop = chatWindow.scrollHeight;
}

// Auto-resize textarea
messageInput.addEventListener('input', () => {
  messageInput.style.height = 'auto';
  messageInput.style.height = messageInput.scrollHeight + 'px';
});

// Handle Enter key to submit
messageInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    composerForm.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  }
});

// Voice input
let recognition = null;
let isRecording = false;

voiceBtn.addEventListener('click', () => {
  if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
    alert('Voice input is not supported in this browser. Please use Chrome or Edge.');
    return;
  }
  
  if (isRecording) {
    stopRecording();
  } else {
    startRecording();
  }
});

function startRecording() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  recognition = new SpeechRecognition();
  recognition.continuous = false;
  recognition.interimResults = true;
  recognition.lang = 'en-US';
  
  recognition.onstart = () => {
    isRecording = true;
    voiceBtn.classList.add('recording');
    messageInput.placeholder = 'Listening...';
  };
  
  recognition.onresult = (event) => {
    const transcript = Array.from(event.results)
      .map(result => result[0].transcript)
      .join('');
    messageInput.value = transcript;
    messageInput.style.height = 'auto';
    messageInput.style.height = messageInput.scrollHeight + 'px';
  };
  
  recognition.onerror = (event) => {
    console.error('Speech recognition error:', event.error);
    stopRecording();
    alert('Voice input error: ' + event.error);
  };
  
  recognition.onend = () => {
    stopRecording();
  };
  
  recognition.start();
}

function stopRecording() {
  if (recognition) {
    recognition.stop();
    recognition = null;
  }
  isRecording = false;
  voiceBtn.classList.remove('recording');
  messageInput.placeholder = 'Message Vision of the cosmic form…';
}

// Submit message
composerForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  const content = messageInput.value.trim();
  if (!content) return;
  
  const convo = currentConvo();
  if (!convo) return;
  
  // Clear any previous error states
  const existingErrors = document.querySelectorAll('.error-note');
  existingErrors.forEach(el => el.remove());
  
  convo.messages.push({ role: 'user', content });
  renderMessages();
  messageInput.value = '';
  messageInput.style.height = 'auto';
  
  const responseBubble = document.createElement('div');
  responseBubble.className = 'message-row assistant';
  const bubble = document.createElement('div');
  bubble.className = 'bubble typing-cursor';
  responseBubble.appendChild(bubble);
  chatWindow.appendChild(responseBubble);
  chatWindow.scrollTop = chatWindow.scrollHeight;
  
  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        messages: convo.messages.slice(0, -1).map((m) => ({ role: m.role, content: m.content })),
        provider: state.provider,
        mode: state.mode,
      }),
    });
    
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let assistantContent = '';
    let lastModel = '';
    let lastProvider = '';
    let error = null;
    
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      
      const chunk = decoder.decode(value);
      const lines = chunk.split('\n');
      
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data === '[DONE]') continue;
          
          try {
            const parsed = JSON.parse(data);
            if (parsed.type === 'token') {
              assistantContent += parsed.content;
              bubble.innerHTML = marked.parse(assistantContent);
              bubble.querySelectorAll('pre code').forEach((block) => {
                hljs.highlightElement(block);
                const pre = block.parentElement;
                const copyBtn = document.createElement('button');
                copyBtn.className = 'copy-btn';
                copyBtn.innerHTML = '📋';
                copyBtn.onclick = () => {
                  navigator.clipboard.writeText(block.textContent);
                  copyBtn.innerHTML = '✓';
                  setTimeout(() => copyBtn.innerHTML = '📋', 2000);
                };
                pre.appendChild(copyBtn);
              });
              chatWindow.scrollTop = chatWindow.scrollHeight;
            } else if (parsed.type === 'meta') {
              lastModel = parsed.model;
              lastProvider = parsed.provider;
            } else if (parsed.type === 'error') {
              error = parsed.message;
            }
          } catch (e) {
            // Skip invalid JSON
          }
        }
      }
    }
    
    bubble.classList.remove('typing-cursor');
    
    if (lastModel) {
      const badge = document.createElement('div');
      badge.className = 'model-badge';
      const dotColor = state.providerStatus[lastProvider]?.color || '#888';
      badge.innerHTML = `<span class="dot" style="background:${dotColor}"></span> ${lastModel}`;
      bubble.appendChild(badge);
    }
    
    if (error) {
      const errorDiv = document.createElement('div');
      errorDiv.className = 'error-note';
      errorDiv.textContent = error;
      bubble.appendChild(errorDiv);
    }
    
    convo.messages.push({ role: 'assistant', content: assistantContent, model: lastModel, provider: lastProvider, error });
    
    if (convo.messages.length === 2 && !convo.title || convo.title === 'New chat') {
      convo.title = content.slice(0, 30) + (content.length > 30 ? '...' : '');
    }
    
    saveConversations();
    renderConversationList();
    
  } catch (err) {
    bubble.classList.remove('typing-cursor');
    bubble.textContent = 'Connection error: ' + err.message;
    convo.messages.push({ role: 'assistant', content: '', error: err.message });
    saveConversations();
  }
});

// Sidebar toggle for mobile
const sidebar = document.querySelector('.sidebar');
const sidebarOverlay = document.getElementById('sidebarOverlay');
const mobileMenuToggle = document.getElementById('mobileMenuToggle');

mobileMenuToggle.addEventListener('click', () => {
  sidebar.classList.add('mobile-open');
  sidebarOverlay.classList.add('active');
});

sidebarOverlay.addEventListener('click', () => {
  sidebar.classList.remove('mobile-open');
  sidebarOverlay.classList.remove('active');
});

// Provider selector
providerSelect.addEventListener('change', (e) => {
  state.provider = e.target.value;
});

// Mode selector
modeSelector.addEventListener('click', (e) => {
  if (e.target.classList.contains('mode-btn')) {
    document.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
    e.target.classList.add('active');
    state.mode = e.target.dataset.mode;
  }
});

// New chat button
newChatBtn.addEventListener('click', newChat);

// ---- helpers ----

async function loadStatus() {
  statusDot.style.background = 'var(--warning)';
  statusText.textContent = 'Connecting...';
  
  try {
    const res = await fetch('/api/status');
    const data = await res.json();
    state.providerStatus = data.providers;
    
    providerSelect.innerHTML = '<option value="auto">Auto-route</option>';
    Object.entries(data.providers).forEach(([key, cfg]) => {
      if (cfg.enabled) {
        const opt = document.createElement('option');
        opt.value = key;
        opt.textContent = cfg.label;
        providerSelect.appendChild(opt);
      }
    });
    
    // Show which providers are active with labels
    const activeProviders = Object.entries(data.providers).filter(([_, cfg]) => cfg.enabled);
    if (activeProviders.length > 0) {
      providerStatusEl.innerHTML = activeProviders.map(([k, v]) => {
        const color = v.color || '#000';
        const name = v.label || k;
        return `<span class="provider-dot" style="background:${color}" title="${name}"></span>`;
      }).join('');
      statusDot.style.background = 'var(--good)';
      statusText.textContent = 'Ready';
    } else {
      providerStatusEl.innerHTML = '<span style="color: var(--text-faint); font-size: 12px;">No API keys configured</span>';
      statusDot.style.background = 'var(--warning)';
      statusText.textContent = 'No Keys';
    }
  } catch (e) {
    console.error('Failed to load status:', e);
    statusDot.style.background = 'var(--danger)';
    statusText.textContent = 'Error';
  }
}

// ---- init ----
loadStatus();
const existing = Object.values(state.conversations).sort((a, b) => b.createdAt - a.createdAt);
if (existing.length === 0) {
  newChat();
} else {
  state.currentId = existing[0].id;
  renderConversationList();
  renderMessages();
}
