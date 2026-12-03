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
