#====================================================================================================
# START - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================

# THIS SECTION CONTAINS CRITICAL TESTING INSTRUCTIONS FOR BOTH AGENTS
# BOTH MAIN_AGENT AND TESTING_AGENT MUST PRESERVE THIS ENTIRE BLOCK

# Communication Protocol:
# If the `testing_agent` is available, main agent should delegate all testing tasks to it.
#
# You have access to a file called `test_result.md`. This file contains the complete testing state
# and history, and is the primary means of communication between main and the testing agent.
#
# Main and testing agents must follow this exact format to maintain testing data.
# The testing data must be entered in yaml format Below is the data structure:
#
## user_problem_statement: {problem_statement}
## backend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.py"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## frontend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.js"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## metadata:
##   created_by: "main_agent"
##   version: "1.0"
##   test_sequence: 0
##   run_ui: false
##
## test_plan:
##   current_focus:
##     - "Task name 1"
##     - "Task name 2"
##   stuck_tasks:
##     - "Task name with persistent issues"
##   test_all: false
##   test_priority: "high_first"  # or "sequential" or "stuck_first"
##
## agent_communication:
##     -agent: "main"  # or "testing" or "user"
##     -message: "Communication message between agents"

# Protocol Guidelines for Main agent
#
# 1. Update Test Result File Before Testing:
#    - Main agent must always update the `test_result.md` file before calling the testing agent
#    - Add implementation details to the status_history
#    - Set `needs_retesting` to true for tasks that need testing
#    - Update the `test_plan` section to guide testing priorities
#    - Add a message to `agent_communication` explaining what you've done
#
# 2. Incorporate User Feedback:
#    - When a user provides feedback that something is or isn't working, add this information to the relevant task's status_history
#    - Update the working status based on user feedback
#    - If a user reports an issue with a task that was marked as working, increment the stuck_count
#    - Whenever user reports issue in the app, if we have testing agent and task_result.md file so find the appropriate task for that and append in status_history of that task to contain the user concern and problem as well
#
# 3. Track Stuck Tasks:
#    - Monitor which tasks have high stuck_count values or where you are fixing same issue again and again, analyze that when you read task_result.md
#    - For persistent issues, use websearch tool to find solutions
#    - Pay special attention to tasks in the stuck_tasks list
#    - When you fix an issue with a stuck task, don't reset the stuck_count until the testing agent confirms it's working
#
# 4. Provide Context to Testing Agent:
#    - When calling the testing agent, provide clear instructions about:
#      - Which tasks need testing (reference the test_plan)
#      - Any authentication details or configuration needed
#      - Specific test scenarios to focus on
#      - Any known issues or edge cases to verify
#
# 5. Call the testing agent with specific instructions referring to test_result.md
#
# IMPORTANT: Main agent must ALWAYS update test_result.md BEFORE calling the testing agent, as it relies on this file to understand what to test next.

#====================================================================================================
# END - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================



#====================================================================================================
# Testing Data - Main Agent and testing sub agent both should log testing data below this section
#====================================================================================================
## Iteration 2 — Virtual Try-On (Lucy 2.1 / Decart) — main agent notes
- New backend: /app/backend/tryon_provider.py (DecartLucyProvider + DemoTryOnProvider), /app/backend/tryon_routes.py mounted at /api/tryon
  - GET /api/tryon/config, POST /api/tryon (multipart: video, garment, preference, garment_slot), GET /api/tryon/{id}, POST /api/tryon/{id}/save, GET /api/tryon/looks, GET /api/tryon/{id}/video?t=, GET /api/tryon/{id}/garment?t= (token-signed streams w/ Range)
  - DECART_API_KEY empty in backend/.env → DEMO MODE (returns wearer's original clip, labelled). Invalid key → ProviderError → demo fallback with fallback_reason.
- New frontend: /app/frontend/src/components/virtual-tryon.tsx rendered at bottom of Fashion tab (testIDs: virtual-tryon-section, tryon-video-pick, tryon-garment-pick, tryon-preference-input, tryon-generate-button, tryon-loading, tryon-result, tryon-try-another, tryon-save-look ...)
- Test assets: /tmp/sample_tryon.mp4 (5s, 500KB), /tmp/garment.png
- Main agent verified via playwright: upload → generation → result → save → try another all pass on web.

## Phase 1 — Production Lucy 2.1 / Decart AI Integration — Updates
- Updated `backend/tryon_provider.py`:
  - `DecartLucyProvider` enhanced with transient retry handling (with exponential backoff on connection errors, rate limits 429, and 5xx server errors).
  - Robust status mapping (`completed`, `succeeded`, `failed`, `error`, `cancelled`, `queued`, `pending`, `processing`) with progress normalization.
  - Safe error extraction avoiding leakage of internal secrets, API keys, or raw stack traces.
  - Configurable settings via environment variables (`DECART_BASE_URL`, `DECART_LUCY_MODEL`, `DECART_RESOLUTION`, `DECART_ENHANCE_PROMPT`, `DECART_TIMEOUT_SECONDS`, `DECART_MAX_RETRIES`, `DECART_RETRY_BACKOFF_SECONDS`, `DEMO_DURATION_SECONDS`).
- Updated `backend/tryon_routes.py`:
  - Configurable polling intervals (`DECART_POLL_INTERVAL_SECONDS`, `DEMO_POLL_INTERVAL_SECONDS`, `DECART_POLL_TIMEOUT_SECONDS`).
  - Consecutive error backoff in `run_generation` to tolerate transient poll dropouts before failing.
  - Safe error message propagation to the job record.
- Updated `backend/tests/test_tryon.py`:
  - 14 automated unit tests for provider submission, auth rejection, 429 rate limiting retries, status parsing, content streaming, network disconnect recovery, and prompt building (all passing).

## Phase 2 — Google Gemini AI Integration — Updates
- Replaced legacy `emergentintegrations` dependency with the official Google GenAI Python SDK (`google-genai>=2.0.0`).
- Created `backend/gemini_service.py`:
  - `GeminiService` class using `google.genai.Client` and async `client.aio.models.generate_content`.
  - Configurable via `GEMINI_MODEL` (default: `gemini-2.5-flash`), `GEMINI_TIMEOUT_SECONDS` (default: 30.0s), and `GEMINI_MAX_RETRIES` (default: 2).
  - Multimodal vision decoding (`decode_image_base64`, `detect_image_mime`) supporting Data URIs and raw base64 (PNG/JPEG/WebP) via `types.Part.from_bytes`.
  - Robust structured JSON parsing (`extract_json`) supporting markdown code blocks, embedded raw JSON, and array coercion.
  - Transient retry loop with backoff for rate limits (HTTP 429 / resource exhausted) and timeouts.
  - Strict server-side security: `GEMINI_API_KEY` is never exposed, logged, or serialized.
- Updated `backend/server.py`:
  - Removed `LLM_KEY` / `emergentintegrations` from `server.py`.
  - Replaced `run_ai()` with direct delegation to `gemini_service.run_gemini()`.
  - Connected endpoints `/api/appearance/analyze` (multimodal vision portrait analysis), `/api/hairstyle` (personalized cut recommendations), and `/api/fashion/recommend` (contextual outfit styling).
  - Preserved exact API contracts and frontend responses, including safe sanitization (`sanitize_appearance`, `normalize_fashion`) and deterministic DEMO MODE fallback on missing keys or errors.
- Updated `backend/requirements.txt`:
  - Added `google-genai>=2.0.0` and `pytest-asyncio>=0.23.0`.
  - Removed `emergentintegrations`.
- Created `backend/tests/test_gemini.py`:
  - 31 unit tests covering: configuration detection, initialization, JSON extraction, image decoding & MIME detection, async mock generation, multimodal generation, rate limit (429) retries, timeout fallbacks, medical term sanitization, fashion normalization, endpoint routing, demo fallbacks, and security key leakage prevention (all 31 passing).
