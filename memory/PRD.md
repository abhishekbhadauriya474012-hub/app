# VYBE — Personalized for you. Powered by AI.

## Product
VYBE is a mobile-first AI personal transformation app across three areas: **Fitness**, **Face & Appearance**, and **Fashion & Personal Style**. It follows one philosophy — **AI suggests → you choose → VYBE adapts.**

## Stack
- **Frontend**: Expo Router (React Native), dark-first VYBE design system (`src/theme.ts`).
- **Backend**: FastAPI on `:8001` with routes under `/api`.
- **Database**: MongoDB (per-user isolation on `user_id`).
- **AI**: OpenAI **GPT-5.4** (text + vision) through `emergentintegrations.LlmChat.stream_message()` powered by the Emergent Universal Key. Deterministic **DEMO MODE** is used whenever the LLM is unavailable, times out, or returns non-JSON — AI endpoints never 500.

## Core flows
1. **Welcome → Sign up / Log in / Try Demo Profile · Abhishek** (JWT auth, `expo-secure-store`).
2. **Onboarding** — Name/age/gender/height/weight → Activity + Goal → Hair profile → Style chips + free-text.
3. **Home dashboard** — Goal card with live calorie target, quick access to Fitness / Face / Fashion, today's summary, personalized style CTA.
4. **Fitness AI** — Editable goal, activity and weight. Recomputes BMI (weight/(h/100)²), Mifflin-St Jeor BMR, TDEE (×activity multiplier), calories (Fat Loss −350 / Maintain / Weight Gain +300), macros (protein/carbs/fat) and water. Weight logs + a simple bar-chart progress view.
5. **Appearance AI** — Photo picker (private, base64, permission-guarded), multi-stage loading (Uploading → Analyzing → Understanding → Preparing → Ready), safe non-medical language, base skincare guidance, and the AI-suggests / You-choose / VYBE-result hairstyle personalization panel.
6. **Fashion AI** — 18 style chips, style note, 8 occasions. Generates outfit with top/bottom/shoes/accessories/colors/fit + signal grid (fit/color/proportion/style_match).
6b. **✨ Virtual Try-On (Fashion)** — Upload short video (MP4/MOV/WebM ≤ 50 MB) + garment image (JPG/PNG/WebP ≤ 10 MB) + fit preference → `✨ TRY IT ON` (disabled until both inputs) → staged loader (Uploading → Preparing → Applying → Finalizing) → result player (play/pause/replay/fullscreen) with Try Another / Change Garment / Change Preference / Save Look. Provider abstraction in `backend/tryon_provider.py`: **Lucy 2.1 / Decart** (`POST api.decart.ai/v1/jobs/lucy-2.1`, poll `GET /v1/jobs/{id}`, download `/content`, header `X-API-KEY`) when `DECART_API_KEY` is set; otherwise clearly-labelled **DEMO MODE** (runs the real pipeline and returns the wearer's original clip — never faked as a Lucy result). Prompt: "Substitute the current top with the garment in the reference image. Fit: {preference}. Style context from the wearer: {profile style_note}." Media stored in Mongo GridFS (`tryon_media`), jobs in `tryon_jobs`, streamed via short-lived signed media tokens. One garment (top) per generation; `garment_slot` (top/bottom/full) is future-ready.
7. **Profile** — Unified Personal AI Profile summary + edit + logout.
8. **Settings** — Account, Privacy, Appearance (Dark VYBE default), Notifications toggles, AI preferences toggles, Logout.

## Key API endpoints (all under /api)
- `POST /auth/register`, `POST /auth/login`, `POST /auth/demo`, `GET /me`
- `PUT /profile` (returns updated profile + recomputed fitness)
- `GET /fitness`
- `POST /weight-logs`, `GET /weight-logs`
- `POST /appearance/analyze`, `GET /appearance/latest`
- `POST /hairstyle`
- `POST /fashion/recommend`, `GET /fashion/latest`
- Virtual Try-On: `GET /tryon/config`, `POST /tryon` (multipart video+garment+preference+garment_slot, 202), `GET /tryon/{id}` (queued/processing/completed/failed), `POST /tryon/{id}/save`, `GET /tryon/looks`, `GET /tryon/{id}/video?t=`, `GET /tryon/{id}/garment?t=`

## Configuration
- `backend/.env` → `DECART_API_KEY=""` (empty = DEMO MODE). Add a key from https://platform.decart.ai → API Keys to enable real Lucy 2.1 generation. Never exposed to the frontend.

## Demo profile
Abhishek · 21 · Male · 180 cm · 72 kg · Fat Loss · Long/Thick/Straight hair · Oversized Streetwear (see `/app/memory/test_credentials.md`).

## Design tokens
Cosmic Navy `#090824`, secondary `#11102F`, card `#17153A`, primary purple `#8B5CF6`, blue `#3B82F6`, teal-green `#22C55E`. Category tint: Fitness → green, Appearance → blue, Fashion → purple.

## Safety
- Uploaded photos are private (base64 to server; not exposed publicly).
- Appearance analysis uses observation language, never diagnostic. Unsafe terms (acne/eczema/rosacea/dermatitis) are rewritten to "visible blemishes" and a "consult a qualified dermatologist" note is shown.
- All AI failures fall back to DEMO MODE with valid JSON — no HTTP 500 leaks to the UI.
