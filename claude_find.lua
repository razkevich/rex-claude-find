local M = {}

local here = debug.getinfo(1, "S").source:match("^@?(.*)/[^/]*$") or "."

function M.setup(opts)
  opts = opts or {}
  local script = opts.script or (here .. "/bin/rex-claude-find")

  rex.action{
    name = "claude_find",
    title = "Find Claude Tab…",
    description = "Filter Claude Code tabs by name or conversation text",
    keywords = "claude search conversation history filter",
    run = function(ctx, args)
      rex.session.new_layer{
        bounds = opts.bounds or { 0.08, 0.08, 0.84, 0.84 },
        focus = true,
        layout = rex.layout.block{
          flavor = "com.superlogical.terminal.shell",
          options = { command = { script } },
        },
      }
    end,
  }

  if opts.key ~= false then
    rex.bind(opts.key or "cmd+shift+f", "claude_find")
  end

  M.setup_star(opts)
end

local STAR = "★ "
local filter_state = os.getenv("HOME") .. "/.local/share/rex-claude-find/filter"

local function current_window(ctx)
  local view = assert(rex.call("session.view", { session_id = ctx.session_id }))
  for _, w in ipairs(view.windows or {}) do
    if w.window_id == ctx.window_id or w.focused_block_id == ctx.block_id then
      return w
    end
    for _, layer in ipairs(w.layers or {}) do
      for _, b in ipairs(layer.blocks or {}) do
        if b.block_id == ctx.block_id then return w end
      end
    end
  end
  for _, w in ipairs(view.windows or {}) do
    if w.window_id == view.active_window_id then return w end
  end
end

local function terminal_title(block_id)
  local ok, res = pcall(rex.block.call, "com.superlogical.terminal", "title", nil, { block_id = block_id })
  if not ok or type(res) ~= "table" then
    ok, res = pcall(rex.block.call, "com.superlogical.terminal", "title")
  end
  local title = ok and type(res) == "table" and res.title or ""
  -- Claude Code prefixes its title with ✳ or a braille spinner (U+2800–28FF) while it works.
  title = title:gsub("^\226\156\179%s*", "")
  title = title:gsub("^\226[\160-\163].%s*", "")
  return title
end

function M.setup_star(opts)
  rex.action{
    name = "toggle_star",
    title = "Toggle Star on Tab",
    description = "Prefix the tab's name with ★ so the sidebar filter can show starred tabs",
    keywords = "star favorite pin bookmark",
    run = function(ctx, args)
      local w = current_window(ctx)
      if not w then return end
      local label = w.label or ""
      if label:sub(1, #STAR) == STAR then
        -- An empty label restores Rex's default, which hands the tab's name back to its program.
        rex.session.set_window_label{ window_id = w.window_id, label = "" }
        return
      end
      local custom = label ~= "" and not label:match("^Window %x+$")
      local name = custom and label or terminal_title(w.focused_block_id)
      if name == "" then name = "starred" end
      rex.session.set_window_label{ window_id = w.window_id, label = STAR .. name }
    end,
  }

  rex.action{
    name = "starred_tabs",
    title = "Starred Tabs…",
    description = "Pick a starred tab in any session and go to it",
    keywords = "star favorite pin bookmark filter",
    run = function(ctx, args)
      local items = {}
      local sessions = rex.call("session.list") or {}
      for _, s in ipairs(sessions.sessions or {}) do
        -- session.view refuses sessions this action's connection hasn't attached to.
        rex.call("session.attach", { session_id = s.session_id })
        local view = rex.call("session.view", { session_id = s.session_id }) or {}
        for _, w in ipairs(view.windows or {}) do
          local label = w.label or ""
          if label:sub(1, #STAR) == STAR then
            items[#items + 1] = {
              id = s.session_id .. " " .. w.window_id,
              title = label:sub(#STAR + 1),
              subtitle = s.label,
              icon = "star",
            }
          end
        end
      end
      if #items == 0 then
        items[1] = { id = "none", title = "No starred tabs", subtitle = "Press " .. (opts.star_key or "cmd+shift+s") .. " on a tab to star it" }
      end
      local choice = rex.ui.pick{ title = "Starred tabs", placeholder = "Filter starred tabs", items = items }
      if not choice or choice == "none" then return end
      local session_id, window_id = choice:match("^(%S+) (%S+)$")
      rex.client.queue("session.select", { session_id = session_id, window_id = window_id })
    end,
  }

  rex.action{
    name = "filter_starred",
    title = "Toggle Starred Filter",
    description = "Type ★ into the sidebar tab filter, or clear it",
    keywords = "star favorite filter sidebar",
    run = function(ctx, args)
      -- Rex has no API for the filter's text, so this types into it through System Events,
      -- which needs Rex to have the Accessibility permission. Without it, fall back to the palette.
      local probe = rex.exec{ "osascript", "-e",
        'tell application "System Events" to count windows of (first process whose bundle identifier is "com.superlogical.rex")' }
      if not (probe and probe.ok) then
        return rex.invoke("starred_tabs")
      end
      local r = rex.exec{ "cat", filter_state }
      local on = r and r.ok and r.stdout:match("on") ~= nil
      rex.exec{ "/bin/sh", "-c", 'mkdir -p "$(dirname "$1")" && printf %s "$2" > "$1"',
                "sh", filter_state, on and "off" or "on" }
      rex.client.queue("client.sidebar.filter.focus")
      local keys = on
        and { 'keystroke "a" using command down', "key code 51", "key code 53" }
        or { 'keystroke "a" using command down', 'keystroke "★"' }
      local argv = { "/bin/sh", "-c", 'sleep 0.3; exec osascript "$@"', "sh",
        "-e", 'tell application "System Events"',
        "-e", 'if bundle identifier of (first process whose frontmost is true) is not "com.superlogical.rex" then return' }
      for _, k in ipairs(keys) do
        argv[#argv + 1] = "-e"
        argv[#argv + 1] = k
      end
      argv[#argv + 1] = "-e"
      argv[#argv + 1] = "end tell"
      -- Detached: the filter only gets focus after run returns and the queued action runs.
      rex.exec.start(argv, { detach = true })
    end,
  }

  if opts.starred_key ~= false then
    rex.bind(opts.starred_key or "cmd+s", "filter_starred")
  end

  if opts.star_key ~= false then
    rex.bind(opts.star_key or "cmd+shift+s", "toggle_star")
  end
end

return M
