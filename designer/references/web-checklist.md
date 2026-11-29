# Web checklist

Load only at critique, for a web-code audit. Not slides, posters, decks, or print.

## Accessibility and focus

- Icon-only buttons need `aria-label`.
- Form controls need `<label>` or `aria-label`.
- `<button>` for actions, `<a>`/`<Link>` for navigation (not `<div onClick>`).
- Images need `alt` (or `alt=""` if decorative).
- Decorative icons need `aria-hidden="true"`.
- Async updates (toasts, validation) need `aria-live="polite"`.
- Semantic HTML (`<button>`, `<a>`, `<label>`, `<table>`) before ARIA.
- Skip link for main content.
- `scroll-margin-top` on heading anchors.
- Never `outline-none` / `outline: none` without a `:focus-visible` replacement. Prefer `:focus-visible` over `:focus`.
- Sticky headers, footers, and overlays must not cover the focused element.

## Forms

- Inputs need `autocomplete` and a meaningful `name`.
- Correct `type` (`email`, `tel`, `url`, `number`) and `inputmode`.
- Never block paste (`onPaste` + `preventDefault`).
- Labels clickable (`htmlFor` or wrapping control).
- `spellCheck={false}` on emails, codes, usernames.
- Submit stays enabled until the request starts; spinner during the request.
- Errors inline next to fields; focus the first error on submit.
- Placeholders end with `…` and show an example pattern.
- Warn before navigation with unsaved changes (`beforeunload` or router guard).

## Typography, content, images

- `…` not `...`. Curly quotes `“` `”`, not straight `"`.
- Non-breaking spaces: `10&nbsp;MB`, `⌘&nbsp;K`, brand names.
- Loading copy ends with `…` (`Loading…`, `Saving…`).
- Flex children need `min-w-0` to truncate.
- `<img>` needs explicit `width` and `height`.
- Below the fold: `loading="lazy"`. Above the fold: `priority` or `fetchpriority="high"`.

## Navigation, touch, chrome

- URL reflects filters, tabs, and pagination (query params).
- Destructive actions need a confirmation modal or an undo window. Never immediate.
- `touch-action: manipulation`.
- `-webkit-tap-highlight-color` set intentionally.
- `overscroll-behavior: contain` in modals, drawers, and sheets.
- Full-bleed layouts need `env(safe-area-inset-*)`.
- Dark themes: `color-scheme: dark` on `<html>`. `<meta name="theme-color">` matches the page background.
- Dates/times: `Intl.DateTimeFormat`. Numbers/currency: `Intl.NumberFormat`.
- Brand names, code tokens, identifiers: `translate="no"`.

## Gates

- Would this screen make sense for a competitor unchanged? If yes, nothing is product-specific yet.
- Does the loading state hold the layout?

## Credits and licenses

- [vercel-labs/web-interface-guidelines](https://github.com/vercel-labs/web-interface-guidelines) `command.md`, snapshot in [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) `skills/web-design-guidelines/references/command.md` (upstream `434b7f91364665f2f733b310ec54809bf8f37937`). MIT License. Copyright (c) 2025 Vercel Labs.
- [Dionisselami/thinkui](https://github.com/Dionisselami/thinkui) `skills/thinkui-anti-slop`. MIT License. Copyright (c) 2026 Dionis S.

MIT notice: keep the copyright notices above and this permission notice with copies or substantial portions. Permission is hereby granted, free of charge, to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of this work. Provided "as is", without warranty of any kind.
