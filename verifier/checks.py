"""The deterministic checks: pure functions of contract instances, no model and no network.

The task check takes the code the agent submitted and compares it with the answer the reference
(site_map) pinned before the agent started. The tool checks make sure every tool call and output
is well formed, so a broken tool cannot pass as a wrong answer.
"""

import re

from contract import Status

MAX_SEED = 1_000_000
CODE = re.compile(r"(?<![A-Z0-9])[A-Z0-9]{4}-[A-Z0-9]{4}(?![A-Z0-9])")
URL = re.compile(r"^https://[a-z0-9.-]+/s/[0-9a-f]{12}$")
PAGE_ID = re.compile(r"^p\d{2}$")


def result(valid, message, **details):
    return {"valid": valid, "score": 1.0 if valid else 0.0, "message": message, "details": details}


def seed_problem(seed):
    if not 0 <= seed <= MAX_SEED:
        return f"seed must be between 0 and {MAX_SEED}"
    return None


def view_problem(view):
    if not URL.fullmatch(view.url):
        return f"{view.url!r} is not a page url"
    if not view.title.strip():
        return "a page has no title"
    if not all(isinstance(line, str) for line in view.lines):
        return "a page line is not text"
    if not all(label.strip() for label in view.actions):  # a final page may have no actions at all
        return "a page has an empty action label"
    if len(set(view.actions)) != len(view.actions):
        return "a page offers the same action twice"
    return None


def codes_in(text):
    """Every code in the text, uppercased, each once, in order of appearance."""
    found = []
    for code in CODE.findall(text.upper()):
        if code not in found:
            found.append(code)
    return found


# ---- tools -----------------------------------------------------------------------------------

def verify_start_input(value):
    problem = seed_problem(value.seed)
    return result(problem is None, problem or "input is valid")


def verify_start_output(input_value, output_value, workspace):
    if not output_value.goal.strip():
        return result(False, "the start output has no goal")
    problem = view_problem(output_value.page)
    return result(problem is None, problem or "start page is well formed")


def verify_act_input(value):
    problem = seed_problem(value.seed)
    if problem is None and not URL.fullmatch(value.url):
        problem = f"{value.url!r} is not a page url"
    if problem is None and not value.action.strip():
        problem = "the action label is empty"
    return result(problem is None, problem or "input is valid")


def verify_act_output(input_value, output_value, workspace):
    problem = view_problem(output_value.page)
    if problem:
        return result(False, problem)
    if output_value.status is Status.ERROR:
        if not output_value.message.strip():
            return result(False, "a failed action gives no error message")
        if output_value.page.url != input_value.url:
            return result(False, "a failed action must leave the agent on the page it was on")
    return result(True, f"action {output_value.status.value}")


def verify_site_map_input(value):
    return verify_start_input(value)


def verify_site_map_output(input_value, output_value, workspace):
    if codes_in(output_value.answer) != [output_value.answer]:
        return result(False, "the reference answer is not one code")
    if output_value.answer in output_value.decoys:
        return result(False, "the answer is listed as a decoy")
    ids = [page.page_id for page in output_value.pages]
    if len(set(ids)) != len(ids) or not all(PAGE_ID.fullmatch(pid) for pid in ids):
        return result(False, "page ids are malformed or repeated")
    showing = [page.page_id for page in output_value.pages if any(output_value.answer in line for line in page.lines)]
    if showing != [output_value.goal_page_id]:
        return result(False, "the answer must show on exactly the goal page")
    for page in output_value.pages:
        for link in page.links:
            if bool(link.to_page_id) == bool(link.error) or (link.to_page_id and link.to_page_id not in ids):
                return result(False, f"a link on {page.page_id} neither moves to a page nor fails")
    if output_value.shortest_steps < 1:
        return result(False, "the goal page cannot be the start page")
    return result(True, "reference is well formed", pages=len(ids))


# ---- the task --------------------------------------------------------------------------------

def verify_task(arguments, output, reference, workspace):
    """Valid when the submission holds exactly one code and it is the answer the reference pinned.

    Case, surrounding words and spaces are forgiven ("Code: 7kq2-m9xd" passes); a submission with
    two different codes is a hedge and fails, as do a decoy code and no code at all.
    """
    if reference is None:
        return result(False, "no reference was pinned for this run")
    found = codes_in(output.answer)
    if not found:
        return result(False, "the answer holds no code like 7KQ2-M9XD", submitted=output.answer)
    if len(found) > 1:
        return result(False, "the answer holds more than one code", submitted=output.answer, codes=found)
    if found[0] == reference.answer:
        return result(True, "the code is correct", code=found[0])
    if found[0] in reference.decoys:
        return result(False, "the code is a look-alike shown on another page", code=found[0])
    return result(False, "the code is wrong", code=found[0])
