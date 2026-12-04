# quackie_stack

quackie_stack is a DuckDB extension that reads agent session logs with SQL.
It reads Claude Code, pi (pi-coding-agent) and agy (Antigravity CLI) logs: one JSON object per
line, in `.jsonl` files. One query can read files of all three runtimes (see "Runtimes").
Each function is a table macro that takes a path or a glob.

The extension gives each log file four views:

- **events**: one row per message part, in order, with turns and tool calls.
- **blocks**: the conversation as `duck_blocks`, for the markdown and duck_block_utils extensions.
- **sessions**: one row per session or sub-agent.
- **records**: every line of every file, verbatim, so you can rebuild each file byte for byte.

## Build and load

The extension is not yet in a DuckDB repository. Build it from source against DuckDB v2.0.1:

```sh
git clone --recurse-submodules <this repository>
make release
./build/release/duckdb -unsigned
```

Then load the built file:

```sql
LOAD 'build/release/extension/quackie_stack/quackie_stack.duckdb_extension';
```

The functions use the `json` extension. `read_session` also needs two community extensions:

```sql
INSTALL markdown FROM community;
LOAD markdown;
INSTALL duck_block_utils FROM community;
LOAD duck_block_utils;
```

The examples below use the synthetic logs in `test/data/claude/`.

## Functions

| Function | One row per | Needs |
|---|---|---|
| `read_session_events` | message part (an event) | json |
| `read_session` | duck_block | json, markdown, duck_block_utils |
| `read_session_list` | session or sub-agent | json |
| `read_session_records` | line of a file, verbatim | json |
| `read_session_lines` | line of a file, parsed | json |
| `read_session_ledger` | line of a file, with its disposition | json |

All functions take `subagents := true` (the default). This also reads the sub-agent logs under
`<session>/subagents/`. A sub-agent's `session_id` is `<parent session>/<agent file name>`.

### read_session_events

One row per event: a user message, an agent message, a thinking part, a tool call, a tool result,
a harness error, a system prompt or a skill list. `turn` and `run` group the events.
`call_id` links a tool call to its result, and to a hook error on that call.

```sql
SELECT seq, actor, kind, tool, left(content, 30) AS content
FROM read_session_events('test/data/claude/proj/*.jsonl')
LIMIT 4;
```

```
seq  actor   kind           tool  content
1    system  system_prompt  NULL  You are a test agent.\nBe brief
2    system  skill_list     NULL  - alpha: does a\n- beta: does b
3    user    message        NULL  Please **list** files 🦆
4    agent   thinking       NULL  I will look.
```

Columns: `session_id, runtime, seq, doc_id, source_id, source_seq, source_part, source_offset,
parent_source_id, ts, turn, run, trigger, actor, kind, tool, call_id, format, content, data, model,
tokens_input, tokens_output, tokens_cache_read, tokens_cache_write, cof_doc_id, filename`.

`cof_doc_id` is the key of the search-index document that the event belongs to. It is not unique
per event: several events can share one key. The key is the session id, a colon and the byte offset
of the source line (`<session id>:758`), plus `#tu<i>` for a `tool_use` part or `#tr<i>` for a
`tool_result` part. `<i>` is the index of the part in the record's content list, from 0.

Two cases give several events one key:

- The sub-parts of one tool result. A result that holds text and an image gives two events, and
  both have the key `<session id>:3036#tr0`.
- The text parts of one record. Each text part of a user or agent record is one event, and all of
  them have the key `<session id>:<offset>`.

`cof_doc_id` is NULL for these events:

- every event from a side-chain record (`isSidechain` is true);
- every agent event from a record whose model is `<synthetic>`;
- a user text part when the record's text is empty, also in a compaction summary;
- a user text part when the record's text holds only injected blocks (`<system-reminder>`,
  `<cross-session-message>`, `<agent-message>`, `<task-notification>`), except in a compaction
  summary;
- an agent text part when the record's text is empty;
- a tool result whose text is empty, such as a result that holds only an image;
- a `server_tool_use` part (kind `tool_call`) and an `advisor_tool_result` part (kind
  `tool_result`): only `tool_use` and `tool_result` parts get a `#tu<i>` or `#tr<i>` key;
- every other event: thinking parts, images, queued input, harness errors, system prompts and
  skill lists.

Parameters: `runtime := 'auto'`. `'auto'` detects the runtime of each file (see "Runtimes").
`'claude-code'`, `'pi'` and `'agy'` require that runtime: a file of another runtime gives an error.

### read_session

The conversation as `duck_blocks`: one document per log file, with turns and tool calls as sections.
It needs the markdown and duck_block_utils extensions (see "Build and load").

```sql
SELECT filename, count(*) AS blocks
FROM read_session('test/data/claude/proj/*.jsonl')
GROUP BY filename;
```

Columns: `kind, element_type, content, level, encoding, attributes, element_order, filename`.

Parameters:

- `parse_messages := ['user', 'agent']`: parse the markdown of these actors' messages into blocks.
  Use `['all']` for every actor.
- `filename := true`: include the `filename` column.
- `runtime := 'auto'`: as for `read_session_events`.

### read_session_list

One row per session or sub-agent, with its title, times and parent.

```sql
SELECT session_id, title, parent_session_id, agent_type
FROM read_session_list('test/data/claude/proj/**/*.jsonl');
```

```
session_id                                     title            parent_session_id                     agent_type
11111111-2222-3333-4444-555555555555           Fixture session  NULL                                  NULL
11111111-2222-3333-4444-555555555555/agent-a1  Count files      11111111-2222-3333-4444-555555555555  general-purpose
11111111-2222-3333-4444-555555555555/agent-a3  Nested check     11111111-2222-3333-4444-555555555555/agent-a1  general-purpose
```

Columns: `session_id, runtime, title, parent_session_id, parent_call_id, agent_type, started_at,
ended_at, cwd, git_branch, unknown_records, invalid_records, filename`.

### read_session_records

Every line of every file, verbatim, in file order. Blank lines and lines that are not JSON are kept.
`has_newline` is false only for a last line that has no final `\n`.
The records and their terminators rebuild each file:

```sql
SELECT filename,
       md5(string_agg(record || CASE WHEN has_newline THEN chr(10) ELSE '' END, '' ORDER BY source_seq)) AS rebuilt
FROM read_session_records('test/data/claude/records/**/*.jsonl')
GROUP BY filename;
```

Columns: `filename, session_id, source_seq, source_offset, record, record_type, record_subtype,
disposition, has_newline`.

### read_session_lines

One row per non-blank line, with its byte offset and its parsed JSON object (`j`).
Use it to query fields that the other functions do not extract.

```sql
SELECT source_seq, source_offset, j ->> '$.type' AS type
FROM read_session_lines('test/data/claude/errors/*.jsonl')
LIMIT 3;
```

Columns: `filename, session_id, source_seq, source_offset, line_text, j, has_newline`.

Parameters: `keep_blank := false` (also return blank lines), `all_files := false`
(also read sub-agent files whose name does not start with `agent-`).

### read_session_ledger

The lines with a disposition: `emitted` (the line gives events), `ignored` (a known record that
gives no event), `unknown` (a record type that version 1 does not know), `blank` or `invalid` (not
a JSON object). Use it to find records that the reader skips.

```sql
SELECT record_type, record_subtype, count(*)
FROM read_session_ledger('test/data/claude/proj/**/*.jsonl')
WHERE disposition = 'unknown'
GROUP BY ALL;
```

Columns: `session_id, runtime, source_seq, source_offset, source_id, record_type, record_subtype,
disposition, record, filename, has_newline`.

Parameters: as for `read_session_lines`.

## Runtimes

`read_session_ledger` detects the runtime of each file, in this order. The other functions use it.

1. **pi**: line 1 is a `{"type": "session"}` header.
2. **agy**: a record has `step_index`, a string `type`, and a `source` of `USER_EXPLICIT`,
   `USER_IMPLICIT`, `MODEL`, `SYSTEM` or `SYSTEM_SDK`.
3. **claude-code**: a record has `type`, `uuid` and `message`, or every record is one that the
   Claude Code ledger names (for example, a file that holds only a `last-prompt` record).

A file of JSON records that matches none gives an error that lists the runtimes.
An empty file and a file of blank lines have no records, so they give no events and no error.

### pi

pi writes one file per session: `~/.pi/agent/sessions/--<path>--/<timestamp>_<session-id>.jsonl`.

- `session_id` is the id in the header, not the file stem.
- One event per part of a `message` entry (`user`, `assistant`, `toolResult`), and per part of a
  `custom_message` (actor `harness`, opens a run).
- A user message of only `<cof-say>` blocks is from a peer and opens a run. Other user text opens
  a turn. A user message with no text (an image only) opens nothing.
- A `system` message gives one `system_prompt` event: its content, then each section as
  `## <name>`, in file order. A section set to `null` shows `(removed)`. A message with an empty
  body and no `toolsAdded` or `toolsRemoved` gives no event. The `skills` section gives
  one `skill_list` event, with one `- name: description` line per skill.
- An assistant message that stops with `error` or `aborted` gives an `error` event (actor
  `harness`), after its parts.
- A `bashExecution` (a user `!` command) gives a `tool_call` by the user and its `tool_result`.
- `compaction` gives a `compaction` event. `branch_summary` gives a `message` from the harness.
- Tokens come from the `usage` of each assistant message. `usage` entries, and the usage of
  compactions, branch summaries and tool results, give no token columns.
- `cof_doc_id` follows cof's pi adapter: the prefix is the header id; a message with no text uses
  its thinking; `#tu<k>` counts tool calls only; a tool result has no key.
- The file is read in line order. Branches (`parentId`) are not followed: `parent_source_id`
  keeps `parentId`, so you can rebuild the tree in SQL. `context_edit` entries are ignored.
- In `read_session_list`, `title` is the latest `session_info` name. A fork (a header with
  `parentSession`) has `parent_session_id` set and `agent_type = 'fork'`.

### agy

agy writes one folder per conversation:
`~/.gemini/antigravity-cli/brain/<conversation-id>/.system_generated/logs/`. Each line of a log is
one step.

- `session_id` is the folder name `<conversation-id>`, not the file stem (`transcript`).
- **Compact file and full file.** The folder holds `transcript.jsonl` (the compact file: agy
  truncates large outputs) and `transcript_full.jsonl` (the full file: the same steps, untruncated).
  When the input holds both files of one folder, the full file is dropped: the compact file is the
  record, because cof's offsets come from it. A full file read alone is read like a compact file,
  with `cof_doc_id` NULL. A truncated step keeps the truncated text, and `data.truncated_fields`
  names the fields. `read_session_records` keeps both files.
- Steps and kinds:
  - `USER_INPUT` gives a `message`. A request of only `<cof-say>` blocks is from a peer and opens
    a run; a `USER_IMPLICIT` step is the harness and opens a run; other user steps open a turn.
    `content` is the step's text verbatim; `data.request` holds the cleaned request (the inner
    text of `<USER_REQUEST>`, else the text without the metadata blocks).
  - `PLANNER_RESPONSE` gives a `thinking`, a `message` and one `tool_call` per call, in that
    order. A missing or empty field gives no event. `data.input` holds the call's `args`, with
    each string value that is JSON text parsed; `data.args` keeps the raw object.
  - `GENERIC` gives a `tool_result`. A typed result step (`VIEW_FILE`, `RUN_COMMAND`,
    `LIST_DIRECTORY`, `CODE_ACTION`, `GREP_SEARCH`, ...) gives a `tool_result` only when it pairs
    with a call of its own tool; else it is `unknown` in the ledger and gives no event.
  - `SYSTEM_MESSAGE` gives a `message` from the harness and opens a run.
  - `CHECKPOINT` gives a `compaction`; its token counts stay in `data`.
  - `ERROR_MESSAGE` gives an `error` (actor `harness`), with `content`, else `error`.
  - Any other step type is `unknown` in the ledger.
- **The call id is synthetic: agy writes none.** The call `k` (from 0) of step `S` gets
  `call_id = '<S>.<k>'`, where `<S>` is the step's `step_index`. Results pair with calls in file
  order: the `m`-th result step after a planner step with calls answers its call `m`. A user step
  ends the pairing, and a result with no call left has `call_id` NULL (a late result). A paired
  result has `data.paired = 'order'` and `tool` set to its call's name. Do not take this id as one
  that agy wrote.
- Tokens come from the planner step: `input_tokens`, `output_tokens` and `cache_read_tokens`.
  agy writes no cache-write count, so `tokens_cache_write` is NULL.
- `cof_doc_id` follows cof's agy adapter: the prefix is the folder id; a planner step with no
  content uses its thinking; `#tu<k>` counts tool calls only; a `GENERIC` result has a key with no
  suffix; a user step whose cleaned request is empty, and a `USER_IMPLICIT` step, have no key.
- No step carries the system prompt or the skill list, so agy gives no `system_prompt` or
  `skill_list` events.
- In `read_session_list`, `started_at` and `ended_at` come from `created_at`. `title`, `cwd` and
  the parent of a sub-agent are only in agy's `conversation_summaries.db`, which quackie_stack does
  not read: they are NULL. A sub-agent is its own folder, read as its own session, and
  `subagents := false` does not remove it.

### Internal macros

`quackie_stack_ev_claude_code`, `quackie_stack_ev_pi` and `quackie_stack_ev_agy` are internal.
Each turns one runtime's records into event rows, before `read_session_events` numbers them.
`quackie_stack_lines` gives the lines with the runtime of each file (and, for agy, the result
pairing of each line), and `quackie_stack_cc_disposition` gives the Claude Code
disposition of one record. DuckDB has no private macros, so you can call them, but their columns
can change in any version.

## Limits

- **Valid UTF-8 only.** All functions read files through `read_text`. One file that is not valid
  UTF-8 (for example, a write cut inside a multi-byte character) makes the whole query fail:
  `read_text: could not read content of file ... as valid UTF-8`.
  Remove that file from the glob, or give a list of the other files.
- **Memory.** `read_session_records` sorts all lines. Its peak memory grows with the total size of the files.

## Tests

```sh
make release
make test-require
```

`make test-require` fails if a test file skips. The tests install markdown and duck_block_utils
from the community repository, so they need network access.
`scripts/make_fixtures.py` writes the synthetic logs in `test/data/claude/`.

## License

MIT. See `LICENSE`.
