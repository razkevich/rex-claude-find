# rex-claude-find

Find a Claude Code tab in [Rex](https://www.superlogical.com/rex) by what was said in it.

Rex's sidebar filter matches tab names. This adds the same thing for conversations: press
<kbd>⌘</kbd><kbd>⇧</kbd><kbd>F</kbd>, type, and a floating picker narrows every Claude Code
tab across all your sessions to the ones whose name or conversation contains your words. Enter jumps to the tab.

- Every word must appear in the tab's name, its session's name, or its conversation (case-insensitive).
- Name matches rank first, then tabs with the most hits.
- The preview shows the conversation as rendered Markdown, one block per message, newest first. With a
  query it shows only the messages containing your words, starting near the match, with the words highlighted.
- Task notifications, system reminders and compaction summaries are left out.
- Searches your prompts and Claude's replies, not tool output.
- Star the conversations you care about and switch the list to starred only. Stars follow the Claude
  session, so they survive resuming it in a new pane, and the picker remembers which view you used last.

## Starred tabs in the sidebar

<kbd>⌘</kbd><kbd>⇧</kbd><kbd>S</kbd> (or **Toggle Star on Tab** in the command palette) puts `★ ` in front of
the current tab's name. Type `★` in Rex's sidebar tab filter to show only starred tabs. Press it again to
unstar: the tab's name goes back to whatever its program sets.

<kbd>⌘</kbd><kbd>S</kbd> (**Toggle Starred Filter**) types `★` into Rex's sidebar tab filter, so only starred tabs
show; press it again to clear the filter. Rex has no API for the filter's text, so this types into it through
System Events, which needs Rex in System Settings → Privacy & Security → Accessibility. It only types while Rex
is the frontmost app. Without the permission, ⌘S opens **Starred Tabs…** instead: the command palette with only
your starred tabs, across all sessions.

A starred tab keeps a fixed name, so live title updates from Claude Code (such as the `✳` while it works)
stop until you unstar it.

## How it works

Rex records the `claude --resume <id>` command for each pane running Claude Code, which ties the
pane to its transcript in `~/.claude/projects`. The picker extracts the conversation text into
`~/.cache/rex-claude-find` (refreshed when a transcript changes) and filters it with fzf.

## Install

Requires Rex, Python 3 and [fzf](https://github.com/junegunn/fzf). [glow](https://github.com/charmbracelet/glow)
renders the preview as Markdown; without it the preview shows plain text.

```sh
brew install fzf glow
git clone https://github.com/razkevich/rex-claude-find ~/code/rex-claude-find
~/code/rex-claude-find/install.sh
```

Then turn on **Remote Control** in Rex's Settings → General. The picker switches the app to the
chosen tab with `rex do session.select`, and Rex refuses app actions from the command line without it.

`install.sh` adds one line to your `init.lua` and reloads the config:

```lua
dofile("/path/to/rex-claude-find/claude_find.lua").setup{ key = "cmd+shift+f" }
```

Options for `setup`: `key` (a Rex key string, or `false` for no binding), `star_key` (same, for
Toggle Star; default `cmd+shift+s`, replacing Rex's Toggle Toolbar Layout), `starred_key` (same, for Toggle Starred Filter; default `cmd+s`), `bounds`
(`{ x, y, w, h }` as fractions of the window), `script` (path to the picker).
The action is also in the command palette as **Find Claude Tab…**.

## Reloading after an update

Rex's app only notices config changes when `init.lua` itself changes, not files it loads. After
pulling a new version, run `./reload.sh`: it rewrites a marker comment in `init.lua` and reloads the config.

## Keys

| Key | Action |
| --- | --- |
| Enter, double-click | Jump to the tab |
| Ctrl-S | Star or unstar the conversation |
| Ctrl-T | Show only starred conversations, or all |
| Esc | Close |
| Ctrl-R | Re-scan tabs |

## Limits

- Only tabs on the local Rex server are listed.
- A Claude pane is found once Rex has recorded its resume command, which happens shortly after Claude starts.
