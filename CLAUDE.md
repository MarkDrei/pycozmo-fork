# CLAUDE.md – pycozmo

Fork of [zayfod/pycozmo](https://github.com/zayfod/pycozmo): a pure-Python communication library,
alternative SDK and application for the Anki/DDL **Cozmo** robot. No Anki app, cloud or `cozmoclad` needed;
it talks to the robot directly over its UDP protocol.

## Environment caveat
The robot is a Wi-Fi access point; a client must join its network and reach `172.31.1.1` (UDP). Anything needing
real hardware (examples, `pycozmo_app`, `pycozmo_update`) only works on a machine in the robot's Wi-Fi.
Without a robot: code, unit tests, lint, docs, and the off-line renderer (`pycozmo_render`).

## Fork state
Fork master = `upstream/master` + our open upstream PRs (none right now) + fork-only files (this file, README
note, `.gitignore`). Sync it by merging `upstream/master` and the PR branches, never by rewriting master
(cozmo-simulator pins commits).
- Merged upstream and used by cozmo-simulator: #93 `pycozmo/anim_renderer.py` + `pycozmo_render`, #94
  `pycozmo/audiokinetic/resolver.py` (`EventResolver`) + `pycozmo/anim_audio.py` (`AnimAudioMixer`, 22,320 Hz;
  needs the WWise Vorbis codebooks from `pycozmo_resources download`).
- Robot playback with sound is upstream (#149, by zayfod): `Client.load_anims()` creates `anim_audio_mixer`,
  `play_anim()` mixes per play and sends one `OutputAudio` per frame (`audio.encode_pcm()`).
- Remaining follow-ups zayfod suggested on #94 (separate PRs): parse `probabilities` as any iterable in
  `anim_encoder` and drop the workaround in `anim_audio._pick_event()`; public `audio.resample()`; per-sound WWise
  volume from the soundbanks (overlapping sounds clip slightly).
- Check `git log upstream/master` before building a follow-up: zayfod often implements them himself within hours.
- The Cozmo resources (`pycozmo_resources download`) are Anki/DDL property: never commit them or rendered output
  of them.

## Commands
Python >= 3.11. Use a local venv (keep it out of git). See AGENTS.md (upstream's agent guide) for layout and rules.
```
pip install -e . --group dev   # pip >= 25.1
ruff check        # line length 120
mypy              # strict mode
pytest            # tests live in tests/
pycozmo_resources download   # resources and codebooks, only needed for animations/audio at runtime
```
CI (`.github/workflows/pythonpackage.yml`) also builds the package and the Sphinx docs (`sphinx-build -W`).

## Upstream contributions (PRs to zayfod/pycozmo)
Lessons from zayfod's reviews; apply them before opening or updating a PR.
- **`git fetch upstream` right before** rebasing, pushing or opening a PR, and read the new commits: upstream moves
  fast (31 commits in one day), and zayfod fixes bugs he sees in our forks himself (#129 made our timing PR moot).
  Search upstream's log and PRs for the same fix before opening one.
- Read upstream's current `AGENTS.md` and `CONTRIBUTING.md` (`git show upstream/master:AGENTS.md`) every time; they
  change. Rebase onto `upstream/master` and adopt its current layout and tooling (since Dec 2026: ruff instead of
  flake8, mypy strict, tests in `tests/`, CLI tools in `pycozmo/tools/` as `pycozmo_*` scripts).
- **No session links and no "Generated with Claude Code" lines** in commits or PR descriptions (AGENTS.md, and the
  user's wish for all repos). Credit Claude only with the `Co-Authored-By` trailer in commit messages.
- Every fix gets a test that **fails without the fix**: run the new test against the upstream code before pushing.
  Test the actual bug site (e.g. play through `Client.play_anim_ppclip()`), not only a new helper.
- Find the actual trigger and describe it accurately, with the same wording in the code comment, commit message,
  CHANGES.md and PR description. Check claims ("happens when …") with a minimal reproduction, and against upstream's
  behaviour, not against an earlier version of our own PR.
- Fix the whole class of bug, not the one call site: look for sibling code paths with the same failure and cover
  them with one shared helper where it fits. No duplicated logic; use `functools.lru_cache` rather than own caches.
- Tests: pytest style (plain `assert`, `pytest.approx`, `tmp_path`, parametrize), no `unittest.TestCase`; named
  properties and the public API (`face.eyes[0].lids[0].bend = -0.5`), not raw indices; `-> None` on test methods;
  match the existing test files.
- Code: module order docstring, imports, `__all__`, constants, variables, classes, functions (no module-level work
  between functions, e.g. load fonts lazily); no nested functions; must run on any OS (no hard-coded system paths,
  POSIX paths for ffmpeg lists). Import PyCozmo modules one per line (`from pycozmo import audio`), never several in
  one statement, also in tests. Kill subprocesses (ffmpeg) when writing to them fails or is interrupted.
- Re-read AGENTS.md after every upstream fetch: zayfod adds rules there, and re-applies them to merged PRs in
  follow-up cleanups (#147 after #93). Diff it with `git diff <old> upstream/master -- AGENTS.md`.
- Measure the effect on the stock resources locally (e.g. how many keyframes/clips are affected), but keep tests
  synthetic.
- One short CHANGES.md entry in "Unreleased", placed where upstream currently adds them (now: at the end). Docs
  (e.g. README tool list) in the same PR.
- Keep independent changes in separate PRs (e.g. a tool vs. a playback fix).
- Reuse what the package has instead of writing a second version: extend existing readers (e.g. `SoundBankReader`)
  rather than parsing the format again, use `audio._resample()` rather than `np.interp`, raise the package's
  exceptions (`AudioKineticIOError`).
- Build features for the robot, not only for off-line tools: library code goes in its own module with robot defaults
  (e.g. `audio.SAMPLE_RATE`), and tools build on it.
- No module-level caches that never shrink: keep caches on an object, bounded (`functools.lru_cache`), keyed by
  everything that affects the result. Catch specific exceptions and log failures instead of `except Exception` +
  `noqa` and silent skipping.
- Shared test helpers go in modules in `tests/`, not imported from other test files. Run the Sphinx build
  (`sphinx-build -W --keep-going -b html docs/source <out>`; needs `Sphinx myst-parser`, not in the simulator venv)
  when adding modules to `docs/source/api.rst`.
- Edge cases worth a test: a movement interrupted by the next keyframe, cleanup on failure.
- zayfod's decision: face interpolation is off-line only (renderer); robot playback sends procedural face keyframes
  as they are. Anki's Vector engine interpolates per tick (`faceLayerManager.cpp`); revisit only with a test on a
  real robot.
