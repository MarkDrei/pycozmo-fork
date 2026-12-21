# CLAUDE.md – pycozmo

Fork of [zayfod/pycozmo](https://github.com/zayfod/pycozmo): a pure-Python communication library,
alternative SDK and application for the Anki/DDL **Cozmo** robot. No Anki app, cloud or `cozmoclad` needed;
it talks to the robot directly over its UDP protocol.

## Environment caveat
The robot is a Wi-Fi access point; a client must join its network and reach `172.31.1.1` (UDP). Anything needing
real hardware (examples, `pycozmo_app.py`, `pycozmo_update.py`) only works on a machine in the robot's Wi-Fi.
Without a robot: code, unit tests, lint, docs, and the off-line renderer (`tools/pycozmo_render.py`).

## Fork additions
- `pycozmo/anim_renderer.py`: renders animation clips to per-frame robot states (display, head, lift, lights,
  body motion, sound) without a robot; `tools/pycozmo_render.py` makes MP4/GIF previews from it.
- `pycozmo/audiokinetic/resolver.py`: maps Wwise event IDs from animations to WEM sound files. Decoding them needs
  [vgmstream](https://github.com/vgmstream/vgmstream) (`vgmstream-cli` on the PATH or `PYCOZMO_VGMSTREAM`).
- The Cozmo resources (`pycozmo_resources.py download`) are Anki/DDL property: never commit them or rendered
  output of them.
- Keep changes upstream-friendly: each feature/fix in its own commit so it can be offered to zayfod as a PR.

## Commands
Python >= 3.11. Use a local venv (`.venv/` is ignored by flake8; keep it out of git):
```
uv venv && uv pip install -e . --group dev   # or: pip install -e . --group dev (pip >= 25.1)
flake8            # max line length 120, config in .flake8
mypy              # config in pyproject.toml
pytest            # tests live in pycozmo/tests/
pycozmo_resources.py download   # animation/sound resources, only needed for animations/audio at runtime
```
CI (`.github/workflows/pythonpackage.yml`) runs flake8, mypy, pytest on PRs to `master`, plus package and
Sphinx docs builds (`sphinx-build -W` → doc warnings fail). Keep all of them green.
`opencv-python` is large; delete the venv when done if disk space is tight.

## Architecture (see docs/architecture.md)
Multithreaded, three layers, each usable on its own:
1. **Connection layer** (`conn.py`, `frame.py`, `window.py`): UDP socket, send/receive threads with sliding
   windows and resends, connection thread dispatching packets to handlers, pings.
2. **Client/SDK layer** (`client.py`, `anim_controller.py`, `camera.py`, `audio.py`, `image_encoder.py`,
   `procedural_face.py`, `lights.py`, `object.py`): commands, event handlers, camera image reconstruction,
   display/audio encoding; animation controller syncs images, audio and lights at 30 fps.
3. **Application layer** (`brain.py`, `behavior.py`, `activity.py`, `emotions.py`): reactions, behaviors,
   personality engine, off-board CV.
Entry points: `pycozmo.connect()` in `run.py`, examples in `examples/`, CLI tools in `tools/`.

## Generated code – do not edit by hand
- `pycozmo/protocol_encoder.py` is generated from `protocol_declaration.py` (AST in `protocol_ast.py`).
  Change the declaration, then regenerate: `cd tools && python pycozmo_protocol_generator.py`
  (it writes `../pycozmo/protocol_encoder.py`).
- `pycozmo/CozmoAnim/` is generated FlatBuffers code (excluded from flake8/mypy).

## Docs
`docs/`: `protocol.md` (wire protocol), `functions.md` / `offboard_functions.md` (feature lists),
`hardware_versions.md`, `versions.md` (firmware), `capturing.md` (sniffing app↔robot traffic), `esp8266.md`.
Sphinx sources in `docs/source/`. Changelog in `CHANGES.md`.

## Conventions
- PEP 8, line length 120, docstrings and tests encouraged (see CONTRIBUTING.md).
- Keep changes upstream-friendly (small, focused commits) so they could be offered back to zayfod later.

## Upstream contributions (PRs to zayfod/pycozmo)
Lessons from zayfod's reviews; apply them before opening or updating a PR.
- Read upstream's current `AGENTS.md` and `CONTRIBUTING.md` first (`git show upstream/master:AGENTS.md`); they
  change. Rebase the PR branch onto `upstream/master` and account for related fixes zayfod made in the meantime.
- Every fix gets a test that **fails without the fix**: run the new test against the upstream code before pushing.
- Find the actual trigger and describe it accurately, with the same wording in the code comment, commit message,
  CHANGES.md and PR description. Check claims ("happens when …") with a minimal reproduction.
- Fix the whole class of bug, not the one call site: look for sibling code paths with the same failure and cover
  them with one shared helper where it fits.
- Tests: use the named properties and public API (`face.eyes[0].lids[0].bend = -0.5`), not raw indices like
  `params[5 + 15]`; annotate test methods with `-> None`; match the style of the existing test files.
- Measure the effect on the stock resources locally (e.g. how many keyframes/clips are affected), but keep tests
  synthetic.
- One short CHANGES.md entry at the top of "Unreleased".
