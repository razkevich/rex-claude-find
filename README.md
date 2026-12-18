# rex-claude-find

Find a Claude Code tab in [Rex](https://www.superlogical.com/rex) by what was said in it, and star the tabs you keep coming back to.

![The picker searching every Claude Code tab for "cluster"](docs/screenshot.png)

Rex's sidebar filter matches tab names. This does the same for conversations: press
<kbd>⌘</kbd><kbd>⇧</kbd><kbd>F</kbd>, type, and a floating picker narrows every Claude Code conversation, open in a
tab or not, to the ones whose name or text contains your words. Enter jumps to the tab, or resumes a closed one.

## Shortcuts

| Key | Action |
| --- | --- |
| <kbd>⌘</kbd><kbd>⇧</kbd><kbd>F</kbd> | Open the picker (**Find Claude Tab…** in the command palette) |
| <kbd>⌘</kbd><kbd>⇧</kbd><kbd>S</kbd> | Star or unstar the current tab (**Toggle Star on Tab**). Replaces Rex's Toggle Toolbar Layout |
| <kbd>⌘</kbd><kbd>S</kbd> | Focus Rex's sidebar tab filter. Type `*` to show only starred tabs |

In the picker:

| Key | Action |
| --- | --- |
| Enter, double-click | Jump to the tab, or resume a closed conversation |
| Esc | Close |
| Ctrl-R | Re-scan tabs |

## Searching

- Every word must appear in the tab's name, its session's name, or its conversation (case-insensitive). Put words in
  quotes, like `"logical replication"`, to match them as an exact phrase.
- Open tabs come first, then closed conversations. Within each, names that match come first, then the most hits.
  With no query, both are listed by most recent activity.
- The preview shows the conversation as rendered Markdown, one block per message, newest first. With a query it shows
  only the messages containing your words, starting at the paragraph with the first match, with the words highlighted.
  Without one it shows the latest 8 messages. Long messages are cut at 40 lines.
- It searches your prompts and Claude's replies. Tool output, task notifications, system reminders and compaction
  summaries are left out.

## Starred tabs

<kbd>⌘</kbd><kbd>⇧</kbd><kbd>S</kbd> puts `* ` in front of the current tab's name, so typing `*` in the sidebar
filter (<kbd>⌘</kbd><kbd>S</kbd>) shows only starred tabs. Press <kbd>⌘</kbd><kbd>⇧</kbd><kbd>S</kbd> again to
unstar: the `* ` comes off and the name stays. **Starred Tabs…** in the command palette lists only
your starred tabs, across all sessions, and goes to the one you pick.

Starring fixes the tab's name, so live title updates from Claude Code (such as the `✳` while it works) stop showing in
it. To hand the name back to Claude, rename the tab to an empty name.

## Closed conversations and Slack threads

Below your open tabs, the picker lists every other Claude conversation in `~/.claude/projects`, dimmed and marked
"resume", newest first. Search covers them too, and Enter on one resumes it with `claude --resume` in a new tab of a
Rex session called `claude`, in the folder it ran in.

Paste a Slack message link (Slack: ⋯ → Copy link) into the search to list the conversations that touched that
thread: ones where Claude read it or posted in it with the Slack tools, or where the thread's link appears. A link to
a reply finds its whole thread.

## Install

Requires Rex, Python 3 and [fzf](https://github.com/junegunn/fzf). [glow](https://github.com/charmbracelet/glow)
renders the preview as Markdown; without it the preview is plain text.

```sh
brew install fzf glow
git clone https://github.com/razkevich/rex-claude-find ~/code/rex-claude-find
~/code/rex-claude-find/install.sh
```

Then turn on **Remote Control** in Rex's Settings → General. The picker switches the app to the chosen tab with
`rex do session.select`, and Rex refuses app actions from the command line without it. Starring and **Starred Tabs…**
work without it.

`install.sh` adds one line to your `init.lua` and reloads the config:

```lua
dofile("/path/to/rex-claude-find/claude_find.lua").setup{ key = "cmd+shift+f" }
```

Options for `setup`, each a Rex key string or `false` for no binding:

| Option | Default | Binds |
| --- | --- | --- |
| `key` | `cmd+shift+f` | The picker |
| `star_key` | `cmd+shift+s` | Toggle Star on Tab |
| `filter_key` | `cmd+s` | Rex's Focus Tab Filter |

Also `bounds` (the picker's `{ x, y, w, h }` as fractions of the window, default `{ 0.08, 0.08, 0.84, 0.84 }`) and
`script` (path to the picker).

## Reloading after an update

The Rex app only notices config changes when `init.lua` itself changes, not the files it loads. After pulling a new
version, run `./reload.sh`: it rewrites a marker comment in `init.lua` and reloads the config.

## How it works

Rex records the `claude --resume <id>` command for each pane running Claude Code, which ties the pane to its
transcript in `~/.claude/projects`. The picker extracts the conversation into `~/.cache/rex-claude-find`, refreshed
when a transcript changes, and filters it with fzf. It opens from the cached list and re-scans your tabs in the
background.

The screenshot uses made-up conversations: `scripts/demo.py DIR` writes them, and
`REX_CLAUDE_FIND_DEMO=DIR bin/rex-claude-find` opens the picker on them without scanning your tabs.

## Development

Transcript parsing lives in `lib/claude_index.py` and Rex operations in `lib/rex_ops.py`. Run the tests with
`python3 -m unittest discover -s tests`.

## Limits

- Only tabs on the local Rex server are listed.
- A Claude pane is found once Rex has recorded its resume command, which happens shortly after Claude starts.
