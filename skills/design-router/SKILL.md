---
name: design-router
description: Use for user interface work in any project. Covers new screens and visual direction, layout, typography, color, motion, gestures, interface copy, accessibility, mobile web polish, reviewing a screen or a UI change, stress-testing one component's states and content, and writing or updating DESIGN.md. Reads the project's DESIGN.md first, then routes to the bundled design guides that fit the request. Plain Markdown with no scripts. Not for backend-only work.
license: MIT, in LICENSE. Bundled guides keep their authors' licenses, in vendor/<source>/LICENSE.
---

# Design router

This skill holds design guides written by other people and picks the ones a request needs. The guides live in
`vendor/` next to this file, one folder each, and each starts at `GUIDE.md`. Resolve every path here against the folder
that contains this file.

The guides are copied unchanged from skills their authors publish separately, so each is written as if it were installed
alone. Section 3 says what that changes.

`last-check.txt`, next to this file, holds the date a weekly job last checked the guides against their authors'
versions. If that date is more than 21 days before today, tell the user so in one line, once in a conversation, and
carry on: either this copy has stopped updating, or the job is failing at
<https://github.com/penumbral-labs/design-crew/actions/workflows/upstream.yml>. If you do not know today's date, run
`date +%F`. If you cannot find it out, or the file is missing, say nothing.

## 1. Start from the project

Read `DESIGN.md` at the root of the project before any guide, if the project has one. When the request is to review
something other than the working tree, such as a pull request, a branch that is not checked out, staged files or a
range of commits, read the `DESIGN.md` that change started from, not the one in the working tree. If the change
also edits `DESIGN.md`, those edits are under review like the rest of it, not rules the project has agreed. Judge the
interface by the rules the change started from, and report each rule it adds, drops or loosens as a finding, naming
the interface changes that depend on it.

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

When the request is to add to or change an interface that already has a look, the project decides how it looks.
Follow its components, its tokens and its `DESIGN.md`, and do not read a guide to choose a look they already settle.
Guides that do a job, such as a review, an accessibility pass or a page for trying out a component, apply as usual.

Say in one line which guides you read, so the user can redirect a wrong pick.

Five guides are marked by their authors as started by the user only: `interface-review`, `state-machine`, `break`,
`variant` and `learn-taste`. Use one when the user asks for what its row describes, never as a step inside other work.

| The request | Read |
| --- | --- |
| A new screen, page or visual direction, where there is no established look to follow | `vendor/anthropics/frontend-design/GUIDE.md` |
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
| Build alternative versions of one component for the user to try | `vendor/jakubkrehel/variant/GUIDE.md` |
| Write or update `DESIGN.md` from the project as it stands, or from a public site | `vendor/ibelick/create-design-md/GUIDE.md` |
| Turn the design corrections the user made this session into rules | `vendor/emilkowalski/learn-taste/GUIDE.md` |

## 3. Reading a guide

Each guide was written to be installed as its own skill. Here it is a file you were sent to, which changes how to read
five things in it:

- **Another skill's name.** A name in code font, such as `better-layout` or `interface-review`, means the guide in the
  folder of that name, not an installed skill. Read that guide when the guide you are in hands work to it or your task
  needs what it covers. A name that only says where a topic lives ("contrast belongs to `better-colors`") is not a
  reason to read it. A link such as `../choreograph/SKILL.md` means `../choreograph/GUIDE.md`, starting from the
  folder of the guide that holds the link.
- **A name or link the table does not have.** `animate`, `review-animations`, `pick-ui-library` and a few others are
  not bundled. Carry on without them, and say what went uncovered if it matters to the result. Do not rebuild their
  advice from memory. Installing a skill is the user's call.
- **"Only the user can start this."** Some guides say that only the user can invoke them, or that another skill cannot
  start them. This router starts them when the request matches their row. Where `better-interface` says to ask the user
  to run `interface-review`, read `interface-review` yourself.
- **A fixed first reply.** Several guides open by telling you to answer with a set greeting and wait. That is for
  someone who invoked the skill with no question. You have a request, so skip the greeting and do the work.
- **`$ARGUMENTS`.** It means the files or target the user named.

Apart from that `date`, reading this skill, and the guides bundled with it wherever it is installed, runs nothing,
and none of it contacts a server. Some guides tell you to do one or the other. Before any of the following, say what
you are about to do and wait for a yes, unless the user's request already asked for it:

- **Run a package from the network.** `create-design-md` calls `npx @google/design.md`: `spec` before it writes
  anything, `lint` and `export` afterwards, and `diff` when it updates an existing file. Ask once, before the first.
  Without a yes, or without a network, skip them all, write `DESIGN.md` to the format the guide itself describes, and
  say that it was not linted or exported. The guide's rule about holding the document back until lint passes does not
  apply then. This waives the checks, not the evidence: writing from a public site still needs the rendered page, or
  screenshots or source from the user.
- **Contact the git remote.** `interface-review` may run `gh`, `git fetch` or `git remote set-head` to find a default
  branch, deepen a shallow clone or fetch a pull request. When a pull request is the thing to review, the request
  asks for that. When the changes to review are local, it does not, even if the request mentions a pull request:
  use the refs already in the clone, and if they are not enough, ask.
- **Install a dependency.** `gestures` recommends a drawer library. Adding a package to the project is the user's call.
- **Read or write outside the project.** `learn-taste` may read earlier session transcripts under the home directory,
  and `interface-review` may create a worktree under `/tmp` for a rendered check. This skill's own files are not
  covered: read them freely.

## 4. Where the guides disagree

- **Capitalization.** `web-interface-guidelines` asks for Title Case on headings and buttons. `better-writing` and
  `frontend-design` default to sentence case. Keep what the project already does; with no convention, use sentence case.
- **Dense tools.** `frontend-design` treats uppercase labels, middle-dot metadata and monospace data labels as signs of
  a generated page. That is advice about choosing a look for a new page. In a tool people work in all day, such as a
  queue, a console or a keyboard-driven workbench, those devices often carry the hierarchy. Leave them where the
  project uses them, and do not use that guide to restyle such a tool.
- **Motion on frequent actions.** `emil-design-eng` and `apple-design` describe rich motion. `better-motion` and
  `remove-animations` grade it by how often it is seen. Keyboard actions, and things seen a hundred times a day such
  as switching tabs or moving between list rows, get no animation. Things seen tens of times a day, such as a hover,
  get at most a barely visible one: a short change of color or opacity. On those surfaces the second pair wins.
- **Spring bounce.** `better-motion` says a spring's bounce is always `0`. `gestures` allows a slight bounce when a
  drag is released, and none anywhere else. Keep the project's value if it has one. Otherwise `gestures` decides for
  the release of a drag, and `better-motion` for every other spring.
- **Two guides write `DESIGN.md`.** `create-design-md` defines the file: YAML frontmatter, then an Overview, then
  sections with set names in a set order. `learn-taste` adds rules under topic headings of its own, such as `Color`
  where the format has `Colors`. When `learn-taste` adds to an existing file, it keeps that file's headings. When it
  would create the file, write the frontmatter and Overview that `create-design-md` describes, and put each rule
  under that format's heading for its topic. Add a heading of `learn-taste`'s only where the format has none.
- **Native toolkits.** The guides are written for the web. In SwiftUI, AppKit or another native toolkit, keep the
  platform's own controls and apply the principle, not the CSS.
