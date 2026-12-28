# Adding or updating a plugin

1. Build your plugin as a `.mc` file (a zip with `plugin.json` at its top level; see the
   [plugin guide](https://github.com/MixerCraft/MixerCraft/blob/main/docs/PLUGINS.md)). A `.midiMixerPlugin` made with
   `npm pack` also works, and MIDI Mixer plugins need no changes.
2. Fork this repository and put the package in `plugins/`. The file name is free (letters, digits, spaces and `. _ -`);
   the plugin's `id` is what identifies it, so an update **replaces** the old file with a package that has the same `id`
   and a higher `version`.
3. Check your package, either way:
   - **One click on GitHub**, with nothing to install: push your branch, then in your fork open
     **Actions › Validate plugins › Run workflow** and pick the branch. GitHub asks you to enable workflows the first time.
   - **On your PC:** run `python scripts/validate.py` (Python 3), and for plugins that have behaviour tests,
     `node --test tests/*.test.js` (Node.js 22).
4. Open a pull request. Automated checks run; a maintainer reads the code, and merges when it is good.
5. After the merge the store rebuilds itself within a couple of minutes. MixerCraft's **Store › Plugins** page and the
   [gallery](https://mixercraft.github.io/MixerCraft-Plugins/) pick it up.

## Plugins for lights

Tag the plugin `light` and end each channel id with `:bri` (brightness), `:tmp` (colour temperature), `:hue` or
`:sat`, with the same text before the colon for one light, such as `desk:bri` and `desk:tmp`. Report `muted` on the
`:bri` channel while the light is off. MixerCraft then shows the channel as a light, with colour knobs and an on/off
bulb. A button can solo a light, which turns your other lights in the same folder off; give a channel that stands for
every light at once `stripStyle(id, { solo: false })`. See [Lights](https://github.com/MixerCraft/MixerCraft/blob/main/docs/PLUGINS.md#lights).

## Keep the lists short: sub-menus

In the channel and button lists, each plugin is one row that opens its own menu. Sort your channels and actions into
folders with `group(id, path, label)`: `id` is the channel or button action, `path` the folders it goes in (up to
three) and `label` its short name inside them.

```js
let group, ui;
try { ({ group, ui } = require('mixercraft-plugin')); } catch { /* MIDI Mixer, which has neither */ }

if (typeof group === 'function') group('scene:Gaming', ['Scenes'], 'Gaming');
```

- Group by what people look for: the light, room or scene first, then what to do with it.
- Keep names complete (`Scene: Gaming`), because the full name is what shows once something is chosen.
- A plugin with more than 8 things and no `group` calls is split by the `Something: ` its names start with.

## Levels on your own pages: channel strips

If your plugin has a page of its own, show each level as a mixer strip with `ui.strip(channelId, label)` rather than a
slider. It draws the fader, meter, mute and Solo buttons, or colour knobs and a bulb for a light, from the channel
itself. Put several in `ui.row(strips, { wrap: true })`, and fall back to `ui.slider` when `ui.strip` is not a
function. See
[Plugin screens](https://github.com/MixerCraft/MixerCraft/blob/main/docs/PLUGIN_SCREENS.md#channel-strips).

## Show who is speaking: the lamp

`lamp(channelId, on)` gives a channel's strip a small lamp under its name, lit while `on` is true. Use it where a
level meter can't be had but you know when something is happening: a person speaking, a microphone picking up, a
source that is live. The lamp shows on your own pages and in their pop-out window, not on the Mixer page.

```js
let lamp;
try { ({ lamp } = require('mixercraft-plugin')); } catch { /* MIDI Mixer */ }

if (typeof lamp === 'function') {      // older versions don't have it
  lamp('user:42', false);              // the strip now has a lamp, unlit
  lamp('user:42', true);               // lit: call again whenever it changes
}
```

The strip has no lamp until the first call, so call it with `false` when you create the channel.

## Pop-out windows

A section with channel strips in it has a **Strips only** button at its top right. It shrinks MixerCraft to just
those strips, with a button back to the full window, one to wrap the strips onto rows, and a pin that keeps them on top, the same as the Mixer's. You
need no code for it: the window follows your page, so strips you add or remove appear or go there too.

```js
ui.section('In the room', [ui.row(strips, { wrap: true })], { id: 'people' });
```

Give the section an `id` if its title changes or sections above it come and go, so that the window stays on the right
one. Pass `popOut: false` to leave the button out. Strips that are in no section get one button for the whole page.

## Give each channel the right strip

Every channel gets a level meter, a mute button and a Solo button unless you say otherwise, on the Mixer page as well
as on your own pages. Leave out what makes no sense for a channel:

```js
let stripStyle;
try { ({ stripStyle } = require('mixercraft-plugin')); } catch { /* MIDI Mixer */ }

if (typeof stripStyle === 'function') {
  stripStyle('mic', { solo: false });       // no Solo button
  stripStyle('speed', { meter: false });    // no level meter
  stripStyle('fan', { button: 'power' });   // an on/off bulb instead of mute, no meter or Solo
}
```

`button` is `'mute'`, `'power'` or `'screen'` (a dim button). Solo mutes the other channels in the same sub-menu
group, so turn it off where that would be surprising. The full description is under
[Choosing what a strip has](https://github.com/MixerCraft/MixerCraft/blob/main/docs/PLUGIN_SCREENS.md#choosing-what-a-strip-has).

Checking for these functions lets one package run in older versions of MixerCraft, so you do not need to raise
`minVersion` for them.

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
