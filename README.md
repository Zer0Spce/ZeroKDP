# ZeroKDP V5 — paperback production studio (release candidate)

Windows-first, local-first research, book production, publishing assistance and royalty analytics. Build verification is provided by the Windows Check workflow; the application does not claim Amazon acceptance, live KDP integration or guaranteed revenue.

## Install and run

Open the successful Windows Check run in GitHub Actions, download the **ZeroKDP-Windows-Portable** artifact, unzip and run ZeroKDP.exe. The portable build contains Python dependencies. It does not bundle a GPU model or ComfyUI.

From source with Python 3.12:

    python -m pip install -r requirements.txt
    python app.py
    python -m unittest discover -s tests -v

## V5 workflow

1. **Research / Winner**: import observed research CSV, or search one/all of the 11 supported Amazon marketplaces via a paid Keepa API key. The app asks before consuming tokens and stops on errors or low token balance, retaining completed marketplaces. Search results require recognized paperback binding, a positive observed rank and price, and a product update within 30 days. The date is the provider's product-update date, not necessarily the time of the rank observation. Prices are observed retail/new-offer prices, not KDP list prices. BSR scores are heuristics, not forecasts; compare only comparable categories within one marketplace. Review counts may be unknown. Export evidence as CSV; use selected references to fill the niche. No Amazon scraping, no reuse of competitor artwork or verbatim listings.
2. **Book Studio**: choose English ASCII title/author/niche, trim, count, type, output and disclosure. Six generators: word search, Sudoku, maze activity, guided journal, logbook and coloring book. Puzzle engines validate answers and generate distinct grids within a book. Use optional OpenAI-compatible AI text suggestions; review output for rights, accuracy and originality. Choose one of five cover themes, use original vector motifs or select your own print-resolution cover image. The cover art and interior illustrations must meet 300 DPI at their placed sizes. Automatic listing description and up to seven keywords; custom keywords supported in JSON plans. Paperback only: black ink/white paper, no interior bleed, 6 x 9 or 8.5 x 11 trim, even 24–150 pages.
3. **Full Automation**: create a reviewable AI plan for 1–10 distinct niches (except coloring books), or load a versioned JSON plan of 1–20 independently prepared books, including coloring books with supplied artwork. Review and edit the plan file before generating. The production runner creates packages, validates PDFs, and queues each book. It stops on the first error, preserves successful outputs and skips existing title conflicts. Puzzle-only quick batch supports up to ten volumes. No automated approval or submission.
4. **Publishing Queue**: verify PDFs, rights, quality, low-content status, AI disclosure, ISBN and categories. Approve the exact package; hash changes invalidate approval. Guided KDP assistant copies individual fields, upload paths and print settings and opens the official Bookshelf. Upload and approve Amazon Print Previewer manually, set price, verify royalty and submit yourself. Record draft creation and confirmed submission locally; the quota counter is an advisory local record, not account-wide synchronization. No browser scripts, automated login, bypassing CAPTCHA, terms acceptance or automatic publishing.
5. **Royalty Analytics**: import supported prior-month Paperback Royalty XLSX worksheets or normalized complete monthly CSV/XLSX reports (date,title,marketplace,currency,units,royalties,expenses). Confirm before replacing all rows in months included in the import. Other months remain intact. Filter by month; group by currency, title, marketplace or month; export CSV; chart up to 18 monthly periods per currency. Direct KDP imports contain no expenses; recorded net is not necessarily actual profit. Use the price calculator and hypothetical break-even planner with current KDP rates and costs. No automatic account sync.

## Local AI setup

- Start ComfyUI on your own machine, normally http://127.0.0.1:8188. Book Studio > Local AI setup links to official Windows installers and checks the running server's device information.
- Optionally download a public Hugging Face .safetensors model from a publisher /resolve/ HTTPS URL into an appropriate existing ComfyUI models subfolder. You must verify the publisher's license, SHA-256 and hardware/workflow compatibility. Downloads are checked against declared size and SHA-256, with a bounded header check and no overwrite of conflicting files. No scripts, custom nodes or pickle weights are installed. Installation requires a filesystem that supports hard links (e.g. NTFS); model files are not bundled.
- In ComfyUI, test a trusted API-format workflow with the desired model. Export it and replace the positive prompt input with the exact string "{{PROMPT}}" and the seed input with "{{SEED}}". Use one SaveImage node emitting one image per request. Note its node ID. Configure output resolution for the desired 300 DPI print placement.
- In Book Studio choose Coloring book, enter one distinct artwork prompt per page (11–74), click Generate local artwork, select the workflow and node, and review every image. AI images disclosure is set to yes. If generation fails, inspect the local queue; partial outputs remain in the artwork folder. No automatic upscaling or blind retries.

## Data and verification

Data lives in LocalAppData/ZeroKDP on Windows (override with ZEROKDP_HOME). No KDP credentials or telemetry. API credentials are kept in memory, not stored in the catalog. Network requests occur only through explicit provider actions. Treat all generated text and artwork as unreviewed content.

Validation covers file hashes, page count and dimensions, embedded fonts, page boxes, rotation, annotations, metadata and selected puzzle properties. It does not replace visual inspection, Amazon Print Previewer or proof copies. The workflow runs regression tests and launches the packaged executable to produce a test PDF before uploading the artifact.

## Known boundaries / release candidate

Live Keepa calls require a real subscriber key; AI text requests require a configured provider; real ComfyUI/model compatibility needs testing on the intended GPU. CI uses fixtures/mocks for these services. This version supports paperbacks only, not Kindle eBooks or hardcovers. No officially documented KDP account publishing/reporting API was verified; Amazon uploads, final submission and report downloads remain manual. Review required before every publication. No promise of flawless output or KDP acceptance.

References:
- https://keepa.com/api-docs/product-search.html
- https://keepa.com/api-docs/statistics-object.html
- https://kdp.amazon.com/en_US/help/topic/G201857950
- https://kdp.amazon.com/en_US/help/topic/G201953020
- https://kdp.amazon.com/en_US/help/topic/G200672390
- https://kdp.amazon.com/en_US/help/topic/G200641190
- https://kdp.amazon.com/en_US/help/topic/G73MVSZ5P69VVCN6
- https://kdp.amazon.com/en_US/help/topic/G201834330
- https://www.comfy.org/download
- https://github.com/Comfy-Org/ComfyUI/blob/master/script_examples/websockets_api_example.py
