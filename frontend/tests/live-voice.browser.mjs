import assert from "node:assert/strict";
import { chromium } from "playwright";

const browser = await chromium.launch({ channel: "chrome", headless: true });
const origin = process.env.ORVYN_TEST_URL || "http://127.0.0.1:18771";
try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.addInitScript(() => {
    window.__voiceStarts = 0;
    window.__audioPlays = 0;
    window.SpeechRecognition = class {
      start() {
        window.__voiceStarts++;
        setTimeout(() => {
          this.onstart?.();
          if (window.__voiceStarts !== 1) return;
          this.onspeechstart?.();
          const result = [{ transcript: "My printer is offline" }];
          result.isFinal = true;
          this.onresult?.({ results: [result] });
          this.onspeechend?.();
        }, 20);
      }
      stop() { this.onend?.(); }
      abort() {}
    };
    window.AudioContext = class {
      state = "running";
      destination = {};
      resume() { return Promise.resolve(); }
      close() { return Promise.resolve(); }
      decodeAudioData() { return Promise.resolve({}); }
      createBufferSource() {
        return {
          connect() {}, disconnect() {}, stop() {},
          start() { window.__audioPlays++; setTimeout(() => this.onended?.(), 10); },
        };
      }
    };
  });
  await page.route("**/api/chat", route => route.fulfill({ json: { enabled: false, provider: "gemini" } }));
  await page.route("**/api/speech", route => route.fulfill({ json: { contentType: "audio/mpeg", audio: "SUQz" } }));
  await page.goto(origin);
  await page.getByRole("button", { name: "Live voice" }).click();
  await page.waitForFunction(() => window.__voiceStarts >= 2, { timeout: 12000 });
  assert.equal(await page.evaluate(() => window.__audioPlays), 1);
  await page.getByRole("button", { name: "End live voice" }).click();
  assert.equal(await page.getByRole("button", { name: "Live voice" }).isVisible(), true);
  assert.deepEqual(errors, []);
  console.log("PASS: live voice listens, answers, plays audio, resumes, and stops");
} finally { await browser.close(); }
