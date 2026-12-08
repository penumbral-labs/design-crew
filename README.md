# design-crew

One agent skill, `design-router`, that sends interface work to the design guide written for it. It bundles 22 guides
from five authors as plain Markdown, and an agent reads only the one or two a request needs.

It works in any coding agent that loads [Agent Skills](https://agentskills.io): Pi, Claude Code, Codex, Grok Build and
others that read a folder with a `SKILL.md` in it.

## Why one skill

- **One entry in the agent's list.** Installed separately, these guides put 22 descriptions in front of the agent on
  every task, and several claim the same request. Here the agent sees one skill, and a table inside it picks the guide.
- **Text only.** The skill folder holds Markdown, license files and one JSON file. It has no scripts, hooks or
  binaries, and nothing in it contacts a server.
- **Updates you can read.** When an upstream guide changes, a weekly job pushes the change to a branch and opens an
  issue that links to it. The diff is the upstream author's change, and nothing reaches `main` until someone opens
  that pull request and merges it.

## Install

On your own machine, clone the repository and link the skill folder:

```sh
git clone --depth 1 https://github.com/penumbral-labs/design-crew ~/.local/share/design-crew
mkdir -p ~/.agents/skills
ln -s ~/.local/share/design-crew/skills/design-router ~/.agents/skills/design-router
```

Pi, Codex and Grok Build read `~/.agents/skills`. Claude Code reads `~/.claude/skills`, so link it there as well:

```sh
ln -s ~/.local/share/design-crew/skills/design-router ~/.claude/skills/design-router
```

To update, run `git -C ~/.local/share/design-crew pull`.

A cloud agent starts from a clone of the project and never sees your home directory. To give one the skill, copy
`skills/design-router` into the project's `.agents/skills/` folder (`.claude/skills/` for Claude Code) and commit it.
That copy does not update itself.

The repository root is also an [Agent Plugin](https://agent-plugins.org): a `plugin.json` next to `skills/`.

## What it bundles

| Source | Guides | License |
| --- | --- | --- |
| [jakubkrehel/skills](https://github.com/jakubkrehel/skills) | `better-interface`, `interface-review`, `better-accessibility`, `better-layout`, `better-writing`, `better-typography`, `better-colors`, `better-ui`, `better-motion`, `state-machine`, `break`, `variant` | MIT |
| [emilkowalski/skills](https://github.com/emilkowalski/skills) | `emil-design-eng`, `choreograph`, `apple-design`, `remove-animations`, `mobile-native`, `gestures`, `learn-taste` | MIT |
| [ibelick/skills](https://github.com/ibelick/skills) | `create-design-md` | MIT |
| [vercel-labs/web-interface-guidelines](https://github.com/vercel-labs/web-interface-guidelines) | `web-interface-guidelines` | MIT |
| [anthropics/skills](https://github.com/anthropics/skills) | `frontend-design` | Apache-2.0 |

Each guide is copied byte for byte from the commit recorded in `skills/design-router/vendor/sources.json`. Two things
differ from upstream:

- A guide's `SKILL.md` is stored as `GUIDE.md`. Codex and Grok Build list every `SKILL.md` they find inside a skill
  folder as a skill of its own, which would put all 22 back in the agent's list.
- The `agents/openai.yaml` display files in jakubkrehel's skills are left out.

The guides refer to each other, and to a few skills that are not bundled, by skill name. The router tells the agent how
to read those references.

## How updates are checked

`tools/sync.py` does the copying. It needs Python 3.9 or later and git.

```sh
python3 tools/sync.py update             # copy what each upstream branch holds now
python3 tools/sync.py verify             # check the copy against sources.json, offline
python3 tools/sync.py verify --upstream  # also refetch the recorded commits and compare
```

`update` refuses a whole source, and leaves the last good copy in place, when a bundled guide holds anything but plain
`.md` and `.txt` files: a script, a binary, a symbolic link, an executable file, a second `SKILL.md`, or text with
invisible characters. For the text it accepts, it lists the added lines that install or download something, touch an
agent's configuration or touch credentials, and any host linked for the first time. The weekly issue opens with that
list.

CI runs `verify --upstream` on every pull request, so a bundled guide always matches what the repository named in
`sources.json` holds at the recorded commit.

These checks keep a guide from becoming a program. They cannot tell whether new advice is good, or whether a
sentence is written to mislead an agent. Reading the pull request is the check for that.

To add a guide, add it to `sources.json`, give it a row in the table in `skills/design-router/SKILL.md`, and run
`update`. `verify` fails when the table and the bundled guides disagree.

## Develop

```sh
python3 -m unittest discover -s tests
```

The tests build throwaway git repositories and use no network.

## License

The router, the tooling and the tests are MIT; see [LICENSE](LICENSE). Each bundled guide keeps its author's license,
which is in `skills/design-router/vendor/<source>/LICENSE`.
