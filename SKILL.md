---
name: x-curator-card
description: Generate X/Twitter creator recommendation infographics and matching X post copy from pasted account lists, X profile URLs, X post URLs, or text that contains recommended bloggers/accounts. Use when the user asks to turn a recommended blogger list, account roundup, X URLs, handles, or "类似这样的图片" into a shareable image with real public X avatars plus a ready-to-post X caption.
---

# X Curator Card

## Workflow

1. Read the user's pasted text or X URLs. If only a URL is supplied, fetch the visible post/page text first; if X blocks access, ask the user to paste the list text.
2. Extract each account handle, category, and any short reason. Preserve the user's order.
3. Use real public X avatars. Prefer `https://unavatar.io/x/{handle}?fallback=false`; do not invent or AI-generate profile photos. If an avatar fails, retry once from another public profile/source. If still unavailable, clearly tell the user before using a placeholder.
4. Run the bundled script to create the image and caption files.
5. Visually inspect the PNG when image viewing is available. Confirm text fits, avatars match rows, and no UI elements overlap.
6. Final response: show the X post copy first, then embed the generated image. Also provide the image path and script/output files.

## Script

Use `scripts/make_x_curator_card.py`.

Recommended command in a project workspace:

```powershell
$input = "D:\Codex\redman\tmp\x_accounts_input.txt"
$out = "D:\Codex\redman\assets\generated\x_curator_cards"
& "C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" `
  "C:\Users\Administrator\.codex\skills\x-curator-card\scripts\make_x_curator_card.py" `
  --input-file $input `
  --output-dir $out
```

If the bundled runtime path is unknown, call `load_workspace_dependencies` and use its Python executable.

Useful options:

- `--title`: override the image headline.
- `--subtitle`: override the image subtitle.
- `--benefit`: override the first sentence of the X post.
- `--slug`: set a stable output folder/file prefix.

The script writes:

- `*_card.png`: the 16:9 infographic.
- `*_post_copy.txt`: copy for X.
- `*_accounts.json`: parsed account metadata and avatar status.
- `avatars/`: cached avatar images.

## X Post Copy Standard

Default language is Chinese unless the user asks otherwise.

Format:

```text
一句话利益点：为什么要关注这些博主。

1. @handle｜赛道：一句短理由
2. @handle｜赛道：一句短理由
...
```

Do not put a Markdown image tag inside the X copy. In the final answer, place the generated image after the copy so the user can attach it to the post.

## Quality Rules

- Keep the design close to the reference style: dark tech background, two-column cards, numbered rows, circular avatars, bright category tags, and a bottom recommendation note.
- For 8 accounts, use two columns by four rows. For other counts, keep two columns when there are more than four accounts.
- Keep handles exact, including underscores.
- Keep category labels short. If the user provides long notes, move the detail into the reason text, not the card heading.
- Do not expose secrets, cookies, tokens, or private scraping credentials. Public profile images and public URLs only.
