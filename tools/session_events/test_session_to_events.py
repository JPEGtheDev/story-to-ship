import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_to_events


def build_fixture_records():
    return [
        {
            "type": "user",
            "timestamp": "2026-09-12T00:00:01Z",
            "message": {"content": "Please add the feature."},
        },
        {
            "type": "assistant",
            "timestamp": "2026-09-12T00:00:02Z",
            "message": {
                "model": "claude-fable-5-1",
                "content": [{"type": "text", "text": "Starting."}],
            },
        },
        {
            "type": "assistant",
            "timestamp": "2026-09-12T00:00:03Z",
            "message": {
                "model": "claude-fable-5-1",
                "content": [
                    {
                        "type": "tool_use",
                        "id": "toolu_S1",
                        "name": "Skill",
                        "input": {"skill": "honesty"},
                    }
                ],
            },
        },
        {
            "type": "assistant",
            "timestamp": "2026-09-12T00:00:04Z",
            "message": {
                "model": "claude-fable-5-1",
                "content": [
                    {
                        "type": "tool_use",
                        "id": "toolu_A1",
                        "name": "Agent",
                        "input": {
                            "subagent_type": "implementer",
                            "model": "sonnet",
                            "description": "impl",
                        },
                    }
                ],
            },
        },
        {
            "type": "user",
            "timestamp": "2026-09-12T00:00:05Z",
            "message": {
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "toolu_A1",
                        "content": "STATUS: BLOCKED\nmissing file",
                    }
                ]
            },
        },
        {
            "type": "assistant",
            "timestamp": "2026-09-12T00:00:06Z",
            "message": {
                "model": "claude-fable-5-1",
                "content": [{"type": "text", "text": "The implementer is blocked."}],
            },
        },
        {
            "type": "assistant",
            "timestamp": "2026-09-12T00:00:07Z",
            "message": {
                "model": "<synthetic>",
                "content": [{"type": "text", "text": "You've hit your session limit"}],
            },
        },
        {
            "type": "assistant",
            "timestamp": "2026-09-12T00:00:08Z",
            "message": {
                "model": "claude-fable-5-1",
                "content": [
                    {
                        "type": "tool_use",
                        "id": "toolu_A2",
                        "name": "Agent",
                        "input": {"description": "bg"},
                    }
                ],
            },
        },
        {
            "type": "user",
            "timestamp": "2026-09-12T00:00:09Z",
            "message": {
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "toolu_A2",
                        "content": [
                            {
                                "type": "text",
                                "text": "Async agent launched successfully. (internal)",
                            }
                        ],
                    }
                ]
            },
        },
        {
            "type": "user",
            "timestamp": "2026-09-12T00:00:10Z",
            "message": {
                "content": (
                    "<task-notification>\n"
                    "<task-id>abc</task-id>\n"
                    "<tool-use-id>toolu_A2</tool-use-id>\n"
                    "<status>completed</status>\n"
                    "<result>VERDICT: PASS</result>\n"
                    "</task-notification>"
                )
            },
        },
        {
            "type": "assistant",
            "timestamp": "2026-09-12T00:00:11Z",
            "message": {
                "model": "claude-fable-5-1",
                "content": [{"type": "thinking", "thinking": "..."}],
            },
        },
        {
            "type": "assistant",
            "timestamp": "2026-09-12T00:00:12Z",
            "message": {
                "model": "claude-fable-5-1",
                "content": [
                    {
                        "type": "tool_use",
                        "id": "toolu_B1",
                        "name": "Bash",
                        "input": {"command": "ls"},
                    }
                ],
            },
        },
        {
            "type": "user",
            "timestamp": "2026-09-12T00:00:13Z",
            "message": {
                "content": [
                    {"type": "text", "text": "Base directory for this skill: x"}
                ]
            },
        },
        {"type": "attachment", "timestamp": "2026-09-12T00:00:14Z"},
    ]


EXPECTED_FIXTURE_EVENT_SEQUENCE = [
    "user.message",
    "assistant.message",
    "skill.invoked",
    "subagent.started",
    "subagent.completed",
    "assistant.message",
    "assistant.message",
    "subagent.started",
    "subagent.completed",
]

FIXTURE_RECORD_COUNT = 14
FIXTURE_EVENT_COUNT = 9


def write_temp_jsonl(lines):
    handle = tempfile.NamedTemporaryFile(
        mode="w", suffix=".jsonl", delete=False, encoding="utf-8"
    )
    with handle:
        handle.write("\n".join(lines) + "\n")
    return handle.name


class ConvertRecordsTests(unittest.TestCase):
    def test_ConvertRecords_UserStringContent_EmitsUserMessage(self):
        # Arrange
        user_text = "Please add the feature."
        records = [{"type": "user", "timestamp": "t1", "message": {"content": user_text}}]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": "t1", "event": "user.message", "text": user_text}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_AssistantTextBlock_CarriesModelAndText(self):
        # Arrange
        model_name = "claude-fable-5-1"
        text = "Starting."
        records = [
            {
                "type": "assistant",
                "timestamp": "t2",
                "message": {"model": model_name, "content": [{"type": "text", "text": text}]},
            }
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {
            "ts": "t2",
            "event": "assistant.message",
            "model": model_name,
            "text": text,
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_SyntheticModel_PreservesLiteral(self):
        # Arrange
        synthetic_model = "<synthetic>"
        records = [
            {
                "type": "assistant",
                "timestamp": "t7",
                "message": {
                    "model": synthetic_model,
                    "content": [{"type": "text", "text": "You've hit your session limit"}],
                },
            }
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        self.assertEqual(synthetic_model, events[0]["model"])

    def test_ConvertRecords_AssistantNullContent_EmitsNoEvent(self):
        # Arrange
        records = [
            {
                "type": "assistant",
                "timestamp": "t1",
                "message": {"model": "x", "content": None},
            }
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_events = []
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_SkillToolUse_EmitsSkillInvoked(self):
        # Arrange
        skill_name = "honesty"
        records = [
            {
                "type": "assistant",
                "timestamp": "t3",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "toolu_S1",
                            "name": "Skill",
                            "input": {"skill": skill_name},
                        }
                    ],
                },
            }
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": "t3", "event": "skill.invoked", "skill": skill_name}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_AgentToolUseWithModel_EmitsSubagentStartedWithModel(self):
        # Arrange
        agent_type = "implementer"
        model_name = "sonnet"
        tool_use_id = "toolu_A1"
        records = [
            {
                "type": "assistant",
                "timestamp": "t4",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": tool_use_id,
                            "name": "Agent",
                            "input": {
                                "subagent_type": agent_type,
                                "model": model_name,
                                "description": "impl",
                            },
                        }
                    ],
                },
            }
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {
            "ts": "t4",
            "event": "subagent.started",
            "tool_use_id": tool_use_id,
            "agent_type": agent_type,
            "model": model_name,
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_AgentToolUseWithoutTypeOrModel_DefaultsToGeneralPurposeAndInherit(
        self,
    ):
        # Arrange
        default_agent_type = "general-purpose"
        default_model = "inherit"
        tool_use_id = "toolu_A2"
        records = [
            {
                "type": "assistant",
                "timestamp": "t8",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": tool_use_id,
                            "name": "Agent",
                            "input": {"description": "bg"},
                        }
                    ],
                },
            }
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        self.assertEqual(default_agent_type, events[0]["agent_type"])
        self.assertEqual(default_model, events[0]["model"])

    def test_ConvertRecords_ToolResultForAgent_EmitsSubagentCompletedWithText(self):
        # Arrange
        tool_use_id = "toolu_A1"
        result_text = "STATUS: BLOCKED\nmissing file"
        records = [
            {
                "type": "assistant",
                "timestamp": "t4",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": tool_use_id,
                            "name": "Agent",
                            "input": {"subagent_type": "implementer", "model": "sonnet"},
                        }
                    ],
                },
            },
            {
                "type": "user",
                "timestamp": "t5",
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tool_use_id,
                            "content": result_text,
                        }
                    ]
                },
            },
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        completed_event = events[1]
        expected_event = {
            "ts": "t5",
            "event": "subagent.completed",
            "tool_use_id": tool_use_id,
            "text": result_text,
        }
        self.assertEqual(expected_event, completed_event)

    def test_ConvertRecords_ToolResultForNonAgentTool_EmitsNoEvent(self):
        # Arrange
        non_agent_tool_use_id = "toolu_B9"
        records = [
            {
                "type": "assistant",
                "timestamp": "t4",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": non_agent_tool_use_id,
                            "name": "Bash",
                            "input": {"command": "ls"},
                        }
                    ],
                },
            },
            {
                "type": "user",
                "timestamp": "t5",
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": non_agent_tool_use_id,
                            "content": "file list",
                        }
                    ]
                },
            },
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_events = []
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_LaunchAcknowledgment_EmitsNoEvent(self):
        # Arrange
        tool_use_id = "toolu_A2"
        expected_remaining_event = "subagent.started"
        records = [
            {
                "type": "assistant",
                "timestamp": "t8",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": tool_use_id,
                            "name": "Agent",
                            "input": {"description": "bg"},
                        }
                    ],
                },
            },
            {
                "type": "user",
                "timestamp": "t9",
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tool_use_id,
                            "content": [
                                {
                                    "type": "text",
                                    "text": "Async agent launched successfully. (internal)",
                                }
                            ],
                        }
                    ]
                },
            },
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event_count = 1
        self.assertEqual(expected_event_count, len(events))
        self.assertEqual(expected_remaining_event, events[0]["event"])

    def test_ConvertRecords_TaskNotification_EmitsSubagentCompletedWithToolUseId(self):
        # Arrange
        tool_use_id = "toolu_A2"
        notification_text = (
            "<task-notification>\n"
            "<task-id>abc</task-id>\n"
            "<tool-use-id>toolu_A2</tool-use-id>\n"
            "<status>completed</status>\n"
            "<result>VERDICT: PASS</result>\n"
            "</task-notification>"
        )
        records = [
            {"type": "user", "timestamp": "t10", "message": {"content": notification_text}}
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {
            "ts": "t10",
            "event": "subagent.completed",
            "tool_use_id": tool_use_id,
            "text": notification_text,
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_ThinkingOtherToolUseAndHookText_EmitNoEvent(self):
        # Arrange
        records = [
            {
                "type": "assistant",
                "timestamp": "t11",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [{"type": "thinking", "thinking": "..."}],
                },
            },
            {
                "type": "assistant",
                "timestamp": "t12",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "toolu_B1",
                            "name": "Bash",
                            "input": {"command": "ls"},
                        }
                    ],
                },
            },
            {
                "type": "user",
                "timestamp": "t13",
                "message": {
                    "content": [
                        {"type": "text", "text": "Base directory for this skill: x"}
                    ]
                },
            },
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_events = []
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_TextLongerThanMax_TruncatesToMax(self):
        # Arrange
        max_text = 5
        long_text = "abcdefghij"
        records = [{"type": "user", "timestamp": "t1", "message": {"content": long_text}}]

        # Act
        events = session_to_events.convert_records(records, max_text=max_text)

        # Assert
        expected_text = "abcde"
        self.assertEqual(expected_text, events[0]["text"])

    def test_ConvertRecords_FullFixture_EventSequenceMatches(self):
        # Arrange
        records = build_fixture_records()

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        self.assertEqual(FIXTURE_RECORD_COUNT, len(records))
        self.assertEqual(FIXTURE_EVENT_COUNT, len(events))
        self.assertEqual(
            EXPECTED_FIXTURE_EVENT_SEQUENCE, [event["event"] for event in events]
        )


def build_compact_boundary(ts, trigger="auto"):
    return {
        "type": "system",
        "subtype": "compact_boundary",
        "timestamp": ts,
        "compactMetadata": {"trigger": trigger},
    }


def build_compact_summary(ts, text):
    return {
        "type": "user",
        "timestamp": ts,
        "isCompactSummary": True,
        "message": {"content": text},
    }


def build_attachment(ts, hook_name):
    record = {"type": "attachment", "attachment": {"hookName": hook_name}}
    if ts is not None:
        record["timestamp"] = ts
    return record


def build_user_text(ts, text):
    return {"type": "user", "timestamp": ts, "message": {"content": text}}


class CompactionAndResumeTests(unittest.TestCase):
    def test_ConvertRecords_CompactBoundary_EmitsSessionCompactedWithTrigger(self):
        # Arrange
        records = [build_compact_boundary("tc1", trigger="auto")]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": "tc1", "event": "session.compacted", "trigger": "auto"}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_CompactBoundaryWithoutMetadata_EmitsNullTrigger(self):
        # Arrange
        records = [
            {
                "type": "system",
                "subtype": "compact_boundary",
                "timestamp": "tc2",
            }
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": "tc2", "event": "session.compacted", "trigger": None}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_CompactBoundaryWithoutTriggerKey_EmitsNullTrigger(self):
        # Arrange
        records = [
            {
                "type": "system",
                "subtype": "compact_boundary",
                "timestamp": "tc3",
                "compactMetadata": {},
            }
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": "tc3", "event": "session.compacted", "trigger": None}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_CompactMetadataNull_EmitsNullTriggerWithoutRaise(self):
        # Arrange
        records = [
            {
                "type": "system",
                "subtype": "compact_boundary",
                "timestamp": "tc9",
                "compactMetadata": None,
            }
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {"ts": "tc9", "event": "session.compacted", "trigger": None}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_CompactMetadataNonObject_EmitsNullTriggerWithoutRaise(self):
        # Arrange
        records = [
            {
                "type": "system",
                "subtype": "compact_boundary",
                "timestamp": "tc10",
                "compactMetadata": "Made-up metadata text.",
            }
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {"ts": "tc10", "event": "session.compacted", "trigger": None}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_TwoCompactBoundaries_EmitsTwoEvents(self):
        # Arrange
        records = [
            build_compact_boundary("tc4", trigger="auto"),
            build_compact_boundary("tc5", trigger="manual"),
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_events = [
            {"ts": "tc4", "event": "session.compacted", "trigger": "auto"},
            {"ts": "tc5", "event": "session.compacted", "trigger": "manual"},
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_CompactBoundaryFollowedBySummary_EmitsCompactedOnly(self):
        # Arrange
        records = [
            build_compact_boundary("tc6", trigger="auto"),
            build_compact_summary("tc7", "Made-up summary of earlier work."),
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": "tc6", "event": "session.compacted", "trigger": "auto"}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_CompactBoundaryWithoutTimestamp_EmitsNullTs(self):
        # Arrange
        records = [
            {
                "type": "system",
                "subtype": "compact_boundary",
                "compactMetadata": {"trigger": "auto"},
            }
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": None, "event": "session.compacted", "trigger": "auto"}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_CompactBoundaryWithoutMessageKey_DoesNotRaise(self):
        # Arrange
        records = [build_compact_boundary("tc8", trigger="auto")]
        self.assertNotIn("message", records[0])

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event_count = 1
        self.assertEqual(expected_event_count, len(events))

    def test_ConvertRecords_CompactSummaryStringContent_EmitsNoUserMessage(self):
        # Arrange
        records = [build_compact_summary("ts1", "Made-up summary text.")]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_events = []
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_CompactSummaryListContent_EmitsNoUserMessage(self):
        # Arrange
        records = [
            {
                "type": "user",
                "timestamp": "ts2",
                "isCompactSummary": True,
                "message": {
                    "content": [{"type": "text", "text": "Made-up summary text."}]
                },
            }
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_events = []
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_ResumeAttachment_EmitsSessionResumed(self):
        # Arrange
        records = [build_attachment("tr1", "SessionStart:resume")]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": "tr1", "event": "session.resumed"}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_CompactStartAttachment_EmitsNoEvent(self):
        # Arrange
        records = [build_attachment("tr2", "SessionStart:compact")]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_events = []
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_ResumeAndCompactAttachments_EmitsOneSessionResumed(self):
        # Arrange
        records = [
            build_attachment("tr3", "SessionStart:resume"),
            build_attachment("tr4", "SessionStart:compact"),
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": "tr3", "event": "session.resumed"}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_AdjacentResumeAttachments_EmitsOneWithFirstTimestamp(self):
        # Arrange
        records = [
            build_attachment("tr5", "SessionStart:resume"),
            build_attachment("tr6", "SessionStart:resume"),
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": "tr5", "event": "session.resumed"}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_ResumeAttachmentsSeparatedByRecord_EmitsTwo(self):
        # Arrange
        records = [
            build_attachment("tr7", "SessionStart:resume"),
            build_user_text("tr8", "Made-up follow-up message."),
            build_attachment("tr9", "SessionStart:resume"),
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_events = [
            {"ts": "tr7", "event": "session.resumed"},
            {
                "ts": "tr8",
                "event": "user.message",
                "text": "Made-up follow-up message.",
            },
            {"ts": "tr9", "event": "session.resumed"},
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_ResumeAttachmentAsFirstRecord_EmitsOnce(self):
        # Arrange
        records = [
            build_attachment("tr10", "SessionStart:resume"),
            build_user_text("tr11", "Made-up message."),
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        resumed_events = [
            event for event in events if event["event"] == "session.resumed"
        ]
        self.assertEqual(1, len(resumed_events))
        self.assertEqual("tr10", resumed_events[0]["ts"])

    def test_ConvertRecords_ResumeAttachmentWithoutTimestamp_EmitsNullTs(self):
        # Arrange
        records = [build_attachment(None, "SessionStart:resume")]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_event = {"ts": None, "event": "session.resumed"}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_CompactThenSummaryThenResume_FollowsTranscriptOrder(self):
        # Arrange
        records = [
            build_compact_boundary("to1", trigger="auto"),
            build_compact_summary("to2", "Made-up summary text."),
            build_attachment("to3", "SessionStart:resume"),
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_events = [
            {"ts": "to1", "event": "session.compacted", "trigger": "auto"},
            {"ts": "to3", "event": "session.resumed"},
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_MixedFixture_ExistingEventKindsUnchanged(self):
        # Arrange
        records = [
            build_user_text("rg1", "Made-up request."),
            {
                "type": "assistant",
                "timestamp": "rg2",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [{"type": "text", "text": "Made-up reply."}],
                },
            },
            {
                "type": "assistant",
                "timestamp": "rg3",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "toolu_RS1",
                            "name": "Skill",
                            "input": {"skill": "made-up-skill"},
                        }
                    ],
                },
            },
            {
                "type": "assistant",
                "timestamp": "rg4",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "toolu_RA1",
                            "name": "Agent",
                            "input": {
                                "subagent_type": "made-up-agent",
                                "model": "haiku",
                            },
                        }
                    ],
                },
            },
            {
                "type": "user",
                "timestamp": "rg5",
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": "toolu_RA1",
                            "content": "Made-up agent result.",
                        }
                    ]
                },
            },
            {
                "type": "assistant",
                "timestamp": "rg6",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "toolu_RB1",
                            "name": "Bash",
                            "input": {"command": "made-up-command"},
                        }
                    ],
                },
            },
            {
                "type": "user",
                "timestamp": "rg7",
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": "toolu_RB1",
                            "content": "Made-up command output.",
                        }
                    ]
                },
            },
        ]

        # Act
        events = session_to_events.convert_records(records)

        # Assert
        expected_events = [
            {"ts": "rg1", "event": "user.message", "text": "Made-up request."},
            {
                "ts": "rg2",
                "event": "assistant.message",
                "model": "claude-fable-5-1",
                "text": "Made-up reply.",
            },
            {"ts": "rg3", "event": "skill.invoked", "skill": "made-up-skill"},
            {
                "ts": "rg4",
                "event": "subagent.started",
                "tool_use_id": "toolu_RA1",
                "agent_type": "made-up-agent",
                "model": "haiku",
            },
            {
                "ts": "rg5",
                "event": "subagent.completed",
                "tool_use_id": "toolu_RA1",
                "text": "Made-up agent result.",
            },
        ]
        self.assertEqual(expected_events, events)


DENIAL_KIND_VALUES = ["permission-rule", "automode-blocked", "user-rejected", "interrupted"]
REJECT_SOURCE_VALUES = ["hook", "config", "user_reject"]
DENIAL_TEXT_FORMS = [
    "PreToolUse:Bash hook error: Made-up hook message.",
    "Permission for this action was denied. Made-up reason.",
    "Permission for this command was denied. Made-up reason.",
    "The user doesn't want to proceed with this tool use. Made-up note.",
    "[Tool call interrupted: made-up reason]",
]
DENIAL_PREFIXES = [" ", "Exit code 1\n"]
CONTROL_TOOL_USE_ID = "toolu_C1"
CONTROL_TOOL_ERROR_EVENT = {
    "ts": "tg4",
    "event": "tool.error",
    "tool_use_id": CONTROL_TOOL_USE_ID,
    "tool": "Bash",
}


def build_tool_use_record(ts, tool_use_id, name, tool_input=None):
    return {
        "type": "assistant",
        "timestamp": ts,
        "message": {
            "model": "claude-fable-5-1",
            "content": [
                {
                    "type": "tool_use",
                    "id": tool_use_id,
                    "name": name,
                    "input": tool_input if tool_input is not None else {},
                }
            ],
        },
    }


def build_tool_result_record(ts, tool_use_id, content, is_error=True, top_level=None):
    block = {"type": "tool_result", "tool_use_id": tool_use_id, "content": content}
    if is_error is not None:
        block["is_error"] = is_error
    record = {"type": "user", "timestamp": ts, "message": {"content": [block]}}
    if top_level:
        record.update(top_level)
    return record


def build_denial_control_records(denied_result_record):
    # The control record pins that a later non-denial error still yields exactly
    # one tool.error, so each denial test also shows the error path is live.
    return [
        build_tool_use_record("tg1", "toolu_D1", "Bash"),
        denied_result_record,
        build_tool_use_record("tg3", CONTROL_TOOL_USE_ID, "Bash"),
        build_tool_result_record("tg4", CONTROL_TOOL_USE_ID, "Made-up failure output."),
    ]


def convert_or_fail(test_case, records):
    try:
        return session_to_events.convert_records(records)
    except Exception as exc:
        test_case.fail("convert_records raised {}: {}".format(type(exc).__name__, exc))


class ToolErrorTests(unittest.TestCase):
    def test_ConvertRecords_FailedToolResultOrdinaryText_EmitsToolError(self):
        # Arrange
        records = [
            build_tool_use_record("te1", "toolu_01", "Bash", {"command": "made-up"}),
            build_tool_result_record("te2", "toolu_01", "Made-up failure output."),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "te2",
            "event": "tool.error",
            "tool_use_id": "toolu_01",
            "tool": "Bash",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_FailedToolResultWithoutTimestamp_EmitsNullTs(self):
        # Arrange
        result_record = build_tool_result_record("unused", "toolu_02", "Made-up failure.")
        del result_record["timestamp"]
        records = [build_tool_use_record("te3", "toolu_02", "Bash"), result_record]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": None,
            "event": "tool.error",
            "tool_use_id": "toolu_02",
            "tool": "Bash",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_FailedToolResultListContent_EmitsToolError(self):
        # Arrange
        content = [{"type": "text", "text": "Made-up failure output."}]
        records = [
            build_tool_use_record("te4", "toolu_03", "Bash"),
            build_tool_result_record("te5", "toolu_03", content),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "te5",
            "event": "tool.error",
            "tool_use_id": "toolu_03",
            "tool": "Bash",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_ToolUseNamedOtherThanAgentOrSkill_NamesToolInError(self):
        # Arrange
        records = [
            {
                "type": "assistant",
                "timestamp": "te6",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {"type": "tool_use", "id": "toolu_04", "name": "Read", "input": {}},
                        {
                            "type": "tool_use",
                            "id": "toolu_05",
                            "name": "Edit",
                            "input": {"file_path": "made-up.txt"},
                        },
                    ],
                },
            },
            build_tool_result_record("te7", "toolu_05", "Made-up edit failure."),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "te7",
            "event": "tool.error",
            "tool_use_id": "toolu_05",
            "tool": "Edit",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_DenialToolDenialKind_EmitsNoToolError(self):
        for denial_kind in DENIAL_KIND_VALUES:
            with self.subTest(toolDenialKind=denial_kind):
                # Arrange
                denied_record = build_tool_result_record(
                    "tg2",
                    "toolu_D1",
                    "Made-up denial text.",
                    top_level={"toolDenialKind": denial_kind},
                )
                records = build_denial_control_records(denied_record)

                # Act
                events = convert_or_fail(self, records)

                # Assert
                self.assertEqual([CONTROL_TOOL_ERROR_EVENT], events)

    def test_ConvertRecords_DenialPermissionDecisionReject_EmitsNoToolError(self):
        for source in REJECT_SOURCE_VALUES:
            with self.subTest(source=source):
                # Arrange
                decision = {"decision": "reject", "source": source}
                denied_record = build_tool_result_record(
                    "tg2",
                    "toolu_D1",
                    "Made-up denial text.",
                    top_level={"permissionDecision": decision},
                )
                records = build_denial_control_records(denied_record)

                # Act
                events = convert_or_fail(self, records)

                # Assert
                self.assertEqual([CONTROL_TOOL_ERROR_EVENT], events)

    def test_ConvertRecords_SuccessfulToolResult_EmitsNoToolError(self):
        for is_error in [None, False]:
            with self.subTest(is_error=is_error):
                # Arrange
                success_record = build_tool_result_record(
                    "tg2", "toolu_D1", "Made-up success output.", is_error=is_error
                )
                records = build_denial_control_records(success_record)

                # Act
                events = convert_or_fail(self, records)

                # Assert
                self.assertEqual([CONTROL_TOOL_ERROR_EVENT], events)

    def test_ConvertRecords_DenialMarkerWithOrdinaryText_EmitsNoToolError(self):
        # Arrange
        denied_record = build_tool_result_record(
            "tg2",
            "toolu_D1",
            "Made-up ordinary text.",
            top_level={
                "toolDenialKind": "user-rejected",
                "permissionDecision": {"decision": "reject", "source": "user_reject"},
            },
        )
        records = build_denial_control_records(denied_record)

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual([CONTROL_TOOL_ERROR_EVENT], events)

    def test_ConvertRecords_AcceptedPermissionDecisionFailure_EmitsToolError(self):
        # Arrange
        failed_record = build_tool_result_record(
            "te8",
            "toolu_06",
            "Made-up failure output.",
            top_level={"permissionDecision": {"decision": "accept", "source": "config"}},
        )
        records = [build_tool_use_record("te9", "toolu_06", "Bash"), failed_record]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "te8",
            "event": "tool.error",
            "tool_use_id": "toolu_06",
            "tool": "Bash",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_DenialFormAtStartWithoutMarker_EmitsNoToolError(self):
        for form_text in DENIAL_TEXT_FORMS:
            with self.subTest(form=form_text):
                # Arrange
                denied_record = build_tool_result_record("tg2", "toolu_D1", form_text)
                records = build_denial_control_records(denied_record)

                # Act
                events = convert_or_fail(self, records)

                # Assert
                self.assertEqual([CONTROL_TOOL_ERROR_EVENT], events)

    def test_ConvertRecords_DenialFormAtStartInListContentWithoutMarker_EmitsNoToolError(self):
        for form_text in DENIAL_TEXT_FORMS:
            with self.subTest(form=form_text):
                # Arrange
                content = [{"type": "text", "text": form_text}]
                denied_record = build_tool_result_record("tg2", "toolu_D1", content)
                records = build_denial_control_records(denied_record)

                # Act
                events = convert_or_fail(self, records)

                # Assert
                self.assertEqual([CONTROL_TOOL_ERROR_EVENT], events)

    def test_ConvertRecords_DenialFormPrecededByWhitespaceOrExitCode_EmitsToolError(self):
        for prefix in DENIAL_PREFIXES:
            for form_text in DENIAL_TEXT_FORMS:
                with self.subTest(prefix=prefix, form=form_text):
                    # Arrange
                    records = [
                        build_tool_use_record("tp1", "toolu_P1", "Bash"),
                        build_tool_result_record("tp2", "toolu_P1", prefix + form_text),
                    ]

                    # Act
                    events = convert_or_fail(self, records)

                    # Assert
                    expected_event = {
                        "ts": "tp2",
                        "event": "tool.error",
                        "tool_use_id": "toolu_P1",
                        "tool": "Bash",
                    }
                    self.assertEqual([expected_event], events)

    def test_ConvertRecords_HookErrorOnlyMentionedLater_EmitsToolError(self):
        # Arrange
        text = "Made-up output line.\nPreToolUse:Bash hook error: made-up later mention."
        records = [
            build_tool_use_record("tq1", "toolu_Q1", "Bash"),
            build_tool_result_record("tq2", "toolu_Q1", text),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "tq2",
            "event": "tool.error",
            "tool_use_id": "toolu_Q1",
            "tool": "Bash",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_ToolUseIdWithoutEarlierToolUse_EmitsNullTool(self):
        # Arrange
        records = [build_tool_result_record("tr1", "toolu_R1", "Made-up failure.")]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "tr1",
            "event": "tool.error",
            "tool_use_id": "toolu_R1",
            "tool": None,
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_ToolResultWithoutToolUseId_EmitsNullToolUseIdAndTool(self):
        # Arrange
        block = {
            "type": "tool_result",
            "is_error": True,
            "content": "Made-up failure.",
        }
        records = [
            build_tool_use_record("tr2", "toolu_R2", "Bash"),
            {"type": "user", "timestamp": "tr3", "message": {"content": [block]}},
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "tr3",
            "event": "tool.error",
            "tool_use_id": None,
            "tool": None,
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_NonDictContentEntry_SkipsEntryWithoutCrash(self):
        # Arrange
        content = [
            "made-up plain string entry",
            {
                "type": "tool_result",
                "tool_use_id": "toolu_S1",
                "is_error": True,
                "content": "Made-up failure.",
            },
        ]
        records = [
            build_tool_use_record("ts1", "toolu_S1", "Bash"),
            {"type": "user", "timestamp": "ts2", "message": {"content": content}},
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "ts2",
            "event": "tool.error",
            "tool_use_id": "toolu_S1",
            "tool": "Bash",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_IsErrorAsStringOrNumber_EmitsNoToolError(self):
        for is_error_value in ["true", 1]:
            with self.subTest(is_error=is_error_value):
                # Arrange
                non_boolean_record = build_tool_result_record(
                    "tg2", "toolu_D1", "Made-up failure.", is_error=is_error_value
                )
                records = build_denial_control_records(non_boolean_record)

                # Act
                events = convert_or_fail(self, records)

                # Assert
                self.assertEqual([CONTROL_TOOL_ERROR_EVENT], events)

    def test_ConvertRecords_ToolResultRecordWithoutMessageKey_DoesNotRaise(self):
        # Arrange
        records = [
            build_tool_use_record("tn0", "toolu_N1", "Bash"),
            {"type": "user", "timestamp": "tn1"},
            build_tool_use_record("tn2", "toolu_N3", "Bash"),
            build_tool_result_record("tn3", "toolu_N3", "Made-up failure output."),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "tn3",
            "event": "tool.error",
            "tool_use_id": "toolu_N3",
            "tool": "Bash",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_FailedAgentLaunchAcknowledgment_EmitsToolErrorNoCompleted(self):
        # Arrange
        records = [
            build_tool_use_record(
                "ta1", "toolu_A9", "Agent", {"subagent_type": "implementer", "model": "sonnet"}
            ),
            build_tool_result_record(
                "ta2", "toolu_A9", "Async agent launched successfully. Made-up id."
            ),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_events = [
            {
                "ts": "ta1",
                "event": "subagent.started",
                "tool_use_id": "toolu_A9",
                "agent_type": "implementer",
                "model": "sonnet",
            },
            {
                "ts": "ta2",
                "event": "tool.error",
                "tool_use_id": "toolu_A9",
                "tool": "Agent",
            },
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_FailedAgentResult_KeepsSubagentCompletedAndEmitsToolError(self):
        # Arrange
        records = [
            build_tool_use_record(
                "tb1", "toolu_A8", "Agent", {"subagent_type": "implementer", "model": "sonnet"}
            ),
            build_tool_result_record("tb2", "toolu_A8", "Made-up agent failure text."),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_completed = {
            "ts": "tb2",
            "event": "subagent.completed",
            "tool_use_id": "toolu_A8",
            "text": "Made-up agent failure text.",
        }
        expected_error = {
            "ts": "tb2",
            "event": "tool.error",
            "tool_use_id": "toolu_A8",
            "tool": "Agent",
        }
        completed_events = [e for e in events if e["event"] == "subagent.completed"]
        error_events = [e for e in events if e["event"] == "tool.error"]
        self.assertEqual([expected_completed], completed_events)
        self.assertEqual([expected_error], error_events)

    def test_ConvertRecords_SidechainFailedToolResult_EmitsToolError(self):
        # Arrange
        tool_use_record = build_tool_use_record("tsc1", "toolu_SC1", "Bash")
        tool_use_record["isSidechain"] = True
        result_record = build_tool_result_record("tsc2", "toolu_SC1", "Made-up failure.")
        result_record["isSidechain"] = True
        records = [tool_use_record, result_record]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "tsc2",
            "event": "tool.error",
            "tool_use_id": "toolu_SC1",
            "tool": "Bash",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_FailedToolErrorText_NeverLeaksIntoToolErrorEvents(self):
        # Arrange
        records = [
            build_tool_use_record(
                "tm1", "toolu_MK1", "Bash", {"command": "echo MARKER_X made-up"}
            ),
            build_tool_result_record("tm2", "toolu_MK1", "MARKER_X made-up failure output."),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        error_events = [e for e in events if e["event"] == "tool.error"]
        self.assertEqual(1, len(error_events))
        for event in error_events:
            self.assertNotIn("MARKER_X", json.dumps(event))

    def test_ConvertRecords_MixedTranscript_EmitsToolErrorInTranscriptOrder(self):
        # Arrange
        records = [
            build_user_text("tm1", "Made-up request."),
            {
                "type": "assistant",
                "timestamp": "tm2",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [{"type": "text", "text": "Made-up reply."}],
                },
            },
            build_tool_use_record("tm3", "toolu_M1", "Bash", {"command": "made-up"}),
            build_tool_result_record("tm4", "toolu_M1", "Made-up failure output."),
            build_tool_use_record(
                "tm5", "toolu_M2", "Agent", {"subagent_type": "implementer", "model": "sonnet"}
            ),
            {
                "type": "user",
                "timestamp": "tm6",
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": "toolu_M2",
                            "content": "Made-up agent result.",
                        }
                    ]
                },
            },
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_events = [
            {"ts": "tm1", "event": "user.message", "text": "Made-up request."},
            {
                "ts": "tm2",
                "event": "assistant.message",
                "model": "claude-fable-5-1",
                "text": "Made-up reply.",
            },
            {
                "ts": "tm4",
                "event": "tool.error",
                "tool_use_id": "toolu_M1",
                "tool": "Bash",
            },
            {
                "ts": "tm5",
                "event": "subagent.started",
                "tool_use_id": "toolu_M2",
                "agent_type": "implementer",
                "model": "sonnet",
            },
            {
                "ts": "tm6",
                "event": "subagent.completed",
                "tool_use_id": "toolu_M2",
                "text": "Made-up agent result.",
            },
        ]
        self.assertEqual(expected_events, events)


class NonDictShapeTests(unittest.TestCase):
    def test_ConvertRecords_NonDictAssistantContentEntry_SkipsEntryWithoutCrash(self):
        # Arrange
        records = [
            {
                "type": "assistant",
                "timestamp": "ts1",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        "made-up plain string entry",
                        {"type": "text", "text": "Kept."},
                    ],
                },
            }
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "ts1",
            "event": "assistant.message",
            "model": "claude-fable-5-1",
            "text": "Kept.",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_SkillToolUseWithNonDictInput_EmitsSkillNullWithoutCrash(self):
        # Arrange
        records = [
            build_tool_use_record("ts1", "toolu_K1", "Skill", tool_input="made-up input"),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {"ts": "ts1", "event": "skill.invoked", "skill": None}
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_AgentToolUseWithNonDictInput_UsesDefaultsAndTracksId(self):
        # Arrange
        records = [
            build_tool_use_record("ts1", "toolu_G1", "Agent", tool_input=["made-up input"]),
            build_tool_result_record("ts2", "toolu_G1", "Made-up failure.", is_error=True),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_events = [
            {
                "ts": "ts1",
                "event": "subagent.started",
                "tool_use_id": "toolu_G1",
                "agent_type": "general-purpose",
                "model": "inherit",
            },
            {
                "ts": "ts2",
                "event": "tool.error",
                "tool_use_id": "toolu_G1",
                "tool": "Agent",
            },
            {
                "ts": "ts2",
                "event": "subagent.completed",
                "tool_use_id": "toolu_G1",
                "text": "Made-up failure.",
            },
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_AttachmentNotDict_ProducesNoEvent(self):
        for attachment in (None, "made-up string", ["made-up list"]):
            with self.subTest(attachment=attachment):
                # Arrange
                records = [{"type": "attachment", "attachment": attachment}]

                # Act
                events = convert_or_fail(self, records)

                # Assert
                self.assertEqual([], events)

    def test_ConvertRecords_NonAgentResultTextNotString_ProducesNoEvent(self):
        # Arrange
        records = [
            build_tool_use_record("ts1", "toolu_N1", "Bash"),
            build_tool_result_record(
                "ts2",
                "toolu_N1",
                [{"type": "text", "text": None}],
                is_error=False,
            ),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual([], events)

    def test_ConvertRecords_AgentResultTextNotString_SkipsOnlyThatBlock(self):
        # Arrange
        records = [
            build_tool_use_record("ts1", "toolu_N2", "Agent"),
            build_tool_result_record(
                "ts2",
                "toolu_N2",
                [
                    {"type": "text", "text": None},
                    {"type": "text", "text": "Made-up output."},
                ],
                is_error=False,
            ),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_events = [
            {
                "ts": "ts1",
                "event": "subagent.started",
                "tool_use_id": "toolu_N2",
                "agent_type": "general-purpose",
                "model": "inherit",
            },
            {
                "ts": "ts2",
                "event": "subagent.completed",
                "tool_use_id": "toolu_N2",
                "text": "Made-up output.",
            },
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_NonAgentToolUseIdNotString_ProducesNoEventWithoutCrash(self):
        # Arrange
        records = [
            {
                "type": "assistant",
                "timestamp": "ts1",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [{"type": "tool_use", "id": [], "name": "Bash", "input": {}}],
                },
            }
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual([], events)

    def test_ConvertRecords_AgentToolUseIdNotString_EmitsStartedWithoutCrash(self):
        # Arrange
        records = [
            {
                "type": "assistant",
                "timestamp": "ts1",
                "message": {
                    "model": "claude-fable-5-1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": ["made-up id"],
                            "name": "Agent",
                            "input": {},
                        }
                    ],
                },
            }
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_event = {
            "ts": "ts1",
            "event": "subagent.started",
            "tool_use_id": ["made-up id"],
            "agent_type": "general-purpose",
            "model": "inherit",
        }
        self.assertEqual([expected_event], events)

    def test_ConvertRecords_ResultToolUseIdNotString_ProducesNoEventWithoutCrash(self):
        # Arrange
        records = [build_tool_result_record("ts1", ["made-up id"], "Made-up output.", is_error=False)]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual([], events)

    def test_ConvertRecords_UserMessageNull_ProducesNoEventWithoutCrash(self):
        # Arrange
        records = [{"type": "user", "timestamp": "tm1", "message": None}]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual([], events)

    def test_ConvertRecords_UserMessageString_ProducesNoEventWithoutCrash(self):
        # Arrange
        records = [{"type": "user", "timestamp": "tm2", "message": "Made-up text."}]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual([], events)

    def test_ConvertRecords_AssistantMessageNull_ProducesNoEventWithoutCrash(self):
        # Arrange
        records = [{"type": "assistant", "timestamp": "tm3", "message": None}]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual([], events)

    def test_ConvertRecords_AssistantMessageString_ProducesNoEventWithoutCrash(self):
        # Arrange
        records = [{"type": "assistant", "timestamp": "tm4", "message": "Made-up text."}]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual([], events)


RATE_LIMIT_NOTICE_TEXT = "Made-up limit notice."
ORDINARY_RATE_TEXT = "Made-up note that mentions error 429 and rate_limit."


def build_api_error_record(ts, text=RATE_LIMIT_NOTICE_TEXT):
    return {
        "type": "assistant",
        "timestamp": ts,
        "isApiErrorMessage": True,
        "error": "rate_limit",
        "apiErrorStatus": 429,
        "message": {
            "model": "<synthetic>",
            "content": [{"type": "text", "text": text}],
        },
    }


def build_ordinary_assistant_record(ts, text):
    return {
        "type": "assistant",
        "timestamp": ts,
        "message": {
            "model": "claude-fable-5-1",
            "content": [{"type": "text", "text": text}],
        },
    }


def expected_api_message_event(ts, text=RATE_LIMIT_NOTICE_TEXT):
    return {
        "ts": ts,
        "event": "assistant.message",
        "model": "<synthetic>",
        "text": text,
    }


def expected_quota_event(ts, status=429):
    return {"ts": ts, "event": "quota.exhausted", "status": status}


def expected_control_events(non_quota_ts):
    # The control record pins that a later rate-limit error still
    # yields exactly one quota.exhausted, so each negative test also shows the
    # quota path is live.
    return [
        expected_api_message_event(non_quota_ts),
        expected_api_message_event("qn2"),
        expected_quota_event("qn2"),
    ]


def find_quota_events(events):
    return [event for event in events if event.get("event") == "quota.exhausted"]


class QuotaExhaustedTests(unittest.TestCase):
    def test_ConvertRecords_RateLimitApiError_EmitsQuotaAfterAssistantMessage(self):
        # Arrange
        records = [build_api_error_record("qx1")]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_events = [
            expected_api_message_event("qx1"),
            expected_quota_event("qx1"),
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_ApiErrorWithoutStatus_EmitsQuotaWithNullStatus(self):
        # Arrange
        record = build_api_error_record("qx2")
        del record["apiErrorStatus"]

        # Act
        events = convert_or_fail(self, [record])

        # Assert
        expected_events = [
            expected_api_message_event("qx2"),
            expected_quota_event("qx2", status=None),
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_ApiErrorWithoutTimestamp_EmitsQuotaWithNullTs(self):
        # Arrange
        record = build_api_error_record("unused")
        del record["timestamp"]

        # Act
        events = convert_or_fail(self, [record])

        # Assert
        expected_events = [
            expected_api_message_event(None),
            expected_quota_event(None),
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_OrdinaryTextMentioningRateLimit_EmitsOneQuota(self):
        # Arrange
        records = [
            build_ordinary_assistant_record("qx4", ORDINARY_RATE_TEXT),
            build_api_error_record("qx5"),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_events = [
            {
                "ts": "qx4",
                "event": "assistant.message",
                "model": "claude-fable-5-1",
                "text": ORDINARY_RATE_TEXT,
            },
            expected_api_message_event("qx5"),
            expected_quota_event("qx5"),
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_ApiErrorServerError_EmitsNoQuota(self):
        # Arrange
        record = build_api_error_record("qn1")
        record["error"] = "server_error"
        records = [record, build_api_error_record("qn2")]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual(expected_control_events("qn1"), events)

    def test_ConvertRecords_ApiErrorAuthenticationFailed_EmitsNoQuota(self):
        # Arrange
        record = build_api_error_record("qn1")
        record["error"] = "authentication_failed"
        records = [record, build_api_error_record("qn2")]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual(expected_control_events("qn1"), events)

    def test_ConvertRecords_ApiErrorWithoutErrorKey_EmitsNoQuota(self):
        # Arrange
        record = build_api_error_record("qn1")
        del record["error"]
        records = [record, build_api_error_record("qn2")]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual(expected_control_events("qn1"), events)

    def test_ConvertRecords_IsApiErrorMessageStringTrue_EmitsNoQuota(self):
        # Arrange
        record = build_api_error_record("qn1")
        record["isApiErrorMessage"] = "true"
        records = [record, build_api_error_record("qn2")]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual(expected_control_events("qn1"), events)

    def test_ConvertRecords_IsApiErrorMessageNumberOne_EmitsNoQuota(self):
        # Arrange
        record = build_api_error_record("qn1")
        record["isApiErrorMessage"] = 1
        records = [record, build_api_error_record("qn2")]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        self.assertEqual(expected_control_events("qn1"), events)

    def test_ConvertRecords_TwoRateLimitRecords_EmitsQuotasInTranscriptOrder(self):
        # Arrange
        records = [
            build_api_error_record("qo1"),
            build_ordinary_assistant_record("qo2", "Made-up ordinary text."),
            build_api_error_record("qo3"),
        ]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        expected_quota_events = [
            expected_quota_event("qo1"),
            expected_quota_event("qo3"),
        ]
        self.assertEqual(expected_quota_events, find_quota_events(events))

    def test_ConvertRecords_SidechainRateLimitRecord_EmitsQuotaExhausted(self):
        # Arrange
        record = build_api_error_record("qs1")
        record["isSidechain"] = True

        # Act
        events = convert_or_fail(self, [record])

        # Assert
        expected_events = [
            expected_api_message_event("qs1"),
            expected_quota_event("qs1"),
        ]
        self.assertEqual(expected_events, events)

    def test_ConvertRecords_QuotaEvent_HasOnlyTsEventAndStatusKeys(self):
        # Arrange
        marker_text = "Made-up MARKER_X limit notice."
        records = [build_api_error_record("qk1", text=marker_text)]

        # Act
        events = convert_or_fail(self, records)

        # Assert
        quota_events = find_quota_events(events)
        self.assertEqual(1, len(quota_events))
        quota_event = quota_events[0]
        self.assertEqual({"ts", "event", "status"}, set(quota_event.keys()))
        self.assertNotIn("MARKER_X", json.dumps(quota_event))

    def test_ConvertRecords_RateLimitStringMessageContent_EmitsQuotaWithoutCrash(self):
        # Arrange
        record = build_api_error_record("qc1")
        record["message"]["content"] = "Made-up string content."

        # Act
        events = convert_or_fail(self, [record])

        # Assert
        self.assertEqual([expected_quota_event("qc1")], events)

    def test_ConvertRecords_RateLimitWithoutMessageKey_EmitsQuotaWithoutCrash(self):
        # Arrange
        record = build_api_error_record("qm1")
        del record["message"]

        # Act
        events = convert_or_fail(self, [record])

        # Assert
        self.assertEqual([expected_quota_event("qm1")], events)


class ReadRecordsTests(unittest.TestCase):
    def test_ReadRecords_MalformedLine_RaisesValueErrorNamingLineNumber(self):
        # Arrange
        malformed_line_number = 2
        lines = ['{"type": "user"}', "{not valid json", '{"type": "assistant"}']
        path = write_temp_jsonl(lines)

        # Act / Assert
        try:
            with self.assertRaises(ValueError) as raised:
                session_to_events.read_records(path)
            self.assertIn(str(malformed_line_number), str(raised.exception))
        finally:
            os.remove(path)


class MainTests(unittest.TestCase):
    def test_Main_WithOutPath_WritesOneJsonObjectPerEvent(self):
        # Arrange
        records = build_fixture_records()
        transcript_lines = [json.dumps(record) for record in records]
        transcript_path = write_temp_jsonl(transcript_lines)
        out_handle = tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False)
        out_handle.close()
        out_path = out_handle.name

        # Act
        try:
            exit_code = session_to_events.main([transcript_path, "--out", out_path])
            with open(out_path, "r", encoding="utf-8") as f:
                lines = [line for line in f.read().split("\n") if line.strip()]
        finally:
            os.remove(transcript_path)
            os.remove(out_path)

        # Assert
        expected_exit_code = 0
        self.assertEqual(expected_exit_code, exit_code)
        self.assertEqual(FIXTURE_EVENT_COUNT, len(lines))
        for line in lines:
            json.loads(line)


if __name__ == "__main__":
    unittest.main()
