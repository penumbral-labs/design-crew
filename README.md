# design-crew

One agent skill, `design-router`, that sends interface work to the design guide written for it. It bundles 22 guides
from five authors as plain Markdown, and an agent usually reads only the one or two a request needs.

It works in any coding agent that loads [Agent Skills](https://agentskills.io): Pi, Claude Code, Codex, Grok Build and
others that read a folder with a `SKILL.md` in it.

## Why one skill

- **One entry in the agent's list.** Installed separately, these guides put 22 descriptions in front of the agent on
  every task, and several claim the same request. Here the agent sees one skill, and a table inside it picks the guide.
- **Text only.** The skill folder holds Markdown, license files, one JSON file and a date. It has no scripts, hooks
  or binaries, so loading it contacts no server, and the most it has the agent run is `date`. A few guides tell the
  agent to run more, such as fetching from the remote during a review of local changes. The router has the agent
  ask first, unless the request already asked for it.
- **Updates without a chore.** A weekly job copies what each upstream holds now and has a model read the change
  for anything that steers an agent away from design work. What passes is committed to `main`. What does not is
  left out, and the skill itself tells you when its guides have gone unchecked for three weeks.

## Install

On your own machine, clone the repository and link the skill folder:

```sh
git clone --depth 1 https://github.com/penumbral-labs/design-crew ~/.local/share/design-crew
mkdir -p ~/.agents/skills
ln -s ~/.local/share/design-crew/skills/design-router ~/.agents/skills/design-router
```

Pi, Codex and Grok Build read `~/.agents/skills`. Claude Code reads `~/.claude/skills`, so link it there as well:

```sh
mkdir -p ~/.claude/skills
ln -s ~/.local/share/design-crew/skills/design-router ~/.claude/skills/design-router
```

To update, run `git -C ~/.local/share/design-crew pull`. The router says so when this copy falls three weeks behind.

A cloud agent starts from a clone of the project and never sees your home directory. To give one the skill, copy
`skills/design-router` into the project's `.agents/skills/` folder (`.claude/skills/` for Claude Code) and commit it.
The folder carries its own license and a `.gitattributes` that keeps git from converting the guides' line endings.
That copy does not update itself. Delete its `last-check.txt`, or the router will keep saying so.

The repository is also a plugin, for agents that install those: the root is an
[Agent Plugin](https://agent-plugins.org), with a `plugin.json` next to `skills/`, and
`.cursor-plugin/marketplace.json` lists it for Grok Build. In Grok Build, open Customize, import this repository
from GitHub and install `design-crew` for your user. Whether a plugin installed that way reaches Grok's cloud agents,
and whether it follows `main` without a refresh, is not yet confirmed.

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

- A guide's entry file is stored as `GUIDE.md`. Upstream it is `SKILL.md`, or `command.md` for Vercel's rules. Codex
  and Grok Build list every `SKILL.md` they find inside a skill folder as a skill of its own, which would put the
  guides back in the agent's list.
- The `agents/openai.yaml` display file in each of jakubkrehel's skills is left out.

The guides refer to each other, and to a few skills that are not bundled, by skill name. The router tells the agent how
to read those references.

## How updates work

`tools/sync.py` does the copying. It needs Python 3.9 or later and git, on macOS or Linux. Run `update` in a clone
no agent reads from, never in the installed one: it replaces the guides on disk before anyone has read them.

```sh
python3 tools/sync.py update             # copy what each upstream branch holds now
python3 tools/sync.py verify             # check the copy against sources.json, offline
python3 tools/sync.py verify --upstream  # also refetch the recorded commits and compare
```

`update` refuses a whole source, and leaves the last good copy in place, when a bundled guide holds anything but plain
`.md` and `.txt` files: a script, a binary, a symbolic link, an executable file, a second `SKILL.md`, or text with
invisible characters. For the text it accepts, it lists the added lines that install or download something, touch an
agent's configuration or touch credentials, and any host linked for the first time. `--report FILE` writes that
list.

It builds the new copy beside the old one and swaps them at the end. A run that is killed before the swap leaves the
old copy in place. One killed during the swap can leave no `vendor` folder until the next run, which first puts the
old copy back.

CI runs `verify --upstream` on every pull request, so a bundled guide always matches what the repository named in
`sources.json` holds at the recorded commit.

Every Monday the `Upstream` workflow runs `update`. When a guide changed, it sends the diff and that list to a
model through `tools/review.py`, which asks one question: would any of this lead an agent to do something other
than design work, such as run or fetch something, touch credentials or configuration, send content somewhere, or
ignore its user? The model gets no tools, only the text.

- **Pass:** the job commits the change to `main`. The commit links to the run, whose summary holds the model's
  reasons.
- **Fail, or no clear answer:** nothing is committed and the run fails, with the reasons in its summary. To take the
  change anyway, run `update` in a clone no agent reads from, read the diff and open a pull request.
- **Taking a change back out:** disable the `Upstream` workflow first and let any run in progress finish, then
  revert the commit. Otherwise the next run takes the same change again. Enable the workflow once upstream no longer
  holds what you took out.

A run that finishes also writes its date to `skills/design-router/last-check.txt`. The router reads that file and
tells the user when the date is more than three weeks old, so a job that keeps failing, or a copy that has stopped
updating, shows up where the skill is used.

The job needs an [OpenRouter](https://openrouter.ai) key in the repository secret `OPENROUTER_API_KEY`. Without one
no change is ever taken: a run that finds one fails. The repository variable `REVIEW_MODEL` names a model other
than the default.

These checks keep a guide from becoming a program, and the model catches what it recognizes as an attack. Neither
can promise that new advice is good, and a model can be fooled by text written to fool it. Pin a commit you have
read if that matters to you.

To add a guide, work in a clone no agent reads from. Add it to `sources.json`, give it a row in the table in
`skills/design-router/SKILL.md`, run `update`, and add it to the table and the count in this README. `verify` fails
when `sources.json`, the router's table and the files on disk disagree.

## Develop

```sh
python3 -m unittest discover -s tests
```

The tests build throwaway git repositories and a stand-in for the model service, and use no network. They need
Python 3.9 or later and git.

## License

The router, the tooling and the tests are MIT; see [LICENSE](LICENSE), which is also in the skill folder. Each bundled
guide keeps its author's license, which is in `skills/design-router/vendor/<source>/LICENSE`.
