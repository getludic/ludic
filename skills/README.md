# Agent Skills

Ludic ships two skills for coding agents:

- [`ludic-components`](ludic-components/SKILL.md): building components. Covers t-string templating, `Component` / `ComponentStrict` typing, the catalog widgets, htmx attributes and the boundary between trusted (`Safe`) and untrusted content.
- [`ludic-web`](ludic-web/SKILL.md): building web apps. Covers `LudicApp`, typed `Endpoint` classes, the FastAPI and Django integrations, parsers and responses, htmx response patterns and safe URL generation (a forged Host header must not change links).

## Install With the `skills` CLI

The [`skills`](https://www.npmjs.com/package/skills) CLI works with any coding agent it supports. Install one skill:

```bash
npx skills add https://github.com/getludic/ludic --skill ludic-components
npx skills add https://github.com/getludic/ludic --skill ludic-web
```

Install both at once:

```bash
npx skills add https://github.com/getludic/ludic --skill ludic-components --skill ludic-web
# or, equivalently:
npx skills add https://github.com/getludic/ludic --skill '*'
```

## Install as a Claude Code Plugin

```
/plugin marketplace add getludic/ludic
/plugin install ludic@ludic
```

Once installed, the agent picks the relevant skill up when you ask it to write or modify Ludic code.

## Context7

Agents that look up documentation with [Context7](https://context7.com/getludic/ludic) get the Ludic docs and a short list of rules for writing Ludic code from there.
