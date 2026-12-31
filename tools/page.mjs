// Opens the published page of Protobench in a headless Chrome of its own, the
// way a stranger does, with this project on the bench.
//
//   node tools/page.mjs [--out FOLDER] [--seconds 12] [--size 1280x800]
//                       [--local] [--page URL] [--do "wait 2; click 213 33; key h; shot name; film 10 name"]
//
// With --local the files of the project come from this folder and not from
// GitHub, so a change can be seen before it is pushed. With --serve FOLDER the
// page is not the published one but a build of it in that folder, served to
// this machine alone, and opened with an account made up for it, as the tests
// of Protobench do: the panels are there, and GitHub is never spoken to. Every note the page
// asks the sound of the browser for is written down, with when, and the step
// "listen 10 name" records what comes out. With --stranger the browser keeps the
// page silent until a click, as everyone's does.

import { spawn } from "node:child_process";
import { mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { createServer } from "node:http";
import { extname, join, normalize } from "node:path";
import { parseArgs } from "node:util";

const { values: o } = parseArgs({ options: {
  out: { type: "string", default: "build/page" },
  seconds: { type: "string", default: "12" },
  size: { type: "string", default: "1280x800" },
  scale: { type: "string", default: "1" },
  local: { type: "boolean", default: false },
  page: { type: "string", default: "https://protobench.3dneweraai.com/" },
  serve: { type: "string" },
  dark: { type: "boolean", default: false },
  language: { type: "string", default: "en" },
  open: { type: "string", default: "3dneweraai/maestro-2kb" },
  stranger: { type: "boolean", default: false },
  do: { type: "string", default: "" },
} });
const root = new URL("../", import.meta.url).pathname;
const [width, height] = o.size.split("x").map(Number);
await mkdir(o.out, { recursive: true });

const types = { ".html": "text/html", ".js": "text/javascript", ".wasm": "application/wasm",
  ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png" };
const server = o.serve && createServer(async (request, response) => {
  const path = normalize(new URL(request.url, "http://x").pathname);
  try {
    const body = await readFile(join(o.serve, path.endsWith("/") ? `${path}index.html` : path));
    response.writeHead(200, { "content-type": types[extname(path)] ?? "text/html" }).end(body);
  } catch {
    response.writeHead(404).end();
  }
});
if (server) {
  o.local = true;
  await new Promise((ready) => server.listen(0, "127.0.0.1", ready));
  o.page = `http://127.0.0.1:${server.address().port}/`;
}

const profile = await mkdtemp(join(tmpdir(), "maestro-page-"));
const chrome = spawn(process.env.CHROME ?? "google-chrome", [
  "--headless=new", "--no-sandbox", ...(process.env.GPU
    ? ["--use-angle=gl-egl", "--enable-gpu", "--ignore-gpu-blocklist"]
    : ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"]),
  ...(o.stranger ? [] : ["--autoplay-policy=no-user-gesture-required"]), "--mute-audio", `--window-size=${width},${height}`,
  ...(server ? ["--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"] : []),
  "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank",
]);
const address = await new Promise((found, failed) => {
  let text = "";
  chrome.stderr.on("data", (chunk) => {
    text += chunk;
    const match = text.match(/DevTools listening on (ws:\S+)/);
    if (match) found(match[1]);
  });
  setTimeout(() => failed(new Error(`Chrome did not start: ${text}`)), 30_000).unref();
});
const base = address.replace(/^ws/, "http").replace(/\/devtools.*/, "");
const tab = await (await fetch(`${base}/json/new?about:blank`, { method: "PUT" })).json();
const socket = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise((open) => socket.addEventListener("open", open));

let last = 0;
let film;
const waiting = new Map();
const errors = [];
const call = (method, params = {}) => new Promise((done) => {
  waiting.set(++last, done);
  socket.send(JSON.stringify({ id: last, method, params }));
});
const evaluate = async (expression) =>
  (await call("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.value;
const pause = (ms) => new Promise((later) => setTimeout(later, ms));

// What the page asks GitHub for, answered from this folder.
async function answer({ requestId, request }) {
  const { hostname, pathname } = new URL(request.url);
  const file = decodeURIComponent(pathname).match(/maestro-2kb\/(?:contents|HEAD|main)\/([\w.-]+)$/)?.[1];
  const headers = [{ name: "Access-Control-Allow-Origin", value: "*" },
    { name: "Access-Control-Allow-Headers", value: "*" }];
  const say = (code, body) => call("Fetch.fulfillRequest", { requestId, responseCode: code,
    responseHeaders: headers, body: Buffer.from(body).toString("base64") });
  if (request.method === "OPTIONS") return say(204, "");
  if (!file) {
    console.error(`asked of ${hostname}: ${pathname}`);
    return say(404, "{}");
  }
  try {
    return await say(200, await readFile(join(root, file)));
  } catch {
    return say(404, "{}");
  }
}
socket.addEventListener("message", ({ data }) => {
  const message = JSON.parse(data);
  if (message.id) waiting.get(message.id)?.(message.result ?? {});
  if (message.method === "Fetch.requestPaused") answer(message.params);
  if (message.method === "Page.screencastFrame") {
    film?.push(message.params);
    call("Page.screencastFrameAck", { sessionId: message.params.sessionId });
  }
  if (message.method === "Runtime.exceptionThrown")
    errors.push(message.params.exceptionDetails.exception?.description ?? "exception");
  if (message.method === "Runtime.consoleAPICalled" && message.params.type === "error")
    errors.push(message.params.args.map((a) => a.value ?? a.description).join(" "));
});

let failed = 0;
try {
  await call("Runtime.enable");
  await call("Page.enable");
  await call("Emulation.setDeviceMetricsOverride",
    { width, height, deviceScaleFactor: Number(o.scale), mobile: false });
  if (o.local) {
    await call("Fetch.enable", { patterns: [{ urlPattern: "https://api.github.com/*" },
      { urlPattern: "https://raw.githubusercontent.com/*" }] });
  }
  // Notes down the notes: `sound.notes` is [milliseconds, hertz].
  await call("Page.addScriptToEvaluateOnNewDocument", { source: `
    window.sound = { contexts: [], notes: [], loud: 0 };
    window.AudioContext = class extends window.AudioContext {
      constructor(...given) { super(...given); window.sound.contexts.push(this); }
    };
    const note = AudioParam.prototype.setValueAtTime;
    AudioParam.prototype.setValueAtTime = function (value, ...rest) {
      const { notes } = window.sound;
      if (value > 100 && value < 2000 && notes.at(-1)?.[1] !== value) notes.push([performance.now(), value]);
      return note.call(this, value, ...rest);
    };
    // What goes to the speakers goes to a tape too, while one is rolling.
    const connect = AudioNode.prototype.connect;
    AudioNode.prototype.connect = function (to, ...rest) {
      if (to === this.context.destination) {
        if (!sound.tap) {
          sound.tap = this.context.createScriptProcessor(4096, 1, 1);
          sound.tap.onaudioprocess = ({ inputBuffer }) => sound.tape?.push(...inputBuffer.getChannelData(0));
          connect.call(sound.tap, to);
        }
        connect.call(this, sound.tap);
      }
      return connect.call(this, to, ...rest);
    };
    const loud = AudioParam.prototype.setTargetAtTime;
    AudioParam.prototype.setTargetAtTime = function (value, ...rest) {
      if (value > 0) window.sound.loud++;
      return loud.call(this, value, ...rest);
    };
  ` });
  await call("Emulation.setEmulatedMedia",
    { features: [{ name: "prefers-color-scheme", value: o.dark ? "dark" : "light" }] });
  if (server) {
    const kept = { "protobench.account": JSON.stringify({ login: "ada", token: "made-up-for-this" }),
      "protobench.language": o.language };
    await call("Page.addScriptToEvaluateOnNewDocument", { source:
      `for (const [key, value] of Object.entries(${JSON.stringify(kept)})) localStorage.setItem(key, value);` });
  }
  await call("Page.navigate", { url: `${o.page}?open=${o.open}` });
  for (let tries = 0; !(await evaluate("!!document.querySelector('canvas') && !document.getElementById('note')")); tries++) {
    if (tries > 120) throw new Error("the bench did not start");
    await pause(500);
  }
  const shoot = async (name) => {
    const { data } = await call("Page.captureScreenshot", { format: "png" });
    if (name) await writeFile(join(o.out, `${name}.png`), Buffer.from(data, "base64"));
    return data;
  };
  const mouse = (type, x, y, more = {}) => call("Input.dispatchMouseEvent", { type, x, y, ...more });
  const left = { button: "left", clickCount: 1 };
  const steps = {
    wait: async (s) => pause(Number(s) * 1000),
    shot: async (name) => shoot(name),
    move: async (x, y) => mouse("mouseMoved", Number(x), Number(y)),
    down: async (x, y) => mouse("mousePressed", Number(x), Number(y), left),
    up: async (x, y) => mouse("mouseReleased", Number(x), Number(y), left),
    async click(x, y) {
      await steps.move(x, y);
      await steps.down(x, y);
      await pause(120);
      await steps.up(x, y);
    },
    async drag(x, y, toX, toY, button = "left") {
      const held = { button, buttons: button === "left" ? 1 : 2, clickCount: 1 };
      await mouse("mousePressed", Number(x), Number(y), held);
      for (let n = 1; n <= 10; n++) {
        await mouse("mouseMoved", x - (x - toX) * n / 10, y - (y - toY) * n / 10, held);
        await pause(30);
      }
      await mouse("mouseReleased", Number(toX), Number(toY), held);
    },
    async wheel(x, y, by) {
      await steps.move(x, y);
      await pause(200);
      await mouse("mouseWheel", Number(x), Number(y), { deltaX: 0, deltaY: Number(by) });
    },
    async key(key, modifiers = 0) {
      const code = key.length === 1 ? key.toUpperCase().charCodeAt(0) : { Escape: 27, Enter: 13 }[key];
      const what = { key, windowsVirtualKeyCode: code, modifiers: Number(modifiers) };
      await call("Input.dispatchKeyEvent",
        { type: "keyDown", ...what, ...(key.length === 1 && !Number(modifiers) ? { text: key } : {}) });
      await call("Input.dispatchKeyEvent", { type: "keyUp", ...what });
    },
    // What comes out of the page for so many seconds, to hear it: NAME.wav.
    async listen(seconds, name) {
      const rate = await evaluate("sound.tape = []; sound.contexts[0]?.sampleRate ?? 48000");
      await pause(Number(seconds) * 1000);
      const heard = Buffer.from(await evaluate(`{ const t = Int16Array.from(sound.tape, (v) => v * 32767);
        sound.tape = undefined; let s = ""; for (const b of new Uint8Array(t.buffer)) s += String.fromCharCode(b); btoa(s); }`), "base64");
      const head = Buffer.alloc(44);
      head.write("RIFF"); head.writeUInt32LE(36 + heard.length, 4); head.write("WAVEfmt ", 8);
      [[16, 16, 4], [1, 20, 2], [1, 22, 2], [rate, 24, 4], [rate * 2, 28, 4], [2, 32, 2], [16, 34, 2]]
        .forEach(([value, at, size]) => head.writeUIntLE(value, at, size));
      head.write("data", 36); head.writeUInt32LE(heard.length, 40);
      await writeFile(join(o.out, `${name}.wav`), Buffer.concat([head, heard]));
      console.log(`${name}: ${(heard.length / 2 / rate).toFixed(1)} s of sound, ${await evaluate("sound.contexts.map((c) => c.state).join()")}`);
    },
    // Where the page spends its time for so many seconds, as Chrome keeps it,
    // and how many pictures it drew and how long the longest took.
    async profile(seconds, name) {
      await call("Profiler.enable");
      await call("Profiler.setSamplingInterval", { interval: 500 });
      await evaluate(`{ window.drawn = []; let was; const tick = (now) => {
        if (was) drawn.push(now - was); was = now; if (drawn) requestAnimationFrame(tick); };
        requestAnimationFrame(tick); }`);
      await shoot(`${name}-a`);
      const from = Date.now();
      await call("Profiler.start");
      await pause(Number(seconds) * 1000);
      const { profile: found } = await call("Profiler.stop");
      const drawn = await evaluate("drawn");
      await shoot(`${name}-b`);
      console.log(`${name}: ${((Date.now() - from) / 1000).toFixed(2)} s, ${drawn.length} pictures, `
        + `the longest ${Math.max(...drawn).toFixed(0)} ms`);
      await writeFile(join(o.out, `${name}.cpuprofile`), JSON.stringify(found));
    },
    slower: async (times) => call("Emulation.setCPUThrottlingRate", { rate: Number(times) }),
    // Every picture the page draws for so many seconds, and in NAME.txt when
    // each was, as ffmpeg reads a list of pictures.
    async film(seconds, name) {
      film = [];
      await call("Page.startScreencast", { format: "jpeg", quality: 95 });
      await pause(Number(seconds) * 1000);
      await call("Page.stopScreencast");
      const shots = film;
      film = undefined;
      let list = "";
      for (const [n, { data, metadata }] of shots.entries()) {
        const file = `${name}-${String(n).padStart(4, "0")}.jpg`;
        await writeFile(join(o.out, file), Buffer.from(data, "base64"));
        const next = shots[n + 1]?.metadata.timestamp ?? metadata.timestamp + 0.05;
        list += `file ${file}\nduration ${(next - metadata.timestamp).toFixed(4)}\n`;
      }
      await writeFile(join(o.out, `${name}.txt`), list);
    },
  };
  for (const line of o.do.split(";").map((s) => s.trim()).filter(Boolean)) {
    const [what, ...given] = line.split(/\s+/);
    if (!steps[what]) throw new Error(`no step called ${what}`);
    await steps[what](...given);
  }
  await pause(Number(o.seconds) * 1000);
  await shoot("last");
  const sound = await evaluate(
    "({ contexts: sound.contexts.map((c) => c.state), notes: sound.notes, loud: sound.loud })");
  await writeFile(join(o.out, "sound.json"), JSON.stringify(sound));
  console.log(`${sound.notes.length} notes asked of the browser, sound ${sound.contexts}`);
  if (errors.length) throw new Error(`the page logged: ${errors.slice(0, 3).join("\n")}`);
} catch (error) {
  console.error(error.message);
  failed = 1;
} finally {
  socket.close();
  server?.close();
  const gone = new Promise((done) => chrome.on("exit", done));
  chrome.kill();
  await gone;
  // The profile is the one made above, in the folder for temporary files.
  await rm(profile, { recursive: true, force: true, maxRetries: 5 });
}
process.exit(failed);
