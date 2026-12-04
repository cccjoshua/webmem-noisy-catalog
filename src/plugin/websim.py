"""A small text-only website, rebuilt from a seed alone: the browser every webmem plugin shares.

A site is a set of pages, each with a title, accessibility-tree lines and labelled links. A link
either moves to another page or fails with an error message and leaves the agent where it was.

Two things make the site behave like a real one for an agent's memory:

* URLs are opaque. A page's URL is a hash of the seed, the page and the link the agent arrived by,
  so the same page reached two ways has two URLs, like a URL carrying a session id.
* Every rendering carries noise: an ad, a clock, a session id and a trending line, also drawn from
  the arrival. Two renderings of one page differ in those lines only.

So an agent (or a harness) can only tell that it is back on a page it has seen by its content.
The builder only keeps a site whose renderings satisfy a fixed separation on 64-bit SimHash
fingerprints: every two renderings of one page are at most ``SAME_STATE_MAX`` bits apart, and
renderings of different pages at least ``DIFFERENT_STATE_MIN`` bits apart. A canonicalizer with
any Hamming threshold between those two values groups renderings into pages exactly.

The tools are pure functions of (seed, url, action): there is no hidden session state, so any
URL the agent has seen can be acted on again, the way a browser's back button works.
"""

from __future__ import annotations

import hashlib
from collections import deque
from dataclasses import dataclass, field

MAX_SEED = 1_000_000
SIMHASH_BITS = 64
SAME_STATE_MAX = 10
DIFFERENT_STATE_MIN = 20
PAGE_ATTEMPTS = 60
MAX_ATTEMPTS = 20
START_ARRIVAL = "start"

WORDS = (
    "account", "address", "archive", "balance", "basket", "billing", "booking", "branch", "budget", "calendar",
    "catalog", "channel", "checkout", "claim", "client", "contract", "coupon", "credit", "customer", "dashboard",
    "delivery", "deposit", "detail", "device", "discount", "document", "domain", "draft", "estimate", "export",
    "feature", "filter", "folder", "invoice", "item", "ledger", "license", "limit", "listing", "member",
    "message", "method", "module", "notice", "order", "package", "partner", "payment", "period", "plan",
    "policy", "portal", "preview", "price", "profile", "project", "quota", "receipt", "record", "refund",
    "region", "release", "renewal", "report", "request", "review", "schedule", "section", "service", "setting",
    "shipment", "status", "storage", "summary", "support", "survey", "team", "ticket", "timeline", "token",
    "transfer", "update", "upload", "usage", "vendor", "voucher", "warranty", "window", "workflow", "zone",
    "agenda", "alert", "asset", "audit", "badge", "batch", "beacon", "bundle", "cabinet", "capacity",
    "carrier", "cart", "charter", "circuit", "cluster", "column", "comment", "console", "courier", "cycle",
    "digest", "dispatch", "entry", "event", "factor", "field", "fleet", "forecast", "format", "garage",
    "gateway", "grant", "harbor", "header", "index", "journal", "kernel", "label", "lane", "layer",
    "margin", "market", "matrix", "meter", "mirror", "network", "office", "outline", "panel", "pattern",
    "permit", "pipeline", "pocket", "pool", "quarter", "queue", "radius", "range", "ratio", "relay",
    "replica", "reserve", "route", "sample", "sector", "segment", "signal", "sketch", "slot", "source",
    "spread", "stack", "stage", "station", "stock", "stream", "studio", "suite", "supply", "switch",
    "table", "target", "tariff", "terminal", "thread", "tier", "track", "trial", "unit", "vault",
)
VERBS = (
    "check", "confirm", "compare", "download", "edit", "filter", "manage", "open", "print", "review",
    "save", "schedule", "search", "select", "share", "sort", "track", "update", "verify", "view",
)
ADS = ("headphones", "backpack", "coffee maker", "desk lamp", "sneakers", "smart watch", "water bottle", "notebook")
TRENDS = ("winter sale", "new arrivals", "gift cards", "free returns", "student deals", "flash offers", "bundles")


class Draws:
    """A deterministic stream of choices: SHA-256 of a namespace, the seed and a counter."""

    def __init__(self, *key: object) -> None:
        self.key, self.count = ":".join(str(part) for part in key), 0

    def below(self, bound: int) -> int:
        digest = hashlib.sha256(f"{self.key}:{self.count}".encode()).digest()
        self.count += 1
        return int.from_bytes(digest[:8], "big") % bound

    def between(self, low: int, high: int) -> int:
        """A number from low to high, both included."""
        return low + self.below(high - low + 1)

    def choice(self, items):
        items = list(items)
        return items[self.below(len(items))]

    def shuffled(self, items):
        items = list(items)
        for index in range(len(items) - 1, 0, -1):
            other = self.below(index + 1)
            items[index], items[other] = items[other], items[index]
        return items

    def code(self, length: int = 8) -> str:
        """An uppercase code like 7KQ2-M9XD: no 0, O, 1 or I, so it cannot be misread."""
        alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
        raw = "".join(alphabet[self.below(len(alphabet))] for _ in range(length))
        return f"{raw[: length // 2]}-{raw[length // 2:]}"


@dataclass(frozen=True)
class Link:
    label: str
    target: str | None = None  # the page it moves to; None when it fails
    error: str | None = None  # the message shown when it fails

    def __post_init__(self) -> None:
        if (self.target is None) == (self.error is None):
            raise ValueError("a link either moves to a page or fails with an error")


@dataclass(frozen=True)
class Page:
    pid: str
    title: str
    lines: tuple[str, ...]
    links: tuple[Link, ...]

    def link(self, label: str) -> Link:
        for found in self.links:
            if found.label == label:
                return found
        offered = ", ".join(repr(found.label) for found in self.links)
        raise ValueError(f"the page {self.title!r} has no action {label!r}; its actions are {offered}")


@dataclass
class Site:
    namespace: str
    seed: int
    host: str
    start: str
    goal: str  # what the agent is asked to find, shown by start
    answer: str  # the code the goal page shows
    pages: dict[str, Page]
    decoys: tuple[str, ...] = ()  # look-alike codes shown on wrong pages
    facts: dict[str, int] = field(default_factory=dict)  # how this seed's site varies, for the reference

    def page(self, pid: str) -> Page:
        return self.pages[pid]


@dataclass(frozen=True)
class View:
    """One rendering of a page, as the agent sees it."""

    url: str
    title: str
    lines: tuple[str, ...]
    actions: tuple[str, ...]


def word_line(draws: Draws, count: int) -> str:
    return " ".join(draws.choice(WORDS) for _ in range(count))


def body(draws: Draws, count: int) -> list[str]:
    """Generated content lines: sentences of plain words."""
    return [f"{draws.choice(VERBS)} {word_line(draws, draws.between(6, 9))}" for _ in range(count)]


def arrivals(site: Site) -> dict[str, list[str]]:
    """Every way to arrive at each page: the start, or a link that moves to it, as 'page|label'."""
    found: dict[str, list[str]] = {pid: [] for pid in site.pages}
    found[site.start].append(START_ARRIVAL)
    for page in site.pages.values():
        for link in page.links:
            if link.target is not None:
                found[link.target].append(f"{page.pid}|{link.label}")
    return found


def token(site: Site, pid: str, arrival: str) -> str:
    return hashlib.sha256(f"{site.namespace}:url:{site.seed}:{pid}:{arrival}".encode()).hexdigest()[:12]


def url_of(site: Site, pid: str, arrival: str) -> str:
    return f"https://{site.host}/s/{token(site, pid, arrival)}"


def url_index(site: Site) -> dict[str, tuple[str, str]]:
    """Each URL of the site and the (page, arrival) it renders."""
    return {url_of(site, pid, arrival): (pid, arrival) for pid, ways in arrivals(site).items() for arrival in ways}


def noise(site: Site, pid: str, arrival: str) -> tuple[list[str], list[str]]:
    """The noise lines of one rendering, split into those above and below the content."""
    draws = Draws(site.namespace, "noise", site.seed, pid, arrival)
    top = [
        f"ad: {draws.choice(ADS)} {draws.between(10, 70)}% off",
        f"updated {draws.between(0, 23):02d}:{draws.between(0, 59):02d}:{draws.between(0, 59):02d}",
    ]
    bottom = [f"session {draws.code(10)}", f"trending: {draws.choice(TRENDS)}"]
    return top, bottom


def render_page(site: Site, page: Page, arrival: str) -> View:
    top, bottom = noise(site, page.pid, arrival)
    return View(
        url=url_of(site, page.pid, arrival),
        title=page.title,
        lines=tuple(top + list(page.lines) + bottom),
        actions=tuple(link.label for link in page.links),
    )


def render(site: Site, pid: str, arrival: str) -> View:
    return render_page(site, site.page(pid), arrival)


def state_text(view: View) -> str:
    """The text a page state's fingerprint is taken of: its title, lines and actions."""
    return "\n".join([view.title, *view.lines, *view.actions])


def simhash(text: str) -> int:
    """64-bit SimHash: each whitespace token has weight 1 and its hash is its SHA-256's first 8 bytes."""
    weights = [0] * SIMHASH_BITS
    for word in text.split():
        value = int.from_bytes(hashlib.sha256(word.encode()).digest()[:8], "big")
        for bit in range(SIMHASH_BITS):
            weights[bit] += 1 if value >> bit & 1 else -1
    return sum(1 << bit for bit in range(SIMHASH_BITS) if weights[bit] > 0)


def hamming(one: int, other: int) -> int:
    return (one ^ other).bit_count()


def separated(site: Site) -> bool:
    """Whether the site's renderings keep the SimHash separation the module promises."""
    prints = {
        pid: [simhash(state_text(render(site, pid, arrival))) for arrival in ways]
        for pid, ways in arrivals(site).items()
    }
    for pid, values in prints.items():
        if any(hamming(a, b) > SAME_STATE_MAX for a in values for b in values):
            return False
    pids = sorted(prints)
    for index, pid in enumerate(pids):
        for other in pids[index + 1:]:
            if any(hamming(a, b) < DIFFERENT_STATE_MIN for a in prints[pid] for b in prints[other]):
                return False
    return True


def reachable(site: Site) -> dict[str, int]:
    """The fewest moving links from the start to each page reachable from it."""
    seen, queue = {site.start: 0}, deque([site.start])
    while queue:
        pid = queue.popleft()
        for link in site.page(pid).links:
            if link.target is not None and link.target not in seen:
                seen[link.target] = seen[pid] + 1
                queue.append(link.target)
    return seen


def goal_pages(site: Site) -> list[str]:
    return sorted(pid for pid, page in site.pages.items() if any(site.answer in line for line in page.lines))


def well_formed(site: Site) -> bool:
    """Whether the answer shows on exactly one page, that page is reachable, and labels are unique."""
    goals = goal_pages(site)
    if len(goals) != 1 or goals[0] not in reachable(site):
        return False
    if any(site.answer in line for line in render(site, site.start, START_ARRIVAL).lines[:2]):
        return False
    return all(len({link.label for link in page.links}) == len(page.links) for page in site.pages.values())


def fill(site: Site, draws: Draws) -> Site | None:
    """Give every page generated content, drawn again until its renderings keep the separation.

    A page's lines become its heading, the lines its builder gave (a code, a notice) and 7 to 9
    generated sentences, more when the page has many arrivals. Pages are filled in id order; each must render within SAME_STATE_MAX of
    itself and at least DIFFERENT_STATE_MIN from every page filled before it. None when a page
    finds no such content in PAGE_ATTEMPTS draws.
    """
    ways = arrivals(site)
    accepted: dict[str, list[int]] = {}
    pages: dict[str, Page] = {}
    for pid in sorted(site.pages):
        skeleton = site.pages[pid]
        for _ in range(PAGE_ATTEMPTS):
            extra = min(6, len(ways[pid]) - 1)  # a page reached many ways gets more content, so noise moves it less
            lines = (skeleton.title, *skeleton.lines, *body(draws, draws.between(7, 9) + extra))
            page = Page(pid, skeleton.title, lines, skeleton.links)
            prints = [simhash(state_text(render_page(site, page, arrival))) for arrival in ways[pid]]
            if any(hamming(a, b) > SAME_STATE_MAX for a in prints for b in prints):
                continue
            if any(hamming(a, b) < DIFFERENT_STATE_MIN for done in accepted.values() for a in done for b in prints):
                continue
            accepted[pid], pages[pid] = prints, page
            break
        else:
            return None
    site.pages = pages
    return site


def build(namespace: str, seed: int, draft) -> Site:
    """The first site ``draft(draws, seed)`` makes for this seed that fills and is well formed."""
    if not 0 <= seed <= MAX_SEED:
        raise ValueError(f"seed must be between 0 and {MAX_SEED}")
    for attempt in range(MAX_ATTEMPTS):
        draws = Draws(namespace, seed, attempt)
        site = fill(draft(draws, seed), draws)
        if site is not None and well_formed(site):
            return site
    raise RuntimeError(f"no separated site for seed {seed} after {MAX_ATTEMPTS} attempts")


def locate(site: Site, url: str) -> tuple[str, str]:
    index = url_index(site)
    if url not in index:
        raise ValueError(f"{url!r} is not a page of this site: use a url a tool returned for this seed")
    return index[url]


def act(site: Site, url: str, label: str) -> tuple[str, str, View]:
    """Take the action ``label`` on the page at ``url``: (status, message, the page the agent is on)."""
    pid, arrival = locate(site, url)
    link = site.page(pid).link(label)
    if link.target is None:
        return "error", link.error or "", render(site, pid, arrival)
    return "ok", f"moved to {site.page(link.target).title}", render(site, link.target, f"{pid}|{label}")


def shortest_steps(site: Site) -> int:
    return reachable(site)[goal_pages(site)[0]]
