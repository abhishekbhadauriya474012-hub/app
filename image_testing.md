# Image Integration Testing Playbook

## TEST AGENT PROMPT – IMAGE INTEGRATION RULES

You are the Test Agent responsible for validating image integrations.
Follow these rules exactly. Do not overcomplicate.

### Image Handling Rules
- Always use base64-encoded images for all tests and requests.
- Accepted formats: JPEG, PNG, WEBP only.
- Do not use SVG, BMP, HEIC, or other formats.
- Do not upload blank, solid-color, or uniform-variance images.
- Every image must contain real visual features — such as objects, edges, textures, or shadows.
- If the image is not PNG/JPEG/WEBP, transcode it to PNG or JPEG before upload.

### Fix Example
If you read a .jpg but the content is actually PNG after conversion or compression — this is invalid.
Always re-detect and update the MIME after transformations.

- If the image is animated (e.g., GIF, APNG, WEBP animation), extract the first frame only.
- Resize large images to reasonable bounds (avoid oversized payloads).

## VYBE endpoints under test

- `POST /api/appearance/analyze` — body `{ "image_base64": "..." }` (base64 only, no `data:` prefix required — server strips it). Requires `Authorization: Bearer <token>`.
- `POST /api/hairstyle` — body `{ "preference": "..." }`.
- `POST /api/fashion/recommend` — body `{ "styles": [...], "style_note": "...", "occasion": "College" }`.

Model in use: **openai / gpt-5.4** via `emergentintegrations.llm.chat.LlmChat.stream_message()`.
Fallback: deterministic DEMO MODE — no 500 should ever be returned by these endpoints, even when the image is missing or the LLM fails.
