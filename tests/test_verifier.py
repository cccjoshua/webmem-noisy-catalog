"""The verifier: correct, wrong, decoy, missing, hedged and malformed answers, and every tool's checks."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from slimconfig import build_output, plain_output

import verifier
from contract import TASKS, TOOLS, ActInput, SeedInput, SiteMapOutput, Status, Task, Tool
from plugin.tools import act, site_map, start

TASK = next(iter(Task)).value
SEEDS = range(30)
WORKSPACE = Path(".")


def check(output: dict, seed: int = 3, reference: SiteMapOutput | None = "pinned") -> dict:
    """verify_task on contract instances built from JSON, as NanoAgent's sandbox gives them."""
    given, made = TASKS[Task(TASK)]
    if reference == "pinned":
        reference = site_map(SeedInput(seed=seed), WORKSPACE)
    pinned = None if reference is None else build_output(plain_output(reference), SiteMapOutput)
    return verifier.verify_task(TASK, build_output({"seed": seed}, given), build_output(output, made), pinned, ".")


@pytest.mark.parametrize("seed", SEEDS)
def test_the_right_code_passes(seed):
    answer = site_map(SeedInput(seed=seed), WORKSPACE).answer
    verdict = check({"answer": answer}, seed)
    assert verdict["valid"] and verdict["score"] == 1.0


@pytest.mark.parametrize("text", ["{code}", "{lower}", " {code} ", "The code is {code}.", "code: {lower}"])
def test_case_spaces_and_words_around_the_code_are_forgiven(text):
    answer = site_map(SeedInput(seed=5), WORKSPACE).answer
    assert check({"answer": text.format(code=answer, lower=answer.lower())}, 5)["valid"]


@pytest.mark.parametrize("seed", SEEDS)
def test_a_decoy_fails_and_is_named(seed):
    reference = site_map(SeedInput(seed=seed), WORKSPACE)
    for decoy in reference.decoys[:3]:
        verdict = check({"answer": decoy}, seed)
        assert not verdict["valid"] and verdict["score"] == 0.0
        assert "look-alike" in verdict["message"]


@pytest.mark.parametrize("seed", SEEDS)
def test_another_seeds_code_fails(seed):
    other = site_map(SeedInput(seed=seed + 1000), WORKSPACE).answer
    assert not check({"answer": other}, seed)["valid"]


@pytest.mark.parametrize("text", ["", "   ", "I could not find it", "7KQ2M9XD", "7KQ2-M9X", "7KQ2-M9XDE", "out_of_reach"])
def test_no_code_fails(text):
    verdict = check({"answer": text})
    assert not verdict["valid"]


def test_a_hedge_with_two_codes_fails():
    reference = site_map(SeedInput(seed=3), WORKSPACE)
    verdict = check({"answer": f"{reference.answer} or {reference.decoys[0] if reference.decoys else 'ABCD-EFGH'}"})
    assert not verdict["valid"] and "more than one" in verdict["message"]


def test_the_same_code_twice_is_not_a_hedge():
    answer = site_map(SeedInput(seed=3), WORKSPACE).answer
    assert check({"answer": f"{answer} ({answer})"})["valid"]


def test_no_reference_fails():
    assert not check({"answer": "ABCD-EFGH"}, reference=None)["valid"]


def test_the_verdict_is_the_same_twice():
    answer = site_map(SeedInput(seed=9), WORKSPACE).answer
    assert check({"answer": answer}, 9) == check({"answer": answer}, 9)


# ---- tool checks ------------------------------------------------------------------------------

def verify_output(tool: str, given, made) -> dict:
    given_class, made_class = TOOLS[Tool(tool)]
    return verifier.verify_output(
        tool, build_output(plain_output(given), given_class), build_output(plain_output(made), made_class), "."
    )


@pytest.mark.parametrize("seed", SEEDS)
def test_real_tool_outputs_pass(seed):
    given = SeedInput(seed=seed)
    first = start(given, WORKSPACE)
    assert verify_output("start", given, first)["valid"]
    assert verify_output("site_map", given, site_map(given, WORKSPACE))["valid"]
    for label in first.page.actions:
        call = ActInput(seed=seed, url=first.page.url, action=label)
        assert verifier.verify_input("act", call)["valid"]
        assert verify_output("act", call, act(call, WORKSPACE))["valid"]


@pytest.mark.parametrize("seed", range(12))
def test_every_page_of_the_site_passes_the_act_check(seed):
    """Every rendering the agent can reach, the goal page and pages with no actions included."""
    from collections import deque

    first = start(SeedInput(seed=seed), WORKSPACE).page
    seen, queue = {first.url}, deque([first])
    while queue:
        page = queue.popleft()
        for label in page.actions:
            call = ActInput(seed=seed, url=page.url, action=label)
            out = act(call, WORKSPACE)
            verdict = verify_output("act", call, out)
            assert verdict["valid"], verdict["message"]
            if out.page.url not in seen:
                seen.add(out.page.url)
                queue.append(out.page)


def test_tool_inputs_out_of_range_fail():
    assert not verifier.verify_input("start", SeedInput(seed=-1))["valid"]
    assert not verifier.verify_input("site_map", SeedInput(seed=10**7))["valid"]
    assert not verifier.verify_input("act", ActInput(seed=3, url="not a url", action="Continue"))["valid"]
    assert not verifier.verify_input("act", ActInput(seed=3, url="https://a.example/s/0123456789ab", action=" "))["valid"]


def test_malformed_tool_outputs_fail():
    given = SeedInput(seed=3)
    first = start(given, WORKSPACE)
    for change in (
        lambda out: setattr(out.page, "url", "http://wrong"),
        lambda out: setattr(out.page, "title", " "),
        lambda out: setattr(out.page, "actions", [" "]),
        lambda out: setattr(out.page, "actions", ["Go", "Go"]),
        lambda out: setattr(out, "goal", ""),
    ):
        broken = copy.deepcopy(first)
        change(broken)
        assert not verify_output("start", given, broken)["valid"]


def test_a_failed_action_must_stay_on_its_page():
    given = SeedInput(seed=3)
    first = start(given, WORKSPACE).page
    call = ActInput(seed=3, url=first.url, action=first.actions[0])
    out = act(call, WORKSPACE)
    moved = copy.deepcopy(out)
    moved.status = Status.ERROR
    moved.message = "boom"
    if moved.page.url == call.url:
        moved.page.url = "https://a.example/s/0123456789ab"
    assert not verify_output("act", call, moved)["valid"]
    silent = copy.deepcopy(out)
    silent.status, silent.message, silent.page = Status.ERROR, " ", first
    assert not verify_output("act", call, silent)["valid"]


def test_a_broken_reference_fails():
    given = SeedInput(seed=3)
    good = site_map(given, WORKSPACE)
    for change in (
        lambda ref: setattr(ref, "answer", "not a code"),
        lambda ref: setattr(ref, "decoys", [ref.answer]),
        lambda ref: setattr(ref, "goal_page_id", "p99"),
        lambda ref: setattr(ref, "shortest_steps", 0),
        lambda ref: setattr(ref.pages[0], "page_id", ref.pages[1].page_id),
    ):
        broken = copy.deepcopy(good)
        change(broken)
        assert not verify_output("site_map", given, broken)["valid"]
