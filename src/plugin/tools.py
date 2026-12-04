"""The plugin's tools: each takes its contract input and the workspace, and reads the seed's site."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from contract import (
    ActInput,
    ActOutput,
    Fact,
    MappedLink,
    MappedPage,
    PageView,
    SeedInput,
    SiteMapOutput,
    StartOutput,
    Status,
)
from plugin import websim
from plugin.site import build_site


@lru_cache(maxsize=16)
def _site(seed: int) -> websim.Site:
    return build_site(seed)


def _view(view: websim.View) -> PageView:
    return PageView(url=view.url, title=view.title, lines=list(view.lines), actions=list(view.actions))


def start(given: SeedInput, workspace: Path) -> StartOutput:
    site = _site(given.seed)
    return StartOutput(goal=site.goal, page=_view(websim.render(site, site.start, websim.START_ARRIVAL)))


def act(given: ActInput, workspace: Path) -> ActOutput:
    site = _site(given.seed)
    status, message, view = websim.act(site, given.url, given.action)  # raises for an unknown url or action
    return ActOutput(status=Status(status), message=message, page=_view(view))


def site_map(given: SeedInput, workspace: Path) -> SiteMapOutput:
    """The reference: the whole site and its answer, run out of the agent's sight."""
    site = _site(given.seed)
    return SiteMapOutput(
        goal=site.goal,
        answer=site.answer,
        decoys=list(site.decoys),
        start_page_id=site.start,
        goal_page_id=websim.goal_pages(site)[0],
        shortest_steps=websim.shortest_steps(site),
        facts=[Fact(name=name, value=value) for name, value in site.facts.items()],
        pages=[
            MappedPage(
                page_id=page.pid,
                title=page.title,
                lines=list(page.lines),
                links=[
                    MappedLink(label=link.label, to_page_id=link.target or "", error=link.error or "")
                    for link in page.links
                ],
            )
            for page in (site.pages[pid] for pid in sorted(site.pages))
        ],
    )
