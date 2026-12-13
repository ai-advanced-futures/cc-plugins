# Last30days

This folder contains `last30days` version 4.8.1 from
[mvanhorn/last30days-skill](https://github.com/mvanhorn/last30days-skill/tree/28fc8d4f40f8a9b53278e562075b78fe333ee417/skills/last30days).
It includes the Python engine and reference files, not only the skill prompt.
The instructions are unchanged, and the `description` line says when to use the skill. [NOTICE](NOTICE) lists the source commit and
Python lint and safety fixes. [LICENSE](LICENSE) holds the upstream MIT license.

## Use

Install this plain skill from the public marketplace:

```bash
$ npx skills add ai-advanced-futures/cc-plugins --skill last30days
```

In a host that supports slash commands, start with `/last30days TOPIC`.
Replace `TOPIC` with the subject that you want to research.

## Requirements

The engine requires Python 3.12 or later. Basic research does not require
a source API key. Other sources can require extra tools, source credentials,
or paid API calls. The skill guides setup when you first use it. This copy
does not install tools, configure credentials, or enable browser access.

Existing provider keys in the environment can enable paid source requests
and reranking. Review the
[upstream setup reference](references/setup-wizard.md) before a live run.
Browser-session access requires your consent.

This copy uses the upstream distribution archive. It omits the example media
that upstream excludes from that archive, the repository test suite, the MCP
server, the optional Rust source, and release tools. For those parts, use the
pinned [upstream repository](https://github.com/mvanhorn/last30days-skill/tree/28fc8d4f40f8a9b53278e562075b78fe333ee417).
