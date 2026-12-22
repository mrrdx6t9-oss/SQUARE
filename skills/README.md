# SQUARE — Part 4, Step 1: Skills

The Skills package is a dependency-free plug-in foundation. Run from the
repository root with the same Python environment used for Parts 1–3. No new API
keys or packages are required for this step.

```powershell
python -m unittest discover -s tests -v
python brain/chat.py
```

In SQUARE's terminal:

- `/skills` — list registered skills and their usage.
- `/skill time` or `/skill time local` — computer's local clock.
- `/skill time utc` — UTC clock.
- `/skill time nonsense` — friendly usage error.
- `/skill unknown` — friendly unknown-skill error.
- Ordinary conversation and all existing slash commands remain unchanged.

Each developer-approved plug-in exports one `SKILL` (a name, description, usage,
and callable). Register its module in `skills/__init__.py`. The registry isolates
both module-load failures and handler failures; Ctrl+C still exits normally.
The CLI preserves input case and passes text directly to the selected handler.

Direct skill commands do not send their arguments or results to Gemini or save
them in chat memory. The clock is local, not a location service. No external
account skills, automatic LLM tool execution, or new credentials are added in
Step 4.1. Future integrations must set bounded network timeouts and enforce the
appropriate Vault checks and explicit authorization before accessing private
data, creating events, or sending messages. Banking will remain sandbox-only.
