"""The site: rebuilt from its seed alone, separated on SimHash, and walkable only through the tools."""

from __future__ import annotations

from collections import deque
from pathlib import Path

import pytest

from contract import ActInput, SeedInput, Status
from plugin import websim
from plugin.site import NAMESPACE, build_site
from plugin.tools import act, site_map, start

SEEDS = range(40)
WORKSPACE = Path(".")


@pytest.mark.parametrize("seed", SEEDS)
def test_site_is_deterministic_and_well_formed(seed):
    one, two = build_site(seed), build_site(seed)
    assert one.pages == two.pages and one.answer == two.answer
    assert websim.well_formed(one)
    assert websim.separated(one)


@pytest.mark.parametrize("seed", SEEDS)
def test_renderings_of_a_page_differ_but_stay_close(seed):
    site = build_site(seed)
    for pid, ways in websim.arrivals(site).items():
        views = [websim.render(site, pid, arrival) for arrival in ways]
        assert len({view.url for view in views}) == len(views)
        prints = [websim.simhash(websim.state_text(view)) for view in views]
        assert max(websim.hamming(a, b) for a in prints for b in prints) <= websim.SAME_STATE_MAX


@pytest.mark.parametrize("seed", range(200))
def test_every_seed_fits_rush_labs_default_step_budget(seed):
    """RUSH Lab gives a task 6 steps, the last without tools: start, 3 actions and submit must suffice."""
    assert 1 <= websim.shortest_steps(build_site(seed)) <= 3


def test_seeds_build_different_sites():
    assert len({build_site(seed).answer for seed in SEEDS}) == len(SEEDS)


def test_seed_out_of_range_is_refused():
    with pytest.raises(ValueError):
        build_site(websim.MAX_SEED + 1)
    with pytest.raises(ValueError):
        build_site(-1)


def test_unknown_url_and_action_are_refused():
    first = start(SeedInput(seed=3), WORKSPACE).page
    with pytest.raises(ValueError, match="not a page of this site"):
        act(ActInput(seed=3, url="https://x.example/s/000000000000", action=first.actions[0]), WORKSPACE)
    with pytest.raises(ValueError, match="has no action"):
        act(ActInput(seed=3, url=first.url, action="Fly to the moon"), WORKSPACE)
    other = start(SeedInput(seed=4), WORKSPACE).page
    with pytest.raises(ValueError, match="not a page of this site"):
        act(ActInput(seed=3, url=other.url, action=other.actions[0]), WORKSPACE)


def walk(seed):
    """Breadth-first search over the tools alone; returns (the code found, the urls seen)."""
    first = start(SeedInput(seed=seed), WORKSPACE).page
    answer, seen, queue = None, {first.url: first}, deque([first])
    reference = site_map(SeedInput(seed=seed), WORKSPACE)
    while queue:
        page = queue.popleft()
        for line in page.lines:
            if reference.answer in line:
                answer = reference.answer
        for label in page.actions:
            out = act(ActInput(seed=seed, url=page.url, action=label), WORKSPACE)
            if out.status is Status.ERROR:
                assert out.page.url == page.url and out.message
            elif out.page.url not in seen:
                seen[out.page.url] = out.page
                queue.append(out.page)
    return answer, seen


@pytest.mark.parametrize("seed", SEEDS)
def test_the_answer_is_reachable_through_the_tools(seed):
    answer, seen = walk(seed)
    assert answer == build_site(seed).answer
    assert set(seen) == set(websim.url_index(build_site(seed)))


@pytest.mark.parametrize("seed", SEEDS)
def test_failed_actions_fail_every_time(seed):
    site = build_site(seed)
    for url, (pid, _) in websim.url_index(site).items():
        for link in site.page(pid).links:
            if link.error is not None:
                results = {websim.act(site, url, link.label) for _ in range(3)}
                assert len(results) == 1 and next(iter(results))[0] == "error"


def test_namespace_is_this_plugins():
    assert build_site(0).namespace == NAMESPACE
