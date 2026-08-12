# Vision of the cosmic form

A modern, professional AI chat application with intelligent model routing. Built with FastAPI and vanilla JavaScript, featuring automatic provider selection based on query complexity, voice input, real-time cost tracking, and seamless API key management.

## Features

- 🤖 **Intelligent Model Routing** - Automatically selects optimal AI provider (Groq, Gemini) based on query complexity
- 🎨 **Professional UI** - Modern gradient effects, smooth animations, and clean design
- 🎯 **Mode Selection** - Auto/Simple/Complex modes for controlling model tier selection
- 🎤 **Voice Input** - Speech-to-text using Web Speech API
- � **Cost Tracking** - Real-time token usage and cost estimation
- ⚡ **Response Caching** - Cache responses to save on API calls
- 🔑 **Auto Config Reload** - File watching for seamless .env changes without restart
- 📌 **Conversation Management** - Pin important chats, delete conversations
- 📋 **Code Copying** - One-click copy for code snippets with syntax highlighting
- 📱 **Mobile Responsive** - Works beautifully on all devices

## Tech Stack

- **Backend**: Python, FastAPI, OpenAI SDK, Watchdog, Server-Sent Events
- **Frontend**: Vanilla JavaScript, HTML/CSS, Marked.js, Highlight.js, Web Speech API
- **Providers**: Groq, Gemini (OpenAI-compatible endpoints)

## Prerequisites

- Python 3.8 or higher
- A modern web browser (Chrome, Firefox, Safari, Edge)

## Installation

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd switchboard
   ```

2. **Install Python dependencies**
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

## Configuration

### API Keys

You need API keys for at least one provider. Configure them in `backend/.env`:

**Groq (Recommended - Best Free Tier)**
- Get your free key at: https://console.groq.com/keys
- High free tier limits, very fast Llama models

**Gemini**
- Get your free key at: https://aistudio.google.com/apikey
- Limited to 20 requests/day on free tier

### Setting API Keys

1. Navigate to `backend/`
2. Create or edit `.env` file:
   ```env
   GROQ_API_KEY=your_groq_key_here
   GEMINI_API_KEY=your_gemini_key_here
   ```

## Running the Application

### Start the Backend

```bash
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

The backend will start on `http://localhost:8000`

### Access the Frontend

Open your web browser and navigate to:
```
http://localhost:8000
```

## Usage

1. **Select Provider** - Choose Groq or Gemini from the dropdown
2. **Select Mode** - Auto (automatic), Simple (fast model), or Complex (large model)
3. **Type or Speak** - Enter your message or use voice input
4. **Send** - Press Enter or click the send button
5. **View Response** - See model info, token usage, and estimated cost
6. **Manage Conversations** - Pin important chats, delete old ones

## Project Structure

```
switchboard/
├── backend/
│   ├── main.py           # FastAPI backend server
│   ├── config.py         # Provider and model configuration
│   ├── .env              # API keys (create this file)
│   ├── .env.example      # Example .env file
│   └── requirements.txt  # Python dependencies
└── frontend/
    ├── index.html        # Main HTML file
    ├── app.js            # Frontend JavaScript
    └── style.css         # Styling
```

## Mode Explanation

- **Auto** - Automatically selects the best model based on query complexity analysis
- **Simple** - Uses the fastest model (llama-3.1-8b-instant for Groq, gemini-3.5-flash for Gemini)
- **Complex** - Uses the largest model (openai/gpt-oss-120b for Groq, gemini-3.5-flash for Gemini)

## Troubleshooting

### Backend won't start
- Ensure Python 3.8+ is installed
- Install dependencies: `pip install -r requirements.txt`
- Verify port 8000 is not in use

### API key errors
- Verify your API keys are correct in `.env`
- Check provider quota and limits
- Try a different provider

### Voice input not working
- Use Chrome or Edge (best Web Speech API support)
- Check microphone permissions in browser settings

### Changes not applying
- Restart backend after installing watchdog for first time
- Hard refresh browser (Ctrl+F5) to clear cache

## License

This project is open source and available for personal and commercial use.
