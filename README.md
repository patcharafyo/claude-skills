# Claude skills

Personal skills for Claude Code and the Claude app. Each folder under `skills/` is one
skill: a `SKILL.md` with its instructions, plus any templates, references and scripts
it uses.

| Skill | What it does |
| --- | --- |
| [architecture-diagram](skills/architecture-diagram/SKILL.md) | **v4.2.0** builds a searchable offline architecture guide and editable draw.io sheets from one model. Scroll through every diagram on a single page, jump by name and expand connection details beside each diagram. Includes timed playback, cost estimates and the classic renderer. |

Use the skill in this checkout or try the [full synthetic architecture](skills/architecture-diagram/examples/full-system.json) locally with Python 3.10 or newer.

```bash
cd skills/architecture-diagram
python3 scripts/architecture.py build examples/full-system.json --out /tmp/library-demo
python3 scripts/architecture.py check examples/full-system.json --out /tmp/library-demo
```

The full example opens on **The whole system**. Scroll down for each detail diagram. The numbered sidebar follows your place. Use the project name at the top to return to the first diagram. Set the optional model field `appName` to show a shorter name than the document title. Press **⌘ K** or **Ctrl K** to find a service, connection or scenario. Search for **Calendar update**, then open **Results** to review a failed refresh. Use the reader’s Back button to return to playback. All example data is synthetic.

Open `/tmp/library-demo/index.html` in a browser or edit `architecture.drawio` in diagrams.net. See the [graph and results guide](skills/architecture-diagram/reference/graph.md), [engineering guide](skills/architecture-diagram/reference/engineering.md), [model guide](skills/architecture-diagram/reference/model.md), [evidence checks](skills/architecture-diagram/reference/evidence.md) and [delivery checklist](skills/architecture-diagram/reference/delivery.md).

## Use a skill in Claude Code (every project)

Copy the skill into your personal skills folder:

```bash
git clone https://github.com/patcharafyo/claude-skills.git ~/claude-skills
cp -R ~/claude-skills/skills/architecture-diagram ~/.claude/skills/
```

Or link it, so a `git pull` here updates the skill everywhere:

```bash
ln -s ~/claude-skills/skills/architecture-diagram ~/.claude/skills/architecture-diagram
```

New Claude Code sessions pick it up. Ask for it in plain words ("draw the system
diagram for this repo in blue") or call it with `/architecture-diagram`.

## Use a skill in the Claude app (chat)

Zip the skill folder and upload it under **Settings → Capabilities → Skills**:

```bash
cd ~/claude-skills/skills && zip -r ~/Downloads/architecture-diagram.zip architecture-diagram -x '*.DS_Store' '*/__pycache__/*' '*.pyc'
```

The app keeps its own copy, so upload again after changing the skill.

## Change a skill

Edit the files under `skills/<name>/`, then commit and push. If you copied the skill
rather than linking it, copy it into `~/.claude/skills/` again.

For `architecture-diagram`, check the colours after any change to the template's styles:

```bash
python3 skills/architecture-diagram/scripts/accent.py check skills/architecture-diagram/template.html
```
