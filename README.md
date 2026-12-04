# Noisy Catalog Loop

A `nanoagent.plugin/v0001` plugin, one of the five webmem tasks for evaluating an already-tried
memory in a web agent's harness (COMP 580, Rice University; Chia-Chun Chang and Che An Lin).

A simulated store's catalog, built from a seed, has five to seven listing pages, and one page's Next page link loops back to an earlier page that returns with a new url, ad, clock and session id. The rest of the catalog continues through a different link. The agent submits the SKU of the product the goal names; the verifier compares it with the site's answer.

## The site

Noisy catalog loop: a paginated catalog whose "Next page" link loops back on itself.

The agent starts on page 1 of a catalog of 3 or 4 listing pages, 4 products each, every product
with its own SKU. Page 1's "Next page" leads to page 2, but page 2's "Next page" leads back to page
1, rendered with a new URL, ad, clock and session id. The rest of the catalog continues from page 2
through a different link ("Older items"). Some pages also have a "Refresh results" link that
reloads the same page with new noise. The product the goal names sits after the loop, 2 or 3
actions from the start.

All five webmem plugins share one simulated browser, `src/plugin/websim.py`:

- **Opaque URLs.** A page's URL is a hash of the seed, the page and the link the agent arrived by, so
  the same page reached two ways has two URLs, like a URL carrying a session id.
- **Noisy renderings.** Every arrival renders the page with a different ad, clock, session id and
  trending line, so the same page is never the same text twice.
- **A SimHash guarantee.** The builder keeps a site only if every two renderings of one page are at
  most 10 bits apart in 64-bit SimHash and renderings of different pages at least 20 bits
  apart. A canonicalizer with a Hamming threshold between those values groups renderings into pages
  exactly.
- **Stateless tools.** `act` is a pure function of (seed, url, action): any URL already seen can be
  acted on again, like a browser's back button, and a failing action fails the same way every time.

This task stresses a pagination loop and refresh links that return to a page under a new url and new noise.

### Fits RUSH Lab's default step budget

RUSH Lab runs a plugin task with NanoAgent's default limits (`max_steps: 6`, the last of which
allows no tool call). Every seed of this task is solvable within them: its goal page is at most 3
actions from the start page, so `start`, 3 actions and `submit` fit in 5 steps. The traps cost an
agent steps it does not have, so an agent that repeats itself runs out of steps before it submits.

## Tools

| Tool | Does |
|---|---|
| `start` | The goal and the start page (url, title, lines, actions) |
| `act` | Takes one action by its label on the page at a url: `ok` and the new page, or `error` and the same page |
| `site_map` | The whole site, its answer and how the seed varies: the task's reference, never shown to the agent |

### Tasks

| Task | Input | Output | Runner |
|---|---|---|---|
| `find-catalog-sku` | `seed` | `answer`: the code the goal asks for | `agent`, with `start` and `act`; reference `site_map` |

The verifier (`verifier/checks.py`) takes the codes in the submitted answer (4 characters, a dash, 4
characters; case and surrounding words forgiven) and is valid only when there is exactly one and it
equals the answer `site_map` pinned before the agent started. Two different codes (a hedge), a
look-alike decoy from another page, or no code all fail. It imports only `re` and `contract`.

## Layout

```text
.
├── nanoagent.yaml   # manifest: id, runtime, permissions, tools, tasks
├── contract.py      # each tool's and task's typed input and output
├── README.md
├── LICENSE
├── pyproject.toml
├── uv.lock
├── .gitignore
├── .env             # environment variable NAMEs this plugin needs (none)
├── src/plugin/      # the MCP server (__main__.py), tools.py, site.py and the shared websim.py browser
├── tests/           # tests of the site, the tools and the verifier
├── ui/              # outputs are drawn from their JSON Schema
├── product/         # the product page: product.yaml and icon.svg
└── verifier/        # deterministic verifier package
```

## Develop and run

```bash
uv sync --extra dev
uv run pytest
uv run ruff check .
```
