# ZeroKDP — Windows publishing studio (preview)

A local-first paperback production, evidence ranking, review queue and royalty analytics application.

## Run from source

Install Python 3.12, then:

    python -m pip install -r requirements.txt
    python app.py

Tests: python -m unittest discover -s tests -v. The Windows Check workflow builds a portable executable after tests pass. Download the artifact from the successful Actions run.

## Workflow

1. Research / Winner: import CSV with url,niche,bsr,reviews,observed,price,currency. Use original Amazon URLs. Score is a heuristic, not actual demand; compare only comparable categories and marketplaces. No live search or scraping.
2. Book Studio: choose type, printable ASCII title/author/niche, trim, count, input content, disclosure and output. Optional OpenAI-compatible chat endpoint suggests text/word banks/prompts; key stays in memory. Review all suggestions. Coloring books require distinct supplied PNG/JPEG images of adequate resolution.
3. Generate and queue: word searches, unique-solution Sudoku, mazes with answers, guided journals, logbooks, single-sided coloring pages, full-wrap template covers and listing JSON. Puzzle batch mode supports up to ten volumes. Only black ink/white paper, no-bleed interior, 6 x 9 or 8.5 x 11, even 24–150 pages.
4. Publishing Queue: inspect files, verify rights, quality, AI disclosures, low-content status, ISBN and categories. Approve exact package; copy listing, open KDP, manually upload PDFs, approve preview and submit. Record submission only once confirmed. No browser form automation, CAPTCHA bypass, account-wide quota sync or login storage.
5. Royalty Analytics: normalize KDP reports to date,title,marketplace,currency,units,royalties,expenses in CSV/XLSX. Import replaces the previous snapshot. Groups by currency/title/marketplace/month; never adds unlike currencies. Price calculator accepts current marketplace rate and printing cost. No automatic account sync.

Data is stored in LocalAppData/ZeroKDP on Windows. No telemetry or KDP credentials. Original inputs and outputs remain local unless the user opts into an AI API.

## Scope and limitations

This is an integrated preview across the five proposed stages, not a production-certified V5 release. Live niche sourcing, integrated image generation, richer covers, direct report mapping, official publishing integration and account-wide quota synchronization remain future work. Checks verify dimensions/page counts/hashes and selected puzzle properties, not visual quality or Amazon acceptance. Independently inspect files and use KDP Print Previewer. Never submit repetitive or infringing books.

Official references:
- https://kdp.amazon.com/en_US/help/topic/G201857950
- https://kdp.amazon.com/en_US/help/topic/G201953020
- https://kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6
- https://kdp.amazon.com/en_US/help/topic/G200672390
- https://kdp.amazon.com/en_US/help/topic/G202172740
- https://kdp.amazon.com/en_US/help/topic/G201834330
- https://kdp.amazon.com/en_US/help/topic/GVTTXHKHVPAPBEDQ
