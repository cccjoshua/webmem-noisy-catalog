"""The deterministic verifier: each tool's checks and the task's check, on contract instances."""

from contract import Task, Tool

from . import checks

INPUTS = {
    Tool.START: checks.verify_start_input,
    Tool.ACT: checks.verify_act_input,
    Tool.SITE_MAP: checks.verify_site_map_input,
}
OUTPUTS = {
    Tool.START: checks.verify_start_output,
    Tool.ACT: checks.verify_act_output,
    Tool.SITE_MAP: checks.verify_site_map_output,
}
# task -> its output's check, verify_task(arguments, output, reference, workspace)
TASKS = {Task.FIND_CATALOG_SKU: checks.verify_task}


def verify_input(tool, value):
    return INPUTS[Tool(tool)](value)


def verify_output(tool, input_value, output_value, workspace):
    return OUTPUTS[Tool(tool)](input_value, output_value, workspace)


def verify_task(task, arguments, output, reference, workspace):
    return TASKS[Task(task)](arguments, output, reference, workspace)
