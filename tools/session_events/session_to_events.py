"""Convert a Claude Code session transcript (JSON Lines) into an events
JSON Lines file. See README.md for the event schema and conversion rules."""
import argparse
import json
import re
import sys

DEFAULT_MAX_TEXT = 2000
DEFAULT_AGENT_TYPE = "general-purpose"
DEFAULT_MODEL_LABEL = "inherit"
TASK_NOTIFICATION_PREFIX = "<task-notification>"
LAUNCH_ACKNOWLEDGMENT_PREFIX = "Async agent launched successfully"
RESUME_HOOK_NAME = "SessionStart:resume"
TOOL_USE_ID_TAG_PATTERN = re.compile(r"<tool-use-id>(.*?)</tool-use-id>", re.DOTALL)
TOOL_ERROR_EVENT = "tool.error"
SUBAGENT_COMPLETED_EVENT = "subagent.completed"
QUOTA_EXHAUSTED_EVENT = "quota.exhausted"
RATE_LIMIT_ERROR_KIND = "rate_limit"
API_ERROR_FLAG_KEY = "isApiErrorMessage"
API_ERROR_KIND_KEY = "error"
API_ERROR_STATUS_KEY = "apiErrorStatus"
REJECT_DECISION = "reject"
HOOK_DENIAL_PATTERN = re.compile(r"PreToolUse:[^ ]+ hook error:")
DENIAL_TEXT_PREFIXES = (
    "Permission for this action was denied",
    "Permission for this command was denied",
    "The user doesn't want to proceed with this tool use",
    "[Tool call interrupted:",
)


class ConversionState:
    """State shared by the record converters during one conversion."""

    def __init__(self, max_text):
        self.max_text = max_text
        self.agent_tool_use_ids = set()
        self.tool_names = {}


def truncate(text, max_text):
    return text[:max_text]


def dict_or_empty(value):
    # A null or non-object field is malformed input; read it as absent.
    return value if isinstance(value, dict) else {}


def id_key(value):
    # Only string ids are tracked; a non-string id is unhashable or unmatched
    # data and must never be stored in or looked up in an id set or map.
    return value if isinstance(value, str) else None


def extract_tool_use_id_tag(text):
    match = TOOL_USE_ID_TAG_PATTERN.search(text)
    return match.group(1) if match else None


def flatten_tool_result_content(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        text_blocks = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text", ""), str)
        ]
        return "\n".join(text_blocks)
    return ""


def is_denial_text(text):
    if HOOK_DENIAL_PATTERN.match(text):
        return True
    return text.startswith(DENIAL_TEXT_PREFIXES)


def is_denial_record(record, flattened_text):
    if record.get("toolDenialKind") is not None:
        return True
    decision = record.get("permissionDecision")
    if isinstance(decision, dict) and decision.get("decision") == REJECT_DECISION:
        return True
    return is_denial_text(flattened_text)


def convert_user_string_content(text, ts, state):
    if text.startswith(TASK_NOTIFICATION_PREFIX):
        event = {
            "ts": ts,
            "event": SUBAGENT_COMPLETED_EVENT,
            "tool_use_id": extract_tool_use_id_tag(text),
            "text": truncate(text, state.max_text),
        }
    else:
        event = {
            "ts": ts,
            "event": "user.message",
            "text": truncate(text, state.max_text),
        }
    return [event]


def convert_tool_result_block(block, record, state):
    ts = record.get("timestamp")
    tool_use_id = block.get("tool_use_id")
    key = id_key(tool_use_id)
    flattened_text = flatten_tool_result_content(block.get("content"))
    events = []
    if block.get("is_error") is True and not is_denial_record(record, flattened_text):
        events.append(
            {
                "ts": ts,
                "event": TOOL_ERROR_EVENT,
                "tool_use_id": tool_use_id,
                "tool": state.tool_names.get(key),
            }
        )
    if key is None or key not in state.agent_tool_use_ids:
        return events
    if flattened_text.startswith(LAUNCH_ACKNOWLEDGMENT_PREFIX):
        return events
    events.append(
        {
            "ts": ts,
            "event": SUBAGENT_COMPLETED_EVENT,
            "tool_use_id": tool_use_id,
            "text": truncate(flattened_text, state.max_text),
        }
    )
    return events


def convert_user_list_content(blocks, record, state):
    events = []
    for block in blocks:
        if not isinstance(block, dict) or block.get("type") != "tool_result":
            continue
        events.extend(convert_tool_result_block(block, record, state))
    return events


def convert_user_record(record, state):
    if record.get("isCompactSummary"):
        return []
    ts = record.get("timestamp")
    content = dict_or_empty(record.get("message")).get("content")
    if isinstance(content, str):
        return convert_user_string_content(content, ts, state)
    if isinstance(content, list):
        return convert_user_list_content(content, record, state)
    return []


def convert_tool_use_block(block, ts, agent_tool_use_ids):
    name = block.get("name")
    input_ = block.get("input")
    if not isinstance(input_, dict):
        input_ = {}
    if name == "Skill":
        skill_name = input_.get("skill")
        return {"ts": ts, "event": "skill.invoked", "skill": skill_name}
    if name == "Agent":
        tool_use_id = block.get("id")
        agent_type = input_.get("subagent_type") or DEFAULT_AGENT_TYPE
        model_label = input_.get("model") or DEFAULT_MODEL_LABEL
        if id_key(tool_use_id) is not None:
            agent_tool_use_ids.add(tool_use_id)
        return {
            "ts": ts,
            "event": "subagent.started",
            "tool_use_id": tool_use_id,
            "agent_type": agent_type,
            "model": model_label,
        }
    return None


def is_rate_limit_api_error(record):
    return (
        record.get(API_ERROR_FLAG_KEY) is True
        and record.get(API_ERROR_KIND_KEY) == RATE_LIMIT_ERROR_KIND
    )


def convert_quota_exhausted(record):
    return {
        "ts": record.get("timestamp"),
        "event": QUOTA_EXHAUSTED_EVENT,
        "status": record.get(API_ERROR_STATUS_KEY),
    }


def convert_assistant_content(record, state):
    ts = record.get("timestamp")
    message = dict_or_empty(record.get("message"))
    model = message.get("model")
    content = message.get("content")
    if not isinstance(content, list):
        return []
    events = []
    for block in content:
        if not isinstance(block, dict):
            continue
        block_type = block.get("type")
        if block_type == "text":
            events.append(
                {
                    "ts": ts,
                    "event": "assistant.message",
                    "model": model,
                    "text": truncate(block.get("text", ""), state.max_text),
                }
            )
        elif block_type == "tool_use":
            if id_key(block.get("id")) is not None:
                state.tool_names[block.get("id")] = block.get("name")
            event = convert_tool_use_block(block, ts, state.agent_tool_use_ids)
            if event is not None:
                events.append(event)
    return events


def convert_assistant_record(record, state):
    events = convert_assistant_content(record, state)
    if is_rate_limit_api_error(record):
        events.append(convert_quota_exhausted(record))
    return events


def convert_system_record(record):
    if record.get("subtype") != "compact_boundary":
        return []
    trigger = dict_or_empty(record.get("compactMetadata")).get("trigger")
    return [
        {
            "ts": record.get("timestamp"),
            "event": "session.compacted",
            "trigger": trigger,
        }
    ]


def is_resume_attachment(record):
    if record.get("type") != "attachment":
        return False
    attachment = record.get("attachment")
    if not isinstance(attachment, dict):
        return False
    return attachment.get("hookName") == RESUME_HOOK_NAME


def convert_typed_record(record, state):
    record_type = record.get("type")
    if record_type == "user":
        return convert_user_record(record, state)
    if record_type == "assistant":
        return convert_assistant_record(record, state)
    if record_type == "system":
        return convert_system_record(record)
    return []


def convert_records(records, max_text=DEFAULT_MAX_TEXT):
    events = []
    state = ConversionState(max_text)
    previous_was_resume = False
    for record in records:
        events.extend(convert_typed_record(record, state))
        is_resume = is_resume_attachment(record)
        if is_resume and not previous_was_resume:
            events.append({"ts": record.get("timestamp"), "event": "session.resumed"})
        previous_was_resume = is_resume
    return events


def read_records(path):
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(
                    "Malformed JSON on line {} of {}: {}".format(
                        line_number, path, exc
                    )
                ) from exc
    return records


def build_arg_parser():
    parser = argparse.ArgumentParser(
        description="Convert a Claude Code session transcript to events JSON Lines."
    )
    parser.add_argument("transcript", help="Path to the transcript JSON Lines file.")
    parser.add_argument("--out", help="Path to write events to (default: stdout).")
    parser.add_argument(
        "--max-text",
        type=int,
        default=DEFAULT_MAX_TEXT,
        help="Maximum characters kept per text field (default: {}).".format(
            DEFAULT_MAX_TEXT
        ),
    )
    return parser


def write_events(events, out_path):
    lines = [json.dumps(event) for event in events]
    output_text = "".join(line + "\n" for line in lines)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(output_text)
    else:
        sys.stdout.write(output_text)


def main(argv=None):
    args = build_arg_parser().parse_args(argv)
    records = read_records(args.transcript)
    events = convert_records(records, max_text=args.max_text)
    write_events(events, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
