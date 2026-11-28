# Contributing

This project is for all Roblox genres. Examples should explain their creative
brief instead of assuming horror, combat, realism, or loudness is desirable.

Run `python -m unittest discover -v` and `python studio/build_plugin.py` before a
pull request. Commit the regenerated plugin with its Luau sources. Provider tests
must be offline by default; never require contributor API keys or paid calls.

Describe the behavior changed and what you tested. For audio-model changes,
distinguish actual provider runs from mocks. Keep measured, inferred, and heard
evidence separate. A fallback must never label filename inference as listening.

Useful contributions: client compatibility reports, provider adapters, loopback
capture validation, audio fixture coverage, accessible plugin UI, and modern
AudioPlayer routing. Do not include copyrighted clips, secrets, real game
scripts, or private place identifiers in test fixtures.
