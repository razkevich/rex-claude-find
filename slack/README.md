# Open in Rex for Slack

Two message shortcuts in Slack's ⋯ (More actions) menu:

- **Open in Rex** goes to the Claude Code conversation that worked on the message's thread: the tab if it's open,
  otherwise it resumes the conversation in a new tab of a Rex session called `claude`. When several conversations
  touched the thread, Rex opens the picker with just those, plus a row to start a new one.
- **New Claude chat in Rex** opens a new tab running Claude, asked to read the thread.

A conversation touched a thread if Claude read it or posted in it with the Slack tools, or the thread's link appears
in the conversation. A small process on your Mac receives the clicks over Slack's Socket Mode, so nothing is
exposed to the internet, and the app's only permission is `commands`: it can't read your channels.

## Setup

1. Turn on **Remote Control** in Rex's Settings → General.
2. At [api.slack.com/apps](https://api.slack.com/apps), choose **Create New App → From a manifest**, pick your
   workspace and paste [`manifest.yaml`](manifest.yaml).
3. Under **Basic Information → App-Level Tokens**, generate a token with the `connections:write` scope and store it:

   ```sh
   security add-generic-password -s rex-claude-find-slack-app -a "$USER" -w 'xapp-…'
   ```

4. Under **Install App**, install it to the workspace (an admin may need to approve it), then store the bot token:

   ```sh
   security add-generic-password -s rex-claude-find-slack-bot -a "$USER" -w 'xoxb-…'
   ```

5. Start the process, which also starts at every login:

   ```sh
   slack/install.sh
   ```

The shortcuts appear in Slack's ⋯ menu on any message. The log is `~/Library/Logs/rex-claude-find-slack.log`.
`slack/install.sh --uninstall` stops and removes the process.

The first click after starting can take about 10 seconds while every transcript is indexed; later clicks are quick.
