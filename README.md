# MixerCraft Plugins

The community plugin store for MixerCraft.

**Browse and search:** `https://mixercraft.github.io/MixerCraft-Plugins/`.
Inside MixerCraft, open **Store › Plugins** to search and install directly.

## What is here

```
plugins/      one package per plugin: <Name>.mc  (or <Name>.midiMixerPlugin)
scripts/      validate.py (checks), build_index.py (builds the site), gallery.html (the search page), tests
tests/        behaviour tests that run a package's own code against a pretend program (Discord)
.github/      workflows: one that tests and publishes the store, and a one-click check for forks
```

| Package | What it controls |
|---|---|
| `plugins/Discord.mc` | Discord voice: microphone, incoming volume, mute, deafen, push-to-talk, input sensitivity and a fader for every person in your voice channel |
| `plugins/KeyLights.mc` | Elgato Key Lights: on and off, brightness, temperature and colour |
| `plugins/ObsStudio.mc` | OBS Studio: audio faders and meters, scenes, sources, filters, streaming, recording, replay buffer and virtual camera |
| `plugins/PhilipsHue.mc` | Philips Hue: lights, rooms, zones and scenes |

## How it works

You add a package in a pull request. The checks (`scripts/validate.py`) prove it is well formed. A maintainer reads the
code and merges. Once the checks pass, the same workflow runs `scripts/build_index.py`, which writes:

- `index.json`: the catalogue MixerCraft reads (format `mixercraft-plugin-index`, version 1), with each package's
  size and SHA-256. MixerCraft refuses a download that does not match.
- `index.html`: the search gallery.
- `plugins/`: the packages themselves.

## Packages

- `.mc`: a zip with `plugin.json` at its top level. The optional `mixercraft` block is MixerCraft's own addition to
  MIDI Mixer's `plugin.json`; a plugin that only uses MIDI Mixer's API runs in both.
- `.midiMixerPlugin`: an `npm pack` tarball, as made for MIDI Mixer.

Plugins can also publish screens: pages of their own inside MixerCraft (see MixerCraft's `docs/PLUGIN_SCREENS.md`).
The store shows which plugins do.

## Licence

Each plugin keeps its own licence (stated in its package). The tooling in this repository is MIT.
