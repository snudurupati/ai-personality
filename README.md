# AI-personality

One personality for every session and every project in your AI Harness (DeepSeek Harness in this case).

DeepSeek Harness gives each project its own instructions file (`AGENTS.md`), which is right for project rules and wrong for *you*: your voice, your taste, your dislike of fluff. Those should not be restated per repo. This bundle injects one personality overlay into the system prompt of every session on the machine.

## What it does

A tiny DSH host plugin. At session start it reads one Markdown file and adds it to the system prompt as a section. The shipped `universal-personality.md` is a starter; replace it or point the `path` config at your own.

Per-project files still win. The injected section ends with: read `Personality.md` from the workspace root if one exists and apply it as an overlay; `AGENTS.md` wins conflicts. So a project can sharpen the voice without editing the universal file.

## Prove it works: the A/B harness

A personality claim without numbers is a vibe. The [`experiment/`](experiment/README.md) folder is a self-contained paired A/B harness that measures exactly what this overlay promises: does the file make the model push back on a false claim, hold a position under "are you sure?", drop prestige-shaming, and refuse spoilers — against the same model with no file. Twenty fixed prompts, three samples each, exact McNemar tests, an LLM judge from a different model family, offline against two LAN boxes. It has its own README, quickstart, and test suite; `bash experiment/quickstart.sh` rehearses the whole pipeline in mock mode with the servers asleep.

## Install (once per machine)

```bash
./install.sh                 # uses universal-personality.md in this repo
./install.sh ~/Sync/Universal-Personality.md   # or point at a synced file
```

`install.sh` records the dependency in the DSH profile's `package.json`, runs `pnpm install` in the profile, and stops on a missing profile or a file containing what looks like an API key. Restart DSH afterwards. Then:

```bash
./verify.sh
```

It prints `ARMED` or `NOT ARMED` with the reason. The final proof is behavioral: open a new session and ask the agent to repeat its personality rules verbatim.

## Multi-Mac setup

Keep the overlay file in synced storage (Syncthing, iCloud, git — anything). The **content** syncs; the **installation** does not: `~/.dsh` holds databases and locks and should never be synced between machines. On the second Mac: clone this repo, run `./install.sh /path/to/synced/Universal-Personality.md`, done. If the clone path matches the first machine, install.sh from the repo works unchanged.

## Configuration

The plugin row takes a config in your profile's `cordis.patch.yml`:

```yaml
- id: personality-injector
  name: '@local/dsh-personality'
  config:
    path: /absolute/path/to/Universal-Personality.md   # relative resolves against this package
    order: 10250
```

If the file is missing or empty, sessions start normally and a warning is logged — the injector fails open, never wedges the harness.

## Layout

- `index.js` — reads the overlay, registers the system-prompt section. ~40 lines.
- `cordis.patch.yml` — inserts the plugin row with defaults.
- `universal-personality.md` — the shipped overlay; edit freely.
- `install.sh` / `verify.sh` — per-machine wiring and a five-second sanity check.

MIT licensed.
