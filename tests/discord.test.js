// Behaviour tests for plugins/Discord.mc: the package is unpacked and its own code is run against a
// pretend Discord and a pretend MixerCraft. Run with:  node --test tests/*.test.js  (needs `unzip`).

const { test, after } = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const plugin = fs.mkdtempSync(path.join(os.tmpdir(), "discord-plugin-"));
execFileSync("unzip", ["-q", path.join(__dirname, "..", "plugins", "Discord.mc"), "-d", plugin]);
after(() => fs.rmSync(plugin, { recursive: true, force: true }));

const { Controller } = require(path.join(plugin, "lib/controller.js"));
const { reader } = require(path.join(plugin, "lib/frames.js"));
const RPC = require("./mock-discord-rpc");

const until = async (what, ready, ms = 8000) => {
  const end = Date.now() + ms;
  while (!ready()) {
    if (Date.now() > end) assert.fail("timed out waiting for " + what);
    await new Promise((done) => setTimeout(done, 20));
  }
};

/** A MixerCraft that remembers what the plugin told it. */
function host(settings) {
  const seen = { assignments: new Map(), buttons: new Map(), lamps: new Map(), status: "", screen: "", token: null };
  class Control {
    constructor(map, id, options) {
      Object.assign(this, options);
      this.handlers = {};
      this.remove = () => map.delete(id);
      map.set(id, this);
    }
    on(event, fn) { this.handlers[event] = fn; return this; }
  }
  const mm = {
    ButtonType: class extends Control { constructor(id, o) { super(seen.buttons, id, o); } },
    Assignment: class extends Control { constructor(id, o) { super(seen.assignments, id, o); } },
    $MM: { setSettingsStatus: (_, text) => { seen.status = text; }, getSettings: async () => settings },
  };
  const ui = new Proxy({}, { get: (_, type) => (...args) => ({ type, args }) });
  const mixercraft = {
    ui,
    screen: () => ({ onEvent() {}, show: (tree) => { seen.screen = JSON.stringify(tree); } }),
    lamp: (id, on) => seen.lamps.set(id, on),
    stripStyle() {},
    group() {},
  };
  const store = { get: () => seen.token, set: (t) => { seen.token = t; }, clear: () => { seen.token = null; } };
  return { seen, controller: new Controller({ RPC, mm, store, mixercraft }) };
}

test("the package has its page, settings and libraries", () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(plugin, "plugin.json"), "utf8"));
  assert.ok(manifest.settings.clientId && manifest.settings.clientSecret);
  assert.ok(fs.existsSync(path.join(plugin, "PAGE.md")));
  assert.ok(fs.existsSync(path.join(plugin, "node_modules/discord-rpc")));
});

test("without a Client ID and Secret it says what to do", async () => {
  const { seen, controller } = host({ presence: "off" });
  await controller.connect();
  assert.match(seen.status, /Client ID/);
  await controller.disconnect();
});

test("it controls voice settings and the people in the channel", async (t) => {
  const { seen, controller } = host({ clientId: "123", clientSecret: "shh", presence: "off" });
  t.after(() => controller.disconnect());
  const sent = (key) => RPC.calls.filter((c) => key in c).map((c) => c[key]).at(-1);
  await controller.connect();
  await until("Connected", () => seen.status === "Connected");
  assert.equal(seen.token, "token-123");
  await until("people", () => seen.assignments.has("user:2") && seen.assignments.has("user:3"));
  assert.equal(seen.assignments.get("user:2").name, "Discord: Alice");
  assert.ok(!seen.assignments.has("user:1"), "no fader for yourself");
  await until("Alice's lamp", () => seen.lamps.get("user:2") === true);
  for (const id of ["toggleMute", "toggleDeafen", "toggleQos", "togglePushToTalk", "toggleAutoThreshold"]) {
    assert.ok(seen.buttons.has(id), id);
  }

  seen.assignments.get("user:2").handlers.volumeChanged(0.25);
  assert.deepEqual(sent("setUserVoiceSettings"), { id: "2", volume: 50 });
  seen.assignments.get("outputVolume").handlers.volumeChanged(0.5);
  assert.deepEqual(sent("setVoiceSettings"), { output: { volume: 100 } });
  seen.buttons.get("toggleMute").handlers.pressed();
  await until("mute", () => sent("setVoiceSettings")?.mute === true);
  seen.buttons.get("togglePushToTalk").handlers.pressed();
  await until("push to talk", () => sent("args")?.mode?.type === "PUSH_TO_TALK");
  assert.equal(sent("args").mode.shortcut[0].name, "ctrl", "keeps the user's own key");
  assert.match(seen.screen, /In Lobby/);

  // Turning Bob right up is the pretend Discord's cue to move channel without saying so.
  controller.onScreenEvent("pv:3", 1.0);
  await until("the new channel", () => seen.assignments.has("user:4") && !seen.assignments.has("user:2"));
  await until("its screen", () => seen.screen.includes("Games"));
});

test("every frame from Discord is read however it arrives", () => {
  const frame = (text) => {
    const body = Buffer.from(JSON.stringify(text));
    const head = Buffer.alloc(8);
    head.writeUInt32LE(1, 0);
    head.writeUInt32LE(body.length, 4);
    return Buffer.concat([head, body]);
  };
  const got = [];
  const read = reader((_, message) => got.push(message));
  read(Buffer.concat([frame("a"), frame("b")]));
  const last = frame("é");
  for (const [from, to] of [[0, 5], [5, 10], [10, last.length]]) read(last.subarray(from, to));
  assert.deepEqual(got, ["a", "b", "é"]);
});

test("a chosen channel is used when Discord says there is none", async () => {
  const room = (ids) => ({ id: "9", voice_states: ids.map((id) => ({ user: { id } })) });
  const ask = async (selected, chosen) => {
    const rpc = { request: async (cmd) => (cmd === "GET_CHANNEL" ? chosen : null) };
    return (await Controller.prototype.currentChannel.call({ selected, me: "1" }, rpc))?.id ?? null;
  };
  assert.equal(await ask(null, room(["1"])), null);
  assert.equal(await ask("9", room(["1", "2"])), "9");
  assert.equal(await ask("9", room(["2"])), null, "only while you are in it");
});

test("muting everyone at once all arrives, though Discord loses some", async () => {
  const muted = { a: false, b: false, c: false };
  let last = 0;
  let lost = false;
  const rpc = {
    setUserVoiceSettings: async (id, { mute }) => {
      const now = Date.now();
      const soon = now - last < 150;
      last = now;
      if (id === "b" && !lost) { lost = true; return; }
      if (!soon) muted[id] = mute;
    },
  };
  const people = new Map(Object.keys(muted).map((id) => [id, { mute: false, assignment: {} }]));
  const self = Object.assign(Object.create(Controller.prototype), {
    rpc, people, wanted: new Map(), muting: null, round: 0, draw() {}, checkChannel() {},
    currentChannel: async () => ({
      voice_states: Object.entries(muted).map(([id, mute]) => ({ user: { id }, mute })),
    }),
  });
  const all = Object.keys(muted).map((id) => self.togglePersonMute(id));
  assert.equal(people.get("c").assignment.muted, true, "the strip changes at once");
  await Promise.all(all);
  assert.deepEqual(muted, { a: true, b: true, c: true });
  assert.equal(self.wanted.size, 0);
});
