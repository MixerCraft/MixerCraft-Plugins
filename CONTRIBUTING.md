# Adding or updating a plugin

1. Build your plugin as a `.mc` file (a zip with `plugin.json` at its top level; see the
   [plugin guide](https://github.com/MixerCraft/MixerCraft/blob/main/docs/PLUGINS.md)). A `.midiMixerPlugin` made with
   `npm pack` also works, and MIDI Mixer plugins need no changes.
2. Fork this repository and put the package in `plugins/`. The file name is free (letters, digits, spaces and `. _ -`);
   the plugin's `id` is what identifies it, so an update **replaces** the old file with a package that has the same `id`
   and a higher `version`.
3. Run `python scripts/validate.py`. It runs the checks that GitHub runs on your pull request.
4. Open a pull request. Automated checks run; a maintainer reads the code, and merges when it is good.
5. After the merge the store rebuilds itself within a couple of minutes. MixerCraft's **Store › Plugins** page and the
   [gallery](https://mixercraft.github.io/MixerCraft-Plugins/) pick it up.

## Plugins for lights

Tag the plugin `light` and end each channel id with `:bri` (brightness), `:tmp` (colour temperature), `:hue` or
`:sat`, with the same text before the colon for one light, such as `desk:bri` and `desk:tmp`. Report `muted` on the
`:bri` channel while the light is off. MixerCraft then shows the channel as a light, with colour knobs and an on/off
bulb. See [Lights](https://github.com/MixerCraft/MixerCraft/blob/main/docs/PLUGINS.md#lights).

## What reviewers look for

Plugins run code on people's computers, so review is about trust:

- It does what its `PAGE.md` says and nothing else. No hidden network calls, tracking or downloads of other code.
- Credentials are typed in by the user in the plugin's settings and kept only in `MIXERCRAFT_DATA_DIR`. Never ship keys.
- Dependencies are bundled in the package (`node_modules` inside it) and are the ones you list.
- It still stops cleanly when MixerCraft closes (`$MM.onClose`).

## Good store listings

Fill in the `mixercraft` block of `plugin.json`:

```json
"mixercraft": {
  "minVersion": "0.1.0",
  "description": "One sentence for the store card.",
  "tags": ["discord", "voice"],
  "homepage": "https://github.com/you/your-plugin"
}
```

Add a `PAGE.md` (MixerCraft shows it as the plugin's information page) and an `icon` (a square `.svg` or `.png`; the store shows it beside the plugin).
