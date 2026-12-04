"""Each tool's and task's typed input and output (see nanoagent.plugin.v0001.contract): declarations only."""

from dataclasses import dataclass
from enum import Enum
from typing import Annotated

from slimconfig import Output


class Tool(Enum):
    START = "start"
    ACT = "act"
    SITE_MAP = "site_map"


class Task(Enum):
    FIND_CATALOG_SKU = "find-catalog-sku"


class Status(Enum):
    OK = "ok"
    ERROR = "error"


SEED = "The site's seed, 0 to 1000000: the same seed always builds the same site"
URL = "The url of a page, exactly as start or act returned it for this seed"


@dataclass
class SeedInput(Output):
    seed: Annotated[int, SEED]


@dataclass
class PageView(Output):
    url: Annotated[str, "This rendering's url; the same page reached another way has another url"]
    title: Annotated[str, "The page's title"]
    lines: Annotated[list[str], "The page's accessibility-tree lines, ad, clock and session id included"]
    actions: Annotated[list[str], "The labels of the page's actions; pass one exactly to act"]


@dataclass
class StartOutput(Output):
    goal: Annotated[str, "What to find on the site"]
    page: Annotated[PageView, "The start page"]


@dataclass
class ActInput(Output):
    seed: Annotated[int, SEED]
    url: Annotated[str, URL]
    action: Annotated[str, "The exact label of one of that page's actions"]


@dataclass
class ActOutput(Output):
    status: Annotated[Status, "ok when the action moved to a page, error when it failed"]
    message: Annotated[str, "Where the action led, or the error it failed with"]
    page: Annotated[PageView, "The page now shown: the new page, or the same page after an error"]


@dataclass
class MappedLink(Output):
    label: Annotated[str, "The action's label"]
    to_page_id: Annotated[str, "The page it moves to, empty when it fails"]
    error: Annotated[str, "The error it fails with, empty when it moves"]


@dataclass
class MappedPage(Output):
    page_id: Annotated[str, "The page's id, p followed by two digits"]
    title: Annotated[str, "The page's title"]
    lines: Annotated[list[str], "The page's content lines, without noise"]
    links: Annotated[list[MappedLink], "Every action on the page"]


@dataclass
class Fact(Output):
    name: Annotated[str, "What varies with the seed, e.g. chain_length"]
    value: Annotated[int, "Its value for this seed"]


@dataclass
class SiteMapOutput(Output):
    goal: Annotated[str, "What the agent is asked to find"]
    answer: Annotated[str, "The code the goal page shows"]
    decoys: Annotated[list[str], "Look-alike codes shown on other pages"]
    start_page_id: Annotated[str, "The page the agent starts on"]
    goal_page_id: Annotated[str, "The one page that shows the answer"]
    shortest_steps: Annotated[int, "The fewest moving actions from the start page to the goal page"]
    facts: Annotated[list[Fact], "How this seed's site varies"]
    pages: Annotated[list[MappedPage], "Every page of the site"]


@dataclass
class AnswerOutput(Output):
    answer: Annotated[str, "The code the goal asks for, exactly as the page shows it, e.g. 7KQ2-M9XD"]


TOOLS = {
    Tool.START: (SeedInput, StartOutput),
    Tool.ACT: (ActInput, ActOutput),
    Tool.SITE_MAP: (SeedInput, SiteMapOutput),
}
TASKS = {
    Task.FIND_CATALOG_SKU: (SeedInput, AnswerOutput),
}
