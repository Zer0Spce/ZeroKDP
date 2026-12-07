# ZeroKDP V5 — One-click paperback production

## Quick start

1. Download the **ZeroKDP-Windows-Portable** artifact from a successful Windows Check run, unzip and launch ZeroKDP.exe.
2. Open **Idea Generator**. On first use, click **Open ChatGPT / Sign in**, sign in manually in ZeroKDP's dedicated Edge window, leave that window open. The same dedicated browser session is reused. If upgrading from RC3 with its old non-debug sign-in window still running, close only that window once before reopening ChatGPT from ZeroKDP. Leave Theme blank for mixed ideas, or choose a theme and type, and click **Generate Ideas**. ChatGPT is the default provider; no API key is required.
3. Select an idea and click **Start Full Project**. Enter your pen name the first time; it is saved locally. ZeroKDP generates the book interior, cover, listing metadata and project folder, validates the package, and records it in Projects.
4. Inspect the files, review and approve, then use the KDP assistant to publish manually.

No paid research service, external marketplace data provider, or API key is required. ChatGPT and offline ideas are creative suggestions, not verified demand or sales data. ChatGPT access is subject to your account limits and the website's availability.

## Main tabs

- **Idea Generator:** ChatGPT browser-generated concepts by default; optional offline theme library or configured AI API. Persistent idea history and Allow previous ideas checkbox. Offline availability depends on theme/type; it returns fewer suggestions rather than inventing unsupported content.
- **Full Project:** one-click creation from a selected idea or your own title, niche and supported book type. Default 8.5 x 11 paperback: 30 puzzles with answers, 30 geometric coloring pages with blank reverses, or 36 journal/logbook content pages. No manual word bank or prompt entry is necessary for supported offline ideas.
- **Projects:** project history, open generated files, review approval, assisted KDP listing and submission recording. The assistant never uploads or publishes automatically.
- **Royalties:** monthly CSV/XLSX ledger, supported KDP paperback report imports, filters, currency-specific trends, export, royalty and break-even calculators. No live KDP account synchronization.
- **Settings:** saved author, output folder, default ChatGPT browser provider, optional offline generation and optional OpenAI-compatible API (including a compatible local server). API key stays in memory. ChatGPT requests are triggered by explicit generation actions. Advanced Book Studio and local AI setup are accessible from Settings.

## Supported content

Word search, Sudoku, maze activity, guided journal, logbook and geometric coloring books. Built-in offline vocabulary is supplied for twelve themes; custom word-search themes use ChatGPT-generated word banks by default. Offline coloring artwork is original geometric line art rendered at native print resolution, not realistic illustrations of a selected niche. Sudoku and maze interiors use standard abstract puzzles. Books use black ink, white paper and no interior bleed. Advanced Studio supports additional trim/count choices, manual image selection, cover styles and optional ComfyUI. Check originality, suitability, metadata, content rights and visual quality before publishing.

## Advanced local AI

Open Settings > Advanced Book Studio for manual generation or Local AI setup for diagnostics and an optional SHA-256-verified public safetensors download into an existing ComfyUI models folder. You must verify the license, model type, checksum and GPU compatibility. To generate original coloring illustrations using ComfyUI, start the local server and supply a trusted API-format workflow containing exact "{{PROMPT}}" and "{{SEED}}" placeholders and a single SaveImage output node. No model or server is bundled; automatic one-click coloring defaults to geometric artwork and does not depend on ComfyUI.

## Source and tests

Python 3.12:

    python -m pip install -r requirements.txt
    python app.py
    python -m unittest discover -s tests -v

Windows Check runs the tests, builds the portable EXE and launches it to verify the primary tabs and full-project generation. Data and generated files live in LocalAppData/ZeroKDP unless another output folder is chosen. No KDP credentials are stored.

## Limitations

KDP upload, final Previewer review, publishing, and report downloads remain manual. No officially documented KDP publishing API was verified. Live ChatGPT browser operation, optional API providers and local GPU workflows require testing on the user's machine. ChatGPT uses an isolated Edge profile, request-tagged JSON capture, loopback browser attachment, live composer detection and manual sign-in; no login or verification bypass is implemented. If the site's controls change, browser integration may require updates. Microsoft Edge must already be installed. Generated content, layouts, metadata and rights require review. PDF checks do not guarantee Amazon acceptance. This is a release candidate.

Official KDP requirements: https://kdp.amazon.com/en_US/help/topic/G201857950
