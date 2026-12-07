# ZeroKDP — Windows publishing studio (preview)

A local-first paperback production, evidence ranking, review queue and royalty analytics application.

## Run from source

Install Python 3.12, then:

    python -m pip install -r requirements.txt
    python app.py

Tests: python -m unittest discover -s tests -v. The Windows Check workflow builds a portable executable after tests pass. Download the artifact from the successful Actions run.

## Workflow

1. Research / Winner: import CSV with url,niche,bsr,reviews,observed,price,currency. Use original Amazon URLs. Score is a heuristic, not actual demand; compare only comparable categories and marketplaces. No live search or scraping.
2. Book Studio: choose type, printable ASCII title/author/niche, trim, count, input content, disclosure and output. Optional OpenAI-compatible chat endpoint suggests text/word banks/prompts; key stays in memory. Review all suggestions. Coloring books accept distinct supplied PNG/JPEG images of adequate resolution, or can generate local artwork using an already-running ComfyUI server and a trusted API-format workflow.
3. Generate and queue: word searches, unique-solution Sudoku, mazes with answers, guided journals, logbooks, single-sided coloring pages, full-wrap template covers and listing JSON. Puzzle batch mode supports up to ten volumes. Full Automation imports a reproducible JSON plan of 1–20 independently prepared books, preflights them, generates packages and queues them for review. Existing titles are skipped and the run stops at the first error. Only black ink/white paper, no-bleed interior, 6 x 9 or 8.5 x 11, even 24–150 pages.
4. Publishing Queue: inspect files, verify rights, quality, AI disclosures, low-content status, ISBN and categories. Approve exact package; copy listing, open KDP, manually upload PDFs, approve preview and submit. Record submission only once confirmed. Copy fields individually to KDP. Record draft creation and submission separately; the local quota display uses the current two-per-format weekly limits with Sunday UTC reset. No browser form automation, CAPTCHA bypass, account-wide quota sync or login storage.
5. Royalty Analytics: import a supported prior-month KDP Paperback Royalty XLSX worksheet directly, or normalize reports to date,title,marketplace,currency,units,royalties,expenses in CSV/XLSX. Direct KDP import has no expense data, so net excludes expenses. Import replaces the previous snapshot. Groups by currency/title/marketplace/month; never adds unlike currencies. Price calculator accepts current marketplace rate and printing cost. No automatic account sync.

Data is stored in LocalAppData/ZeroKDP on Windows. No telemetry or KDP credentials. Original inputs and outputs remain local unless the user opts into an AI API.

## Optional local image generation

1. Start ComfyUI on your own Windows machine (loopback server, normally http://127.0.0.1:8188).
2. Build and test a trusted workflow using your installed model. Export in API format. In the JSON set the positive prompt input to the exact string "{{PROMPT}}" and the seed input to the exact string "{{SEED}}". Use a SaveImage node producing exactly one image. Note its node ID. The workflow must output sufficient native resolution to achieve 300 DPI at the chosen print placement. ZeroKDP does not install models or upscale images.
3. In Book Studio choose Coloring book, specify 11–74 pages, and enter one distinct prompt per line. Click Generate local artwork; select the workflow, loopback URL and SaveImage node. Inspect generated images before production. AI images disclosure is set to yes.
4. If a request fails or times out, inspect the local ComfyUI queue. Partial images remain under the artwork folder and are not blindly retried.

ComfyUI API example: https://github.com/Comfy-Org/ComfyUI/blob/master/script_examples/websockets_api_example.py

## Scope and limitations

This is an integrated preview across the five proposed stages, not a production-certified V5 release. Live niche sourcing, richer covers, automatic model installation, other report layouts, official publishing integration and account-wide quota synchronization remain future work. ComfyUI is tested against a mock local endpoint, not on the user's GPU. Checks verify dimensions/page counts/hashes and selected puzzle properties, not visual quality or Amazon acceptance. Independently inspect files and use KDP Print Previewer. Never submit repetitive or infringing books.

Official references:
- https://kdp.amazon.com/en_US/help/topic/G201857950
- https://kdp.amazon.com/en_US/help/topic/G201953020
- https://kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6
- https://kdp.amazon.com/en_US/help/topic/G200672390
- https://kdp.amazon.com/en_US/help/topic/G202172740
- https://kdp.amazon.com/en_US/help/topic/G201834330
- https://kdp.amazon.com/en_US/help/topic/GVTTXHKHVPAPBEDQ
