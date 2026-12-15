# Slack "Open in Rex" design

## Goal

From any Slack message, jump to the Claude Code conversation in Rex that worked on that message's thread, or
start a new one about it.

## User flow

Two message shortcuts appear in Slack's ⋯ (More actions) menu:

- **Open in Rex**
  - One matching conversation, open in a tab: the Rex app switches to that tab.
  - One matching conversation, not open: a new tab runs `claude --resume <id>` in the conversation's folder, in a
    Rex session labelled `claude` (created if missing), and the app switches to it. Transcripts don't record which Rex
    session a closed conversation ran in.
  - Several matches: the app switches to the session holding the most recent open match (or the `claude` session) and
    opens the ⌘⇧F picker there, showing only the matches plus a "＋ New conversation" row.
  - No match: a private Slack reply says so. (Reply text: "No Claude conversation found for this thread.")
- **New Claude chat in Rex**: always opens a new tab in the `claude` session, in the home folder, running
  `claude "<prompt>"`, where the prompt asks Claude to read the thread at its permalink. The app switches to it.

Every failure (Rex not running, Remote Control off, a Rex command failing) is reported as a private Slack reply.

## Matching

A conversation touched a thread if its transcript contains any of:

- a Slack tool call (`slack_read_thread`, `slack_read_channel`, `slack_send_message`, `slack_send_message_draft`)
  whose input has `channel_id` and `thread_ts` or `message_ts`;
- a send result reporting `message_ts` (and `thread_ts` when it replied in a thread), paired with the call's `channel_id`;
- a Slack permalink `https://<team>.slack.com/archives/<channel>/p<16 digits>`, with an optional `?thread_ts=<ts>`.

Each reference is stored as `(channel, thread_ts)`, where `thread_ts` is the thread's root timestamp: the permalink's
`thread_ts` parameter or the call's `thread_ts` when present, otherwise the message's own timestamp. A
`slack_read_channel` call without a timestamp is ignored. Each reference keeps the transcript timestamp at which it
was seen.

A click carries `channel.id`, `message.ts` and, for replies, `message.thread_ts`. It matches conversations with a
reference to `(channel.id, message.thread_ts or message.ts)`.

Ranking: conversations open in a Rex tab first, then by the latest time they touched the thread.

All transcripts in `~/.claude/projects` are scanned, not only open ones. Per conversation the cache
(`~/.cache/rex-claude-find`) gains `<id>.slack.json` with its references and its working folder (the transcript's
`cwd`), rebuilt only when the transcript changes.

## Components

- **`lib/claude_index.py`** (new): reads transcripts. Extracts messages (moved from `bin/rex-claude-find`), Slack
  references and the working folder, and maintains the per-conversation cache. Pure functions over transcript lines,
  plus cache I/O.
- **`bin/rex-claude-find`** (changed): imports `lib/claude_index.py`. Gains:
  - `pick --only <id,id,...> [--new-prompt <text>]`: the picker restricted to the given Claude conversations,
    including ones not open in a tab (shown with "resume"), plus a "＋ New conversation" row when `--new-prompt` is given;
  - Enter on a closed conversation resumes it in a new tab; Enter on the new row starts Claude with the prompt.
  - Normal ⌘⇧F behaviour is unchanged.
- **`lib/rex_ops.py`** (new): Rex operations shared by the picker and the Slack process: list Claude tabs, select a
  tab, resume a conversation in a new tab, start a new conversation, open the picker in a session.
- **`slack/open_in_rex.py`** (new): the Socket Mode process. Uses `slack_bolt`; dependencies are declared inline and
  installed by `uv run`. Handles the two shortcuts: acknowledges within 3 seconds, matches, calls `rex_ops`, and posts
  private replies through the shortcut's `response_url`.
- **`slack/manifest.yaml`** (new): the Slack app definition: two message shortcuts, Socket Mode, `commands` scope only.
- **`slack/install.sh`** (new): checks the two tokens are in the Keychain, then installs and starts a launch agent
  (`~/Library/LaunchAgents/com.razkevich.rex-claude-find.slack.plist`) that runs the process and restarts it.
  Logs go to `~/Library/Logs/rex-claude-find-slack.log`.

## Secrets

Two tokens, read from the macOS Keychain at startup, never stored in the repo or the plist:

- the app-level token (`xapp-…`, scope `connections:write`), service `rex-claude-find-slack-app`;
- the bot token (`xoxb-…`) from installing the app, service `rex-claude-find-slack-bot`.

## Requirements

- Rex's **Remote Control** setting must be on: the process switches the app's tab with `rex do session.select`.
- The Slack app must be installed in the workspace, which may need an admin's approval.

## Testing

- Unit tests (`tests/`, run with `python3 -m unittest`) over small sample transcripts: reference extraction for each
  source, thread-root resolution, matching and ranking.
- Manual checks once the app is installed: each branch of the user flow, plus Rex not running and Remote Control off.

## Out of scope

- Remote Rex hosts.
- Messages in Slack Connect channels shared from other workspaces.
- Choosing the folder for a new conversation (always the home folder).
