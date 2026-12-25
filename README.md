# Incident copilot (week 1)

An AI agent that diagnoses incidents in a simulated shop (API, payments, database, cache) and proposes a fix. It never executes anything.

**Status:** week 1. Single-agent baseline and 14 scenarios. Human approval and multi-agent flow are planned.

    pip install -r requirements.txt
    export GROQ_API_KEY=...        # PowerShell: $env:GROQ_API_KEY="..."
    # optional: MODEL, default groq:openai/gpt-oss-120b
    python -m pytest
    python evaluate.py

## Results
Not measured yet.
