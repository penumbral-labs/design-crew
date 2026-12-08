---
name: design-router
description: Use for user interface work in any project. Covers new screens and visual direction, layout, typography, color, motion, gestures, interface copy, accessibility, mobile web polish, reviewing a screen or a UI change, stress-testing one component's states and content, and writing or updating DESIGN.md. Reads the project's DESIGN.md first, then routes to the bundled design guides that fit the request. Plain Markdown with no scripts. Not for backend-only work.
license: MIT. Bundled guides keep their authors' licenses, in vendor/<source>/LICENSE.
---

# Design router

This skill holds design guides written by other people and picks the ones a request needs. The guides live in
`vendor/` next to this file, one folder each, and each starts at `GUIDE.md`. Resolve every path here against the folder
that contains this file.

The guides are copied unchanged from skills their authors publish separately, so each is written as if it were installed
alone. Section 3 says what that changes.

## 1. Start from the project

Read `DESIGN.md` at the root of the project before any guide, if the project has one.

What the user asks for comes first. Next come the project's `DESIGN.md` and the conventions its interface already
follows. The guides come last: a guide's default never overrides a choice the project made on purpose. A project
convention settles taste, but it does not make an accessibility failure acceptable. Report that failure against the
convention and let the user decide.

If the project has an interface and no `DESIGN.md`, say once that you can write one with `create-design-md`, then carry
on with the request.

## 2. Pick the guides

Read the fewest guides that cover the request, usually one or two. They are long, and two guides advising on the same
detail pull the work in different directions. A full review is the exception: `better-interface` names the guides it
needs, so read those as it directs.

Say in one line which guides you read, so the user can redirect a wrong pick.

Five guides are marked by their authors as started by the user only: `interface-review`, `state-machine`, `break`,
`variant` and `learn-taste`. Use one when the user asks for what its row describes, never as a step inside other work.

| The request | Read |
| --- | --- |
| A new screen, page or visual direction, with no established look to follow | `vendor/anthropics/frontend-design/GUIDE.md` |
| Review a screen, a flow or the whole interface | `vendor/jakubkrehel/better-interface/GUIDE.md` |
| Review a branch, pull request, commit range or uncommitted change | `vendor/jakubkrehel/interface-review/GUIDE.md` |
| Check named files against a rule list, with terse `file:line` findings | `vendor/vercel-labs/web-interface-guidelines/GUIDE.md` |
| Keyboard and focus behavior, ARIA, forms, screen-reader announcements | `vendor/jakubkrehel/better-accessibility/GUIDE.md` |
| Grouping, alignment, spacing, responsive structure, right-to-left | `vendor/jakubkrehel/better-layout/GUIDE.md` |
| Type scale, font features, wrapping, truncation | `vendor/jakubkrehel/better-typography/GUIDE.md` |
| Palettes, color tokens, contrast | `vendor/jakubkrehel/better-colors/GUIDE.md` |
| Labels, errors, empty states, confirmations | `vendor/jakubkrehel/better-writing/GUIDE.md` |
| Radius, shadows, optical alignment, icons | `vendor/jakubkrehel/better-ui/GUIDE.md` |
| Whether something should animate, and the values when it should | `vendor/jakubkrehel/better-motion/GUIDE.md` |
| Several elements animating together: staggers, entrances, view swaps | `vendor/emilkowalski/choreograph/GUIDE.md` |
| The interface feels slow or over-animated | `vendor/emilkowalski/remove-animations/GUIDE.md` |
| Drag, swipe, sheets, drawers | `vendor/emilkowalski/gestures/GUIDE.md` |
| Spring motion, momentum and translucent materials in the Apple manner | `vendor/emilkowalski/apple-design/GUIDE.md` |
| Component polish no narrower guide covers: press and hover states, popovers, tooltips | `vendor/emilkowalski/emil-design-eng/GUIDE.md` |
| A web app that should feel native on a phone | `vendor/emilkowalski/mobile-native/GUIDE.md` |
| See one component in every state it can reach | `vendor/jakubkrehel/state-machine/GUIDE.md` |
| Stress one component with worst-case content | `vendor/jakubkrehel/break/GUIDE.md` |
| Compare three different versions of one component | `vendor/jakubkrehel/variant/GUIDE.md` |
| Write or update `DESIGN.md` from the project as it stands | `vendor/ibelick/create-design-md/GUIDE.md` |
| Turn the design corrections the user made this session into rules | `vendor/emilkowalski/learn-taste/GUIDE.md` |

## 3. Reading a guide

Each guide was written to be installed as its own skill. Here it is a file you were sent to, which changes how to read
five things in it:

- **Another skill's name.** A name in code font, such as `better-layout` or `interface-review`, means the guide in the
  folder of that name. Find it in the table and read its `GUIDE.md`; do not look for an installed skill. A link such as
  `../choreograph/SKILL.md` means `../choreograph/GUIDE.md`.
- **A name or link the table does not have.** `animate`, `review-animations`, `pick-ui-library` and a few others are
  not bundled. Carry on without them, and say what went uncovered if it matters to the result. Do not rebuild their
  advice from memory. Installing a skill is the user's call.
- **"Only the user can start this."** Some guides say that only the user can invoke them, or that another skill cannot
  start them. This router starts them when the request matches their row. Where `better-interface` says to ask the user
  to run `interface-review`, read `interface-review` yourself.
- **A fixed first reply.** Several guides open by telling you to answer with a set greeting and wait. That is for
  someone who invoked the skill with no question. You have a request, so skip the greeting and do the work.
- **`$ARGUMENTS`.** It means the files or target the user named.

This skill runs nothing and fetches nothing of its own. One guide tells you to download and run a package:
`create-design-md` checks its output with `npx @google/design.md`. Ask before running that. If the user declines, or
there is no network, write `DESIGN.md` to the format the guide describes and say it was not linted. The guide's rule
about holding the document back until lint passes does not apply then.

## 4. Where the guides disagree

- **Capitalization.** `web-interface-guidelines` asks for Title Case on headings and buttons. `better-writing` and
  `frontend-design` default to sentence case. Keep what the project already does; with no convention, use sentence case.
- **Dense tools.** `frontend-design` treats uppercase labels, middle-dot metadata and monospace data labels as signs of
  a generated page. That is advice about choosing a look for a new page. In a tool people work in all day, such as a
  queue, a console or a keyboard-driven workbench, those devices often carry the hierarchy. Leave them where the
  project uses them, and do not use that guide to restyle such a tool.
- **Motion on frequent actions.** `emil-design-eng` and `apple-design` describe rich motion. `better-motion` and
  `remove-animations` say that keyboard actions, and anything seen many times a day, should not animate. On those
  surfaces the second pair wins.
- **Native toolkits.** The guides are written for the web. In SwiftUI, AppKit or another native toolkit, keep the
  platform's own controls and apply the principle, not the CSS.
