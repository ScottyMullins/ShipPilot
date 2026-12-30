# Contributing

[简体中文](CONTRIBUTING.zh-CN.md)

**Thank you for helping.** Bug reports, translations, documentation and code are all welcome.

## Before you start

- **Small fix?** Open a pull request straight away.
- **New feature or a change to how a role works?** Open an issue first, so nobody builds the same thing twice.
- **Looking for something to do?** The [roadmap](docs/ROADMAP.md) lists what is wanted and what is not.

## Make a change

1. **Fork and branch** from `main`.
2. **Set up** as described in the [README](README.md#run-from-source).
3. **Change the source, not the build.** Edit `console`, then run `npm.cmd run build` so `public` matches.
4. **Write both languages.** Every new sentence needs Chinese in the component and English in [`console/english.json`](console/english.json). The Windows program uses [`pilot/desktop_en.json`](pilot/desktop_en.json).
5. **Run** `.\verify-baseline.cmd --mode fast`.
6. **Open a pull request** and fill in the template.

## Credit contributors

Keep the human contributor as the primary author. For commits developed with Codex, add a blank line before this trailer and retain it when squashing. Use it only on changes Codex helped write.

```text
Co-authored-by: Codex <noreply@openai.com>
```

## House rules

| Rule | Why |
| --- | --- |
| **Never overwrite evidence.** Add a new record instead | A record that can change proves nothing |
| **Keep the second person.** Do not let anyone approve their own request | It is the core promise of the product |
| **Store codes, not names.** Write `ST-03` as usual. Pages put in the name people chose | Renaming must never touch old evidence |
| **Simulated data only.** No real labels, faces, addresses or footage | The repository is public |
| **One way into each page.** Do not add shortcuts to a page that has a menu entry | People learn one route and remember it |
| **Use the shared scale** at the top of [`console/style.css`](console/style.css) | Colours, sizes and buttons stay consistent |
| **Lead with the point.** Bold the words that matter. Break up long paragraphs | Warehouse staff read while standing |

## Tests

- **Older tests are frozen.** The full run expects exactly the tests in `tests/baseline/v1.2.0.json` and compares them with archived reports. Do not add, rename or remove tests in those files.
- **New tests go into a newer file** and into its list, usually under `tests/baseline`. Say so in the pull request.
- **Browser checks find elements by `data-testid`.** Keep existing ids when you move things around.

By contributing, you agree that your work is released under the [MIT License](LICENSE).
