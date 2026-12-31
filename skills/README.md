# Agent Skill

The skill [`ludic`](ludic/SKILL.md) teaches coding agents to write Ludic: what the catalog has, t-strings, components, handlers, htmx and safe URLs. It is one short file. The files in [`ludic/references`](ludic/references) cover special topics, such as forms, themes, FastAPI, Django, or older versions of Ludic, and agents open them only when they need them.

It describes Ludic 1.7 and newer. What is different in older versions is in [`old-versions.md`](ludic/references/old-versions.md).

## Install as a Claude Code Plugin

```
/plugin marketplace add getludic/ludic
/plugin install ludic@ludic
```

## Install With the `skills` CLI

The [`skills`](https://www.npmjs.com/package/skills) CLI works with many coding agents:

```bash
npx skills add https://github.com/getludic/ludic --skill ludic
```

## Update From `ludic-components` and `ludic-web`

The skill `ludic` replaces these two. Their files only say where the guide is now, because older projects link to them.

- **Claude Code plugin:** update the plugin. It has the new skill, and Claude Code does not show the old ones:

  ```bash
  claude plugin marketplace update ludic
  claude plugin update ludic@ludic
  ```

- **`skills` CLI:** it does not know that the skill has a new name. Remove the old ones and add the new one:

  ```bash
  npx skills remove ludic-components ludic-web
  npx skills add https://github.com/getludic/ludic --skill ludic
  ```

If your own files, such as `AGENTS.md` or `CLAUDE.md`, mention the old names, change them to `ludic`.

## Context7

Agents that look up documentation with [Context7](https://context7.com/getludic/ludic) get the Ludic docs and a short list of rules for writing Ludic code from there.
