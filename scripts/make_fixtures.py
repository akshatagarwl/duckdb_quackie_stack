#!/usr/bin/env python3
"""Write the synthetic Claude Code fixtures under test/data/claude/. No real log text."""
import json
import pathlib

SID = "11111111-2222-3333-4444-555555555555"
ROOT = pathlib.Path(__file__).resolve().parent.parent / "test" / "data" / "claude" / "proj"
N = [0]


def rec(type_, **kw):
    N[0] += 1
    out = {"type": type_, "uuid": f"u{N[0]:03d}", "parentUuid": f"u{N[0]-1:03d}",
           "timestamp": f"2026-01-01T00:{N[0] // 60:02d}:{N[0] % 60:02d}.000Z", "sessionId": SID, "isSidechain": False}
    out.update(kw)
    return out


def user(content, pid=None, origin=None, **kw):
    r = rec("user", message={"role": "user", "content": content}, **kw)
    if pid:
        r["promptId"] = pid
    if origin:
        r["origin"] = {"kind": origin}
    return r


def asst(mid, part, out=1, stop=None, **kw):
    return rec("assistant", message={"id": mid, "role": "assistant", "model": "model-x", "content": [part],
               "stop_reason": stop, "usage": {"input_tokens": 10 + out // 10, "output_tokens": out,
               "cache_read_input_tokens": 100, "cache_creation_input_tokens": 50}}, **kw)


def text(t):
    return {"type": "text", "text": t}


def call(cid, name, **inp):
    return {"type": "tool_use", "id": cid, "name": name, "input": inp}


def result(cid, content):
    return {"type": "tool_result", "tool_use_id": cid, "content": content, "is_error": False}


def att(type_, **kw):
    return rec("attachment", attachment={"type": type_, **kw})


def write(path, records, tail=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    path.write_text(body + tail, encoding="utf-8")


parent = [
    {"type": "mode", "mode": "normal", "sessionId": SID},
    {"type": "custom-title", "customTitle": "Fixture session", "sessionId": SID},
    att("prompt_snapshot", systemPrompt=["You are a test agent.", "Be brief é."]),
    att("skill_listing", content="- alpha: does a\n- beta: does b\n  continued\n"),
    user("Please **list** files 🦆", "p1", "human", cwd="/work/proj", gitBranch="main"),
    asst("msg_1", {"type": "thinking", "thinking": "I will look."}, out=5),
    asst("msg_1", text("# Plan\n\nI run **two** calls.\n\n- one\n- two\n\n|a|b|\n|-|-|\n|1|2|"), out=9),
    asst("msg_1", call("toolu_1", "Bash", command="ls", description="List files"), out=20),
    asst("msg_1", call("toolu_2", "Read", file_path="/x/a.txt"), out=21, stop="tool_use"),
    user([result("toolu_2", [text("picture:"), {"type": "image", "source": {"type": "base64", "data": "aGk="}}])], "p1"),
    user([result("toolu_1", "a.txt\nb.txt")], "p1"),
    asst("msg_2", call("toolu_agent", "Agent", description="Count", prompt="Count the files",
                       subagent_type="general-purpose"), out=30, stop="tool_use"),
    user([result("toolu_agent", "2 files")], "p1", toolUseResult={"agentId": "a1"}),
    asst("msg_2b", text("Done. Two files."), out=4, stop="end_turn"),
    user('Another Claude session sent a message:\n<cross-session-message from="x">hi from peer</cross-session-message>',
         "p2", "peer", isMeta=True),
    asst("msg_3", text("Reply to peer"), out=3),
    asst("msg_3", call("toolu_3", "Bash", command="sleep 1"), out=8, stop="tool_use"),
    user("<task-notification><task-id>z</task-id><summary>bg done</summary></task-notification>",
         "p3", "task-notification"),
    user([result("toolu_3", "late output")], "p3"),
    asst("msg_4", text("noted"), out=2, stop="end_turn"),
    rec("system", subtype="compact_boundary"),
    user("Summary of earlier work: files listed.", "p3", isCompactSummary=True),
    rec("mystery-record"),
    att("queued_command", prompt="also do X", origin={"kind": "human"}, commandMode="prompt"),
    asst("msg_5", text("ok X"), out=2, stop="end_turn"),
    att("total_tokens_reminder"),
    att("brand_new_attachment"),
]
write(ROOT / f"{SID}.jsonl", parent, tail='{"type":"user","uuid"')

sub = ROOT / SID / "subagents"
N[0] = 100
side = dict(isSidechain=True, agentId="a1")
write(sub / "agent-a1.jsonl", [
    user("Count the files", "s1", **side),
    asst("msg_s1", call("toolu_s1", "Bash", command="ls | wc -l"), out=6, stop="tool_use", **side),
    user([result("toolu_s1", "2")], "s1", **side),
    asst("msg_s2", call("toolu_s2", "Agent", description="Nested", prompt="Check"), out=6, **side),
    asst("msg_s3", text("2 files"), out=3, stop="end_turn", **side),
])
(sub / "agent-a1.meta.json").write_text(json.dumps(
    {"agentType": "general-purpose", "description": "Count files", "toolUseId": "toolu_agent", "spawnDepth": 1}))

# a nested agent: spawned by agent a1, stored under workflows/
N[0] = 200
side = dict(isSidechain=True, agentId="a3")
write(sub / "workflows" / "w1" / "agent-a3.jsonl",
      [user("Check", "n1", **side), asst("msg_n1", text("checked"), out=2, stop="end_turn", **side)])
(sub / "workflows" / "w1" / "agent-a3.meta.json").write_text(json.dumps(
    {"agentType": "general-purpose", "description": "Nested check", "toolUseId": "toolu_s2", "spawnDepth": 2}))
(sub / "workflows" / "w1" / "journal.jsonl").write_text('{"type":"started"}\n')

# harness errors: a separate session, so the fixture above keeps its byte offsets.
# Key names follow the harness; every value is invented.
SID = "22222222-3333-4444-5555-666666666666"
N[0] = 300
first = user("Run the check", "e1", "human")
api_err = asst("msg_e1", text("API Error: synthetic overload"), out=0, stop="stop_sequence",
               isApiErrorMessage=True, apiErrorStatus=529, apiErrorType="overloaded_error", apiErrorCode="E_SYN",
               error="overloaded")
api_err["message"]["model"] = "<synthetic>"
errors = [
    first,
    api_err,
    att("hook_blocking_error", hookName="PreToolUse:Bash", hookEvent="PreToolUse", toolUseID="toolu_e1",
        blockingError="blocked by the test hook"),
    att("hook_non_blocking_error", hookName="PostToolUse:Bash", hookEvent="PostToolUse", toolUseID="toolu_e2",
        command="check.sh", exitCode=2, stdout="", stderr="check.sh failed", durationMs=12),
    att("hook_cancelled", hookName="Stop", hookEvent="Stop", toolUseID="toolu_e3", command="slow.sh",
        durationMs=5001, timedOut=True, timeoutMs=5000),
    att("hook_cancelled", hookName="Stop", hookEvent="Stop", toolUseID="toolu_e4"),
    rec("system", subtype="model_refusal_fallback", level="warning", content="Refused; retried on model-y",
        isMeta=False, apiRefusalCategory="cat_a", apiRefusalExplanation="test", refusedUserMessageUuid="u301",
        retractedMessageUuids=[], originalModel="model-x", fallbackModel="model-y", requestId="req_1"),
    rec("system", subtype="model_refusal_no_fallback", level="warning", content="Refused; no fallback",
        isMeta=False, apiRefusalCategory="cat_b", apiRefusalExplanation="test", refusedUserMessageUuid="u301",
        retractedMessageUuids=[], originalModel="model-x", requestId="req_2"),
    rec("system", subtype="stop_hook_summary", hookErrors=["slow.sh failed"], failedHookErrorIndexes=[0],
        hookInfos=[], hookCount=1, hasOutput=False, preventedContinuation=False, stopReason="", toolUseID="toolu_e5",
        level="warning"),
    rec("system", subtype="informational", level="warning", content="A synthetic warning"),
    asst("msg_e2", text("Check done."), out=3, stop="end_turn"),
]
write(ROOT.parent / "errors" / f"{SID}.jsonl", errors)

# hook errors on a tool call: the error's toolUseID names a call in the same session
SID = "44444444-5555-6666-7777-888888888888"
N[0] = 400
write(ROOT.parent / "hooks" / f"{SID}.jsonl", [
    user("List the files", "h1", "human"),
    asst("msg_h1", call("toolu_h1", "Bash", command="ls"), out=5, stop="tool_use"),
    att("hook_blocking_error", hookName="PreToolUse:Bash", hookEvent="PreToolUse", toolUseID="toolu_h1",
        blockingError="blocked by the test hook"),
    att("hook_non_blocking_error", hookName="PostToolUse:Bash", hookEvent="PostToolUse", toolUseID="toolu_h1",
        command="check.sh", exitCode=1, stdout="", stderr="check.sh failed", durationMs=3),
    user([result("toolu_h1", "blocked")], "h1"),
    asst("msg_h2", text("The hook blocked it."), out=4, stop="end_turn"),
])

# raw records: lines the event reader skips, written byte for byte
REC = ROOT.parent / "records"
SID = "33333333-4444-5555-6666-777777777777"
raw = {
    f"{SID}.jsonl":  # a blank line, a \r\n line, a JSON array, a line that is not JSON
        b'{"type": "mode", "mode": "normal"}\n\n{"type": "attachment", "attachment": {"type": "date"}}\r\n'
        b'[1, 2]\nnot json\n',
    f"{SID}/subagents/helper-b.jsonl":  # no agent- prefix, and no final \n
        b'{"type": "summary"}\n{"type": "mystery"}',
    f"{SID}/subagents/agent-c.jsonl": b'{"type": "mode", "mode": "plan"}\n',
}
for name, body in raw.items():
    (REC / name).parent.mkdir(parents=True, exist_ok=True)
    (REC / name).write_bytes(body)

# invalid UTF-8: a write cut inside a multi-byte character. read_text refuses the file, so every
# macro fails on a glob that holds it. Its own folder, so no other test reads it.
BAD = ROOT.parent / "badutf8" / "55555555-6666-7777-8888-999999999999.jsonl"
BAD.parent.mkdir(parents=True, exist_ok=True)
BAD.write_bytes(b'{"type": "mode", "mode": "normal"}\n{"type": "custom-title", "customTitle": "caf\xc3')

# pi (pi-coding-agent) sessions: synthetic, key names from pi 1.7.0 docs/session-format.md and
# docs/message-types.md. Every value is invented.
PI = ROOT.parent.parent / "pi"
PI_SID = "01900000-0000-7000-8000-000000000001"
PI_N = [0]


def pi_rec(type_, parent="prev", **kw):
    PI_N[0] += 1
    out = {"type": type_, "id": f"e{PI_N[0]:07x}",
           "parentId": f"e{PI_N[0] - 1:07x}" if parent == "prev" else parent,
           "timestamp": f"2026-01-01T00:{PI_N[0] // 60:02d}:{PI_N[0] % 60:02d}.000Z"}
    out.update(kw)
    return out


def pi_msg(role, parent="prev", **kw):
    return pi_rec("message", parent, message={"role": role, **kw, "timestamp": 1767225600000 + PI_N[0]})


def pi_usage(i, o, r, w):
    return {"input": i, "output": o, "cacheRead": r, "cacheWrite": w, "totalTokens": i + o + r + w,
            "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "total": 0}}


def pi_asst(content, stop, usage=(0, 0, 0, 0), **kw):
    return pi_msg("assistant", content=content, api="anthropic-messages", provider="prov-x", model="model-p",
                  usage=pi_usage(*usage), stopReason=stop, **kw)


def pi_skills(*names):
    body = "".join(f"<skill>\n<name>{n}</name>\n<description>does {n[0]}</description>\n"
                   f"<location>/skills/{n}/SKILL.md</location>\n</skill>\n" for n in names)
    return f"<skills>\nSkills you can load.\n<available_skills>\n{body}</available_skills>\n</skills>"


IMG = {"type": "image", "data": "aGk=", "mimeType": "image/png"}
pi1 = [
    {"type": "session", "version": 3, "id": PI_SID, "timestamp": "2026-01-01T00:00:00.000Z", "cwd": "/work/pi"},
    pi_rec("model_change", None, provider="prov-x", modelId="model-p"),
    pi_rec("thinking_level_change", thinkingLevel="high"),
    pi_msg("system", content="", sections={"preamble": "You are a test agent.", "tools": "<tools>\n- read\n</tools>",
                                           "skills": pi_skills("alpha", "beta")},
           toolsAdded=[{"name": "read", "description": "Read a file", "parameters": {}},
                       {"name": "bash", "description": "Run a command", "parameters": {}}]),
    pi_msg("user", content="Please **list** files 🦆"),
    pi_msg("user", content=[IMG]),
    pi_asst([{"type": "thinking", "thinking": "I will look."}, {"type": "text", "text": "I run **two** calls."},
             {"type": "toolCall", "id": "call_1", "name": "bash", "arguments": {"command": "ls"}},
             {"type": "toolCall", "id": "call_2", "name": "read", "arguments": {"path": "/x/a.txt"}}],
            "toolUse", (10, 20, 100, 50), thinkingLevel="high"),
    pi_msg("toolResult", toolCallId="call_1", toolName="bash", content=[{"type": "text", "text": "a.txt\nb.txt"}],
           isError=False),
    pi_msg("toolResult", toolCallId="call_2", toolName="read", content=[{"type": "text", "text": "picture:"}, IMG],
           isError=True),
    pi_asst([{"type": "thinking", "thinking": "Two files."}], "toolUse", (11, 5, 100, 0)),
    pi_asst([{"type": "text", "text": "Done. Two files."}], "stop", (12, 4, 100, 0)),
    pi_msg("user", content='<cof-say as="cli" from="peer-a">hi from peer</cof-say>\n'),
    pi_asst([{"type": "text", "text": "Reply to peer"}], "stop", (13, 3, 100, 0)),
    pi_msg("system", content="", sections={"skills": pi_skills("alpha", "beta", "gamma"), "tools": None}),
    pi_rec("custom_message", customType="ext-a", content="Extension context", display=True),
    pi_rec("custom", customType="ext-a", data={"count": 1}),
    pi_rec("label", targetId="e0000004", label="checkpoint-1"),
    pi_rec("session_info", name="Pi fixture session"),
    pi_rec("usage", kind="cache_warm", provider="prov-x", model="model-p", usage=pi_usage(0, 0, 500, 0)),
    pi_msg("user", content="Run the slow check"),
    pi_asst([{"type": "toolCall", "id": "call_3", "name": "bash", "arguments": {"command": "sleep 9"}}], "toolUse",
            (14, 6, 100, 0)),
    pi_msg("toolResult", toolCallId="call_3", toolName="bash", content=[{"type": "text", "text": "Command aborted"}],
           isError=True),
    pi_asst([], "aborted", errorMessage="Operation aborted"),
    pi_asst([], "error", errorMessage="synthetic overload", rawStopReason="overloaded"),
    pi_msg("bashExecution", command="git status", output="clean", exitCode=0, cancelled=False, truncated=False),
    pi_rec("context_edit", targetId="e0000004", replacement=None),
    pi_rec("compaction", summary="Summary: files listed.", firstKeptEntryId="e0000013", tokensBefore=900,
           systemMessage={"role": "system", "content": "You are a test agent.", "toolsAdded": [], "timestamp": 1},
           usage=pi_usage(1, 2, 3, 4)),
    pi_rec("branch_summary", fromId="e0000013", summary="Branch tried approach A."),
    pi_msg("user", parent="e000000a", content="Third request"),
    pi_rec("future_entry"),
    pi_msg("futureRole", content="?"),
]
write(PI / "proj" / "--fixture--" / f"2026-01-01T00-00-00-000Z_{PI_SID}.jsonl", pi1)

# a fork of the session above: its header names the parent file
PI_FORK = "01900000-0000-7000-8000-000000000002"
PI_N[0] = 0x100
write(PI / "proj" / "--fixture--" / f"2026-01-01T01-00-00-000Z_{PI_FORK}.jsonl", [
    {"type": "session", "version": 3, "id": PI_FORK, "timestamp": "2026-01-01T01:00:00.000Z", "cwd": "/work/pi",
     "parentSession": f"/home/u/.pi/agent/sessions/--fixture--/2026-01-01T00-00-00-000Z_{PI_SID}.jsonl"},
    pi_msg("user", None, content="Forked request"),
    pi_asst([{"type": "text", "text": "Forked reply"}], "stop", (1, 1, 0, 0)),
])

# departure g: a system message with an empty body. One file per case, because the text dedup
# (lag over the file) would hide the second empty event behind the first.
for k, (stem, extra) in enumerate([("no-change", {}), ("tool-change", {"toolsRemoved": ["bash"]})]):
    sid = f"01900000-0000-7000-8000-00000000001{k}"
    PI_N[0] = 0x200 + 0x10 * k
    write(PI / "sysempty" / stem / f"2026-01-01T03-00-00-000Z_{sid}.jsonl", [
        {"type": "session", "version": 3, "id": sid, "timestamp": "2026-01-01T03:00:00.000Z", "cwd": "/work/pi"},
        pi_msg("system", None, content="", sections={}, **extra),
        pi_msg("user", content="Hello"),
    ])

# raw records: a header, a blank line, a line that is not JSON, and no final \n
(PI / "records" / "--fixture--").mkdir(parents=True, exist_ok=True)
(PI / "records" / "--fixture--" / "2026-01-01T02-00-00-000Z_01900000-0000-7000-8000-000000000003.jsonl").write_bytes(
    b'{"type": "session", "version": 3, "id": "01900000-0000-7000-8000-000000000003", "cwd": "/w"}\n\nnot json')

# agy (Antigravity CLI) conversations: synthetic, key names from cof/adapters/agy.py (cof 98cc9fa) and
# the step types and keys counted in real agy 1.5.20 logs (counts only). Every value is invented.
AGY = PI.parent / "agy" / "brain"
AGY_N = [0]


def agy_step(type_, source, **kw):
    out = {"step_index": AGY_N[0], "source": source, "type": type_, "status": "DONE",
           "created_at": f"2026-01-02T00:{AGY_N[0] // 60:02d}:{AGY_N[0] % 60:02d}Z"}
    AGY_N[0] += 1
    out.update(kw)
    return out


def agy_call(name, **args):
    # agy writes each args value as JSON text inside a string
    return {"name": name, "args": {k: json.dumps(v) for k, v in args.items()}}


def agy_tokens(i, o, r):
    return {"input_tokens": i, "output_tokens": o, "cache_read_tokens": r}


def agy_file(cid, name, steps):
    write(AGY / f"00000000-0000-4000-8000-00000000000{cid}" / ".system_generated" / "logs" / name, steps)


META = "<ADDITIONAL_METADATA>\ncwd: /work/agy\n</ADDITIONAL_METADATA>"


def agy_conv1(full):
    AGY_N[0] = 0
    sub_out = "Sub-agent says: 2 files." + (" Counted a.txt and b.txt." if full else "")
    return [
        agy_step("USER_INPUT", "USER_EXPLICIT", content=f"<USER_REQUEST>\nPlease **list** files 🦆\n</USER_REQUEST>\n{META}"),
        agy_step("PLANNER_RESPONSE", "MODEL", thinking="I will look.", content="I run **two** calls.",
                 tool_calls=[agy_call("run_command", CommandLine="ls -la", Cwd="/work/agy"),
                             agy_call("view_file", AbsolutePath="/x/a.txt")],
                 model="model-g", **agy_tokens(10, 20, 100)),
        agy_step("GENERIC", "MODEL", content="a.txt\nb.txt"),
        agy_step("GENERIC", "MODEL", content="Encountered error in tool execution: file not found"),
        agy_step("PLANNER_RESPONSE", "MODEL", thinking="Two files.", model="model-g", **agy_tokens(11, 5, 100)),
        agy_step("PLANNER_RESPONSE", "MODEL", content="Done. Two files.", model="model-g", **agy_tokens(12, 4, 100)),
        # a peer: the request is only a <cof-say> block
        agy_step("USER_INPUT", "USER_EXPLICIT",
                 content='<USER_REQUEST>\n<cof-say as="cli" from="peer-a">hi from peer</cof-say>\n</USER_REQUEST>'),
        agy_step("PLANNER_RESPONSE", "MODEL",
                 tool_calls=[agy_call("run_command", CommandLine="sleep 9"), agy_call("view_file", AbsolutePath="/x/b.txt"),
                             agy_call("grep_search", Query="todo")], **agy_tokens(13, 6, 100)),
        agy_step("GENERIC", "MODEL", status="RUNNING", content="Tool is running in the background."),
        # turn 2 interrupts the block: the last two calls get no result
        agy_step("USER_INPUT", "USER_EXPLICIT", content="<USER_REQUEST>\nStop and read the file\n</USER_REQUEST>"),
        agy_step("PLANNER_RESPONSE", "MODEL",
                 tool_calls=[agy_call("view_file", AbsolutePath="/x/c.txt"), agy_call("list_dir", DirectoryPath="/x")],
                 **agy_tokens(14, 7, 100)),
        # a typed result step that matches its call pairs; one that does not match stays unknown
        agy_step("VIEW_FILE", "MODEL", content="1: hello"),
        agy_step("RUN_COMMAND", "MODEL", content="no call of this name"),
        agy_step("SYSTEM_MESSAGE", "SYSTEM",
                 content="The following is a <SYSTEM_MESSAGE> not actually sent by the user. Synthetic note."),
        agy_step("USER_INPUT", "USER_IMPLICIT", content="Continue the task."),
        agy_step("PLANNER_RESPONSE", "MODEL", tool_calls=[agy_call("invoke_subagent", Prompt="Count files")],
                 **agy_tokens(15, 8, 100)),
        agy_step("GENERIC", "MODEL", content=sub_out, **({} if full else {"truncated_fields": ["content"]})),
        agy_step("ERROR_MESSAGE", "SYSTEM", content="Error: synthetic stream interrupted"),
        agy_step("ERROR_MESSAGE", "SYSTEM", error="synthetic overload"),
        agy_step("CHECKPOINT", "SYSTEM", content="# Summary\n\nFiles listed.", **agy_tokens(1, 2, 3)),
        # turn 3: only metadata blocks, so the cleaned text is empty
        agy_step("USER_INPUT", "USER_EXPLICIT", content=META),
        agy_step("TASK_BOUNDARY", "SYSTEM", content="boundary"),
        # no call before it in its block: a late result
        agy_step("GENERIC", "MODEL", content="stray output"),
    ]


agy_file(1, "transcript.jsonl", agy_conv1(False))
agy_file(1, "transcript_full.jsonl", agy_conv1(True))
AGY_N[0] = 0
agy_file(2, "transcript.jsonl", [agy_step("USER_INPUT", "USER_EXPLICIT", content="<USER_REQUEST>\nCount files\n</USER_REQUEST>"),
                                 agy_step("PLANNER_RESPONSE", "MODEL", content="2 files", **agy_tokens(3, 2, 0))])
AGY_N[0] = 0
agy_file(3, "transcript_full.jsonl", [agy_step("USER_INPUT", "USER_EXPLICIT", content="<USER_REQUEST>\nHello\n</USER_REQUEST>"),
                                      agy_step("PLANNER_RESPONSE", "MODEL", content="Hi", **agy_tokens(1, 1, 0))])

# runtime detection, one file per case
DET = PI.parent / "detect"
DET.mkdir(parents=True, exist_ok=True)
for name, body in {
    "agy.jsonl": b'{"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT"}\n',  # agy (Antigravity)
    "agy-blank-first.jsonl": b'\n{"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "content": "hi"}\n',
    "agy-mixed.jsonl": b'{"type": "user", "uuid": "u1", "message": {"role": "user", "content": "hi"}}\n'
                       b'{"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "ok"}\n',
    "not-agy.jsonl": b'{"step_index": 1, "source": "web"}\n',  # step_index and source, but not an agy step
    "last-prompt.jsonl": b'{"type": "last-prompt", "lastPrompt": "x", "sessionId": "s"}\n',  # Claude Code, no message
    "empty.jsonl": b'',
    "blank.jsonl": b'\n  \n\n',
    "unknown.jsonl": b'{"kind": "mystery", "value": 1}\n',  # no runtime matches
}.items():
    (DET / name).write_bytes(body)
