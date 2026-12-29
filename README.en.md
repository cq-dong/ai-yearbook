# AI Yearbook

**What did you say right before you typed “continue”?** AI Yearbook turns your own conversations with coding assistants into a Chinese interactive year in review. Open the [fictional rooftop cinema](https://cq-dong.github.io/ai-yearbook/) and tap the fan three times on page 2. On page 6, print a ticket for a cat.

[简体中文](README.md) · [Download the skill](https://github.com/cq-dong/ai-yearbook/releases/latest/download/ai-yearbook.zip) · [Portrait gallery](https://cq-dong.github.io/ai-yearbook/portraits/)

[![The user asks for a shorter RSVP label, then rescues the missing character](docs/media/rooftop.gif)](https://cq-dong.github.io/ai-yearbook/)

## Try it

Install once in any local assistant that can read files and run Python. By default one run combines the supported local histories it can read into a single timeline. For example, starting in Codex also includes available Claude Code, OpenCode, WorkBuddy and other [supported histories](skills/ai-yearbook/references/local.md). Each conversation keeps its source label.

```sh
git clone --depth 1 https://github.com/cq-dong/ai-yearbook.git
cd ai-yearbook
python3 tools/install.py --target codex
```

The install target only sets a destination folder. The available shortcuts are `codex`, `claude`, `opencode`, and `dsh` for DeepSeek Harness. Alternatively, extract the release ZIP and put its inner `ai-yearbook` folder in your client's skills directory. The installer refuses to overwrite existing folders.

> Use the ai-yearbook skill. Scan all supported local harnesses, read the available conversations in batches, and build one yearbook. Tell me where replies are missing. Look for how my requests changed, what work I delegated, and a decision I kept for myself. Save a private HTML replay. Do not publish it.

The included interface and narrative prompts are in Chinese. A capable agent can write its own captions. The built-in styles, 18 illustrations and soundtrack work without image generation, a CDN, or a separate model key. Windows users can substitute `py -3` for `python3`.

### How a story earns its place

The full workflow keeps a monthly work record alongside the moments worth replaying. After reading, the agent compares openings, checks the surrounding dialogue and chooses interactions that fit the evidence. It can reveal a reply, compare two requests, replay the timing, trace a handoff or count repeated answers. A separate review checks the draft before export. Cross-agent reading or review requires your permission. [Editorial guide in Chinese](skills/ai-yearbook/references/editor.md).

### Without an agent

Python 3.9+ and SQLite 3.25+ are required. From the repository root:

```sh
python3 skills/ai-yearbook/scripts/replay.py --demo --out demo
python3 skills/ai-yearbook/scripts/replay.py --scan
python3 skills/ai-yearbook/scripts/replay.py --out ../my-local-stats
```

Open the generated `replay.html`. The first command uses fictional data only. The second counts candidate files. The third generates a local statistical edition. For the full story workflow use the agent prompt above. The [JSONL bridge](docs/integrations.md) also accepts conversations exported by custom API clients.

**Privacy.** Collection and rendering run locally. When an agent reads conversation text, its provider may receive that text, even after automated redaction. The private work directory and HTML can contain quotations. Review the exported poster before sharing. Do not attach logs to issues. See [privacy](PRIVACY.md) and [contributing](CONTRIBUTING.md).

Code and documentation are [MIT licensed](LICENSE). Separate [media terms](MEDIA-LICENSE.md) apply to the bundled illustrations and soundtrack.
