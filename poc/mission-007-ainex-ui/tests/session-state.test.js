import test from "node:test";
import assert from "node:assert/strict";
import { SESSION_STATES, stateFromRtviMessage, stateFromTransport } from "../src/session-state.js";

test("maps signaling lifecycle to explicit session states", () => {
  assert.equal(stateFromTransport("initializing", SESSION_STATES.IDLE), SESSION_STATES.CONNECTING);
  assert.equal(stateFromTransport("ready", SESSION_STATES.CONNECTING), SESSION_STATES.CONNECTED);
  assert.equal(stateFromTransport("disconnected", SESSION_STATES.CONNECTED), SESSION_STATES.CLOSED);
  assert.equal(stateFromTransport("unexpected", SESSION_STATES.LISTENING), SESSION_STATES.LISTENING);
});

test("maps installed RTVI voice activity and turn events", () => {
  assert.equal(stateFromRtviMessage("user-started-speaking", SESSION_STATES.CONNECTED), SESSION_STATES.LISTENING);
  assert.equal(stateFromRtviMessage("user-stopped-speaking", SESSION_STATES.LISTENING), SESSION_STATES.THINKING);
  assert.equal(stateFromRtviMessage("bot-llm-started", SESSION_STATES.THINKING), SESSION_STATES.THINKING);
  assert.equal(stateFromRtviMessage("bot-started-speaking", SESSION_STATES.THINKING), SESSION_STATES.SPEAKING);
  assert.equal(stateFromRtviMessage("bot-stopped-speaking", SESSION_STATES.SPEAKING), SESSION_STATES.CONNECTED);
});
