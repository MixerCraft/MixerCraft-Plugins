## New or updated plugin

- Plugin name and what it controls:
- New plugin, or an update to an existing one (what changed)?

## Checklist

- [ ] One package in `plugins/`: `<Name>.mc` (zip) or `<Name>.midiMixerPlugin`
- [ ] `plugin.json` has `id`, `name`, `version` (raised if this is an update), `author`, `main`, and a `mixercraft` block with `description` and `tags`
- [ ] It has a `PAGE.md` information page that explains setup and what it does
- [ ] The checks pass (**Actions › Validate plugins** in your fork, or `python scripts/validate.py`)
- [ ] I tested it in MixerCraft (and say below how, and with which device or service)
- [ ] It asks for no credentials except the user's own, and stores nothing outside its own data folder (`MIXERCRAFT_DATA_DIR`)
- [ ] The source is available (link below, or included in the package) and the licence allows sharing it
