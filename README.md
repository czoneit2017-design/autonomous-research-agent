# Autonomous Research Agent - API Only

This version uses OpenAI API only.

## Features
- API status indicator at the top of the page
- API key test button in the sidebar
- web search
- PDF reading
- evidence collection
- reflection
- structured report generation
- report saving as TXT and MD

## Setup

1. Install requirements:
```bash
pip install -r requirements.txt
```

2. Edit `.env`:
```env
OPENAI_API_KEY=your_real_key_here
OPENAI_MODEL=gpt-4o
```

3. Run:
```bash
streamlit run app.py
```
