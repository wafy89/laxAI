# Agentic Mode — Removed Code Backup

## What This Is
Agentic chat mode (LangChain-based tool-calling agent) was removed from the project because it was disabled/deprecated. This backup preserves the removed source files.

## How to Recover
1. Copy files back to their original locations:
   - `ai_engine/agent/` → `ai_engine/agent/`
   - `ai_engine/prompts/agent_prompts/` → `ai_engine/prompts/agent_prompts/`
   - `ai_engine/services/agentic_ai_service.py` → `ai_engine/services/agentic_ai_service.py`
2. Restore the commented-out route in `backend/api/v1/routes_chat.py`
3. Restore frontend mode code in `Chat.tsx` and `ChatInput.tsx`
4. Restore `sendAgenticChatMessage` in `frontend/src/api/chat.ts`

## Git Tag
Run `git checkout agentic-code-backup` to return to the commit before removal.
