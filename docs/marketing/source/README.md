# TOLK README artwork

Run these commands in the repository root with Python 3, Node.js 20+, Chrome, Playwright for Node and FFmpeg on PATH. The renderer uses the repository's keyboard renders, embedded fonts and desktop HTML. If Playwright is installed outside Node's module path, set PLAYWRIGHT_PATH to its package directory.

```sh
python native/pearl/bundle.py
node docs/marketing/source/render.cjs
```

Pass one or more names to rebuild a subset, for example `node docs/marketing/source/render.cjs typo layout`. The available groups are `covers`, `ui`, `typo`, `layout`, `tab`, `context` and `guard`.

The five animations are illustrations at 20 fps. Pauses make the examples readable and do not represent inference times. The desktop captures use the Pearl interface with a fixed test sentence and a simulated desktop bridge. No user profile is loaded. The two README files select localized covers and a desktop screenshot by color scheme.

The social preview file in `docs/marketing` is separate from the README covers. Changing it in Git does not update GitHub's social preview setting.
