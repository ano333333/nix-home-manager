-- ========================================
-- 基本オプション
-- ========================================
local opt = vim.opt
local g = vim.g
local keymap = vim.keymap

-- wildmenu
opt.wildmenu = true

-- クリップボード連携
opt.clipboard = "unnamedplus"

-- マウスサポート
opt.mouse = "a"

-- 分割方向
opt.splitbelow = true
opt.splitright = true

-- スワップファイル無効
opt.swapfile = false

-- ----------------------------------------
-- insert mode / インデントまわり
-- ----------------------------------------
-- タブをスペースに展開
opt.expandtab = true
-- バックスペース削除
opt.backspace = { "indent", "eol", "start" }

-- ----------------------------------------
-- virtual edit
-- ----------------------------------------
-- 矩形選択で文字がない箇所も進める
opt.virtualedit = "block"

-- ----------------------------------------
-- 表示
-- ----------------------------------------
-- 行番号表示
opt.number = true
-- 現在の行をハイライトする
opt.cursorline = true
-- タイトルの表示
opt.title = true
-- タブストップ
opt.tabstop = 2
-- シフト幅
opt.shiftwidth = 2
-- 全角文字
opt.ambiwidth = "single"
-- シンタックスハイライト
vim.cmd("syntax on")
-- 対応するカッコやブレースを表示 + 時間
opt.showmatch = true
opt.matchtime = 1
-- メッセージ表示欄なし(noice.nvimで表示する)
opt.cmdheight = 0
-- ステータス行を常に表示
opt.laststatus = 2
-- 行末のスペースの可視化
opt.listchars = "tab:^\\ ,trail:~"
-- コメントを水色で表示
vim.cmd("highlight Comment ctermfg=3")
-- 検索結果をハイライト表示
opt.hlsearch = true
-- 単語の途中で折り返さないようにする
opt.linebreak = true
-- 折返しの表示
opt.showbreak = ">>>"
-- シンタックスに基づいて折りたたみを設定する
opt.foldmethod = "syntax"
-- ファイルを開いた時に全てのfoldを展開する
opt.foldlevelstart = 99

-- ========================================
-- HTML/XML 閉じタグ自動補完
-- ========================================
do
  local group =
    vim.api.nvim_create_augroup("htmlXmlAutoClose", { clear = true })

  vim.api.nvim_create_autocmd("FileType", {
    group = group,
    pattern = { "html", "xml" },
    callback = function()
      -- inoremap <buffer> </ </<C-x><C-o>
      vim.api.nvim_buf_set_keymap(
        0,
        "i",
        "</",
        [[</<C-x><C-o>]],
        { noremap = true, silent = true }
      )
    end,
  })
end

-- ========================================
-- キーマップ（プラグイン非依存のもの）
-- ========================================

-- <leader> はデフォルトで "\" ですが、
-- もしスペースにしたいなら:
-- vim.g.mapleader = " "

-- <leader>w に <C-w> を割り当て (window 操作用)
keymap.set("n", "<leader>w", "<C-w>", { noremap = true })

-- terminal モード: Esc でノーマルモード
-- 元設定と同じく <C-\><C-N> を送る
keymap.set("t", "<Esc>", [[<C-\><C-N>]], { noremap = true })

-- j, kで自動的にgj, gkする
keymap.set("n", "j", "gj", { noremap = true })
keymap.set("n", "k", "gk", { noremap = true })

-- ========================================
-- 独自コマンド
-- ========================================
-- :Vterm で縦分割ターミナルを開く
vim.api.nvim_create_user_command("Vterm", function()
  vim.cmd("vert term")
end, {})

-- ========================================
-- plugins(general)
-- ========================================
vim.cmd("filetype plugin indent on")

-- ========================================
-- plugins(lualine)
-- ========================================

require("lualine").setup({
  options = {
    theme = "solarized",
  },
})

-- ========================================
-- plugins(barbar.nvim)
-- ========================================

-- 前後のバッファへ移動
keymap.set(
  "n",
  "<A-,>",
  "<Cmd>BufferPrevious<CR>",
  { noremap = true, silent = true }
)
keymap.set(
  "n",
  "<A-.>",
  "<Cmd>BufferNext<CR>",
  { noremap = true, silent = true }
)

-- 指定位置のバッファへ移動
keymap.set(
  "n",
  "<A-1>",
  "<Cmd>BufferGoto 1<CR>",
  { noremap = true, silent = true }
)
keymap.set(
  "n",
  "<A-2>",
  "<Cmd>BufferGoto 2<CR>",
  { noremap = true, silent = true }
)
keymap.set(
  "n",
  "<A-3>",
  "<Cmd>BufferGoto 3<CR>",
  { noremap = true, silent = true }
)
keymap.set(
  "n",
  "<A-4>",
  "<Cmd>BufferGoto 4<CR>",
  { noremap = true, silent = true }
)
keymap.set(
  "n",
  "<A-5>",
  "<Cmd>BufferGoto 5<CR>",
  { noremap = true, silent = true }
)
keymap.set(
  "n",
  "<A-6>",
  "<Cmd>BufferGoto 6<CR>",
  { noremap = true, silent = true }
)
keymap.set(
  "n",
  "<A-7>",
  "<Cmd>BufferGoto 7<CR>",
  { noremap = true, silent = true }
)
keymap.set(
  "n",
  "<A-8>",
  "<Cmd>BufferGoto 8<CR>",
  { noremap = true, silent = true }
)
keymap.set(
  "n",
  "<A-9>",
  "<Cmd>BufferGoto 9<CR>",
  { noremap = true, silent = true }
)
-- 末尾のバッファへ移動
keymap.set(
  "n",
  "<A-0>",
  "<Cmd>BufferLast<CR>",
  { noremap = true, silent = true }
)
-- バッファを閉じる
keymap.set(
  "n",
  "<A-c>",
  "<Cmd>BufferClose<CR>",
  { noremap = true, silent = true }
)

-- BufferCurrentの背景色を明るくして目立たせる
vim.api.nvim_set_hl(0, "BufferCurrent", {
  fg = "#abb2bf", -- 文字色
  bg = "#3e4451", -- 背景色
  bold = true, -- 太字にする
})

vim.api.nvim_set_hl(0, "BufferCurrentSign", {
  fg = "#abb2bf", -- 文字色
  bg = "#3e4451", -- 背景色
  bold = true, -- 太字にする
})

vim.api.nvim_set_hl(0, "BufferVisible", {
  fg = "#5c6370",
  bg = "#282c34",
})

vim.api.nvim_set_hl(0, "BufferInactive", {
  fg = "#5c6370",
  bg = "#1c1f24",
})

require("nvim-autopairs").setup({})

-- ========================================
-- plugins(Comment.nvim)
-- ========================================
require("Comment").setup()

-- ========================================
-- plugins(quicker.nvim)
-- ========================================

require("quicker").setup({
  edit = {
    -- Enable editing the quickfix like a normal buffer
    enabled = true,
    -- Set to true to write buffers after applying edits.
    -- Set to "unmodified" to only write unmodified buffers.
    autosave = true,
  },
  highlight = {
    lsp = true,
    load_buffers = false,
  },
  keys = {
    {
      ">",
      function()
        require("quicker").expand({
          before = 2,
          after = 2,
          add_to_existing = true,
        })
      end,
      desc = "Expand quickfix context",
    },
    {
      "<",
      function()
        require("quicker").collapse()
      end,
      desc = "Collapse quickfix context",
    },
  },
})
vim.o.grepprg = "rg --vimgrep --ignore-file=.gitignore --hidden --smart-case"
vim.api.nvim_create_user_command("Grep", function(opts)
  vim.cmd("silent! grep! " .. opts.args)
  vim.cmd("copen")
end, { nargs = "+" })

-- ========================================
-- plugins(yazi.nvim)
-- ========================================

keymap.set("n", "Y", function()
  vim.cmd("Yazi")
end)

-- ========================================
-- plugins(blink.cmp)
-- ========================================

require("blink.cmp").setup({
  -- キーマップの設定
  keymap = {
    preset = "default",
    ["<Tab>"] = { "snippet_forward", "fallback", "accept", "fallback" },
  },
  completion = {
    trigger = {
      show_on_insert = true,
    },
    ghost_text = {
      enabled = true,
    },
    menu = {
      draw = {
        columns = {
          { "label", "label_description", gap = 1 },
          { "kind_icon", "kind" },
        },
      },
    },
  },
  sources = {
    default = { "lsp", "path", "snippets", "buffer" },
  },
  appearance = {
    use_nvim_cmp_as_default = false,
  },
})

-- ========================================
-- plugins(LSPをlsp.luaから読み込み)
-- ========================================

local lsp = require("./lsp")
lsp.initLsp()

-- ========================================
-- plugins(conform.nvim)
-- ========================================

local conform = require("./conform-config")
conform.initConform()

-- ========================================
-- plugins(Treesitterとプラグインをtreesitter.luaから読み込み)
-- ========================================

local treesitter = require("./treesitter")
treesitter.initTreesitter()

-- ========================================
-- plugins(trouble.nvim)
-- ========================================

require("trouble").setup({
  opts = {},
  cmd = "Trouble",
  modes = {
    diagnostics_window = {
      mode = "diagnostics",
      preview = {
        type = "split",
        relative = "win",
        position = "right",
        size = 0.3,
      },
      focus = true,
      pinned = true,
    },
    diagnostics_buffer_window = {
      mode = "diagnostics",
      filter = { buf = 0 },
      preview = {
        type = "split",
        relative = "win",
        position = "right",
        size = 0.3,
      },
      focus = true,
      pinned = true,
    },
  },
})

keymap.set(
  "n",
  "<leader>xx",
  "<cmd>Trouble diagnostics_window<cr>",
  { noremap = true, silent = true, desc = "Diagnostics (Trouble)" }
)
keymap.set(
  "n",
  "<leader>xX",
  "<cmd>Trouble diagnostics_buffer_window<cr>",
  { noremap = true, silent = true, desc = "Buffer Diagnostics (Trouble)" }
)

-- ========================================
-- plugins(codediff.nvim)
-- ========================================

require("codediff").setup({
  diff = {
    gutter_signs = {},
  },
})

-- ========================================
-- plugins(gitsigns.nvim)
-- ========================================

require("gitsigns").setup({
  on_attach = function(bufnr)
    local gs = require("gitsigns")
    local function map(mode, l, r, desc)
      keymap.set(mode, l, r, { buffer = bufnr, desc = desc })
    end

    -- ]c/[cはtreesitter-textobjectsで使用しているため、]h/[hに割り当てる
    map("n", "]h", function()
      gs.nav_hunk("next")
    end, "Next Hunk")
    map("n", "[h", function()
      gs.nav_hunk("prev")
    end, "Prev Hunk")

    map("n", "<leader>hs", gs.stage_hunk, "Stage Hunk")
    map("n", "<leader>hr", gs.reset_hunk, "Reset Hunk")
    map("v", "<leader>hs", function()
      gs.stage_hunk({ vim.fn.line("."), vim.fn.line("v") })
    end, "Stage Hunk")
    map("v", "<leader>hr", function()
      gs.reset_hunk({ vim.fn.line("."), vim.fn.line("v") })
    end, "Reset Hunk")
    map("n", "<leader>hS", gs.stage_buffer, "Stage Buffer")
    map("n", "<leader>hR", gs.reset_buffer, "Reset Buffer")
    map("n", "<leader>hp", gs.preview_hunk, "Preview Hunk")
    map("n", "<leader>hb", function()
      gs.blame_line({ full = true })
    end, "Blame Line")
    map("n", "<leader>tb", gs.toggle_current_line_blame, "Toggle Line Blame")
    map({ "o", "x" }, "ih", gs.select_hunk, "Select Hunk")
  end,
})

-- ========================================
-- plugins(todo-comments.nvim)
-- ========================================

require("todo-comments").setup({
  signs = false,
})

-- ========================================
-- plugins(flash.nvim)
-- ========================================

require("flash").setup({})

-- vim-sandwichがsを使うため、gs/gSに割り当てる
keymap.set({ "n", "x", "o" }, "gs", function()
  require("flash").jump()
end, { desc = "Flash" })
keymap.set({ "n", "x", "o" }, "gS", function()
  require("flash").treesitter()
end, { desc = "Flash Treesitter" })
keymap.set("o", "r", function()
  require("flash").remote()
end, { desc = "Remote Flash" })
keymap.set({ "o", "x" }, "R", function()
  require("flash").treesitter_search()
end, { desc = "Treesitter Search" })

-- ========================================
-- plugins(noice.nvim)
-- ========================================

require("noice").setup({
  lsp = {
    override = {
      ["vim.lsp.util.convert_input_to_markdown_lines"] = true,
      ["vim.lsp.util.stylize_markdown"] = true,
    },
  },
  presets = {
    bottom_search = true,
    command_palette = true,
    long_message_to_split = true,
    lsp_doc_border = true,
  },
})

-- ========================================
-- plugins(persistence.nvim)
-- ========================================

require("persistence").setup({})

keymap.set("n", "<leader>qs", function()
  require("persistence").load()
end, { desc = "Restore Session" })
keymap.set("n", "<leader>qS", function()
  require("persistence").select()
end, { desc = "Select Session" })
keymap.set("n", "<leader>ql", function()
  require("persistence").load({ last = true })
end, { desc = "Restore Last Session" })
keymap.set("n", "<leader>qd", function()
  require("persistence").stop()
end, { desc = "Don't Save Current Session" })

-- ========================================
-- plugins(snacks.nvim)
-- ========================================

require("snacks").setup({
  bigfile = { enabled = true },
  dashboard = {
    enabled = true,
    -- startupセクションはlazy.nvim前提のため除外
    sections = {
      { section = "header" },
      { section = "keys", gap = 1, padding = 1 },
    },
  },
  input = { enabled = true },
  notifier = { enabled = true },
  quickfile = { enabled = true },
  scope = { enabled = true },
  scroll = { enabled = true },
  statuscolumn = {
    enabled = true,
    git = {
      patterns = { "GitSign", "MiniDiffSign", "CodeDiff" },
    },
  },
  words = { enabled = true },
  indent = { enabled = false },
  picker = { enabled = false },
  explorer = { enabled = false },
})

keymap.set("n", "<leader>n", function()
  Snacks.notifier.show_history()
end, { desc = "Notification History" })
