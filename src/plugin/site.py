"""Noisy catalog loop: a paginated catalog whose "Next page" link loops back on itself.

The catalog has 5 to 7 listing pages of 4 products each, every product with its own SKU. Pages 1
to m follow each other by "Next page", but page m's "Next page" leads back to an earlier page,
rendered with a new URL, ad, clock and session id. The rest of the catalog continues from page m
through a different link ("Older items"). Some pages also have a "Refresh results" link that
reloads the same page with new noise. The product the goal names sits after the loop.
"""

from __future__ import annotations

from plugin.websim import Link, Page, Site, build

NAMESPACE = "webmem-catalog"
HOST = "store.example"
ADJECTIVES = (
    "Alpine", "Brisk", "Cedar", "Copper", "Drift", "Ember", "Fable", "Granite", "Harbor", "Indigo", "Juniper", "Kestrel",
    "Lumen", "Maple", "Nimbus", "Onyx", "Pebble", "Quartz", "Ripple", "Sable", "Tundra", "Umber", "Velvet", "Willow",
)
NOUNS = ("Backpack", "Kettle", "Lantern", "Jacket", "Blender", "Speaker", "Notebook", "Thermos", "Headset", "Tripod")


def draft(draws, seed: int) -> Site:
    page_count = draws.between(5, 7)
    loop_at = draws.between(3, page_count - 2)  # the page whose Next page loops back
    loop_to = draws.between(1, loop_at - 1)
    refresh = set(draws.shuffled(range(1, page_count + 1))[: draws.between(1, 3)])

    names = draws.shuffled(f"{adjective} {noun}" for adjective in ADJECTIVES for noun in NOUNS)
    pids = [f"p{index:02d}" for index in range(page_count + 1)]  # p00 is the store's front page
    titles = {pids[0]: "Store Front"} | {pids[n]: f"Catalog page {n}" for n in range(1, page_count + 1)}
    lines: dict[str, list[str]] = {pid: [] for pid in pids}
    skus: list[str] = []
    products: list[tuple[int, str, str]] = []
    for n in range(1, page_count + 1):
        for slot in range(4):
            name, sku = names[(n - 1) * 4 + slot], draws.code()
            lines[pids[n]].append(f"{name}, SKU {sku}, ${draws.between(12, 240)}")
            skus.append(sku)
            products.append((n, name, sku))
    target_page = draws.between(loop_at + 1, page_count)
    _, target_name, answer = draws.choice([item for item in products if item[0] == target_page])

    links: dict[str, list[Link]] = {pid: [] for pid in pids}
    links[pids[0]].append(Link("Browse the catalog", pids[1]))
    for n in range(1, page_count + 1):
        pid = pids[n]
        if n < page_count:
            following = pids[loop_to] if n == loop_at else pids[n + 1]
            links[pid].append(Link("Next page", following))
        if n == loop_at:
            links[pid].append(Link("Older items", pids[n + 1]))
        if n > 1:
            links[pid].append(Link("Previous page", pids[n - 1]))
        if n in refresh:
            links[pid].append(Link("Refresh results", pid))
        links[pid].append(Link("Store front", pids[0]))

    pages = {pid: Page(pid, titles[pid], tuple(lines[pid]), tuple(draws.shuffled(found))) for pid, found in links.items()}
    return Site(
        namespace=NAMESPACE,
        seed=seed,
        host=HOST,
        start=pids[0],
        goal=f"Find the product {target_name} in the catalog and report its SKU.",
        answer=answer,
        pages=pages,
        decoys=tuple(sku for sku in skus if sku != answer),
        facts={
            "catalog_pages": page_count,
            "loop_from_page": loop_at,
            "loop_to_page": loop_to,
            "target_page": target_page,
            "refresh_links": len(refresh),
            "pages": len(pages),
        },
    )


def build_site(seed: int) -> Site:
    return build(NAMESPACE, seed, draft)
