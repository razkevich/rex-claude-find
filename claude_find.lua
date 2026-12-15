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
end

return M
