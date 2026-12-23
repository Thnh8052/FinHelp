// Needs Node 22.18 or newer: it imports the TypeScript module as it is (type stripping), no build step.
// A session that ends while the page is open (src/services/api.ts): the server then answers like to a stranger ("no access"), so the page has to ask
// whether the session is over and say that instead. No browser, no backend: fetch is a stand-in.
//
//   node scripts/test-session-end.mjs
import assert from "node:assert/strict";
import { apiRequest, onAccessRefused } from "../src/services/api.ts";

let failed = 0;
const check = async (name, fn) => {
  try {
    await fn();
    console.log("PASS ", name);
  } catch (e) {
    failed++;
    console.log("FAIL ", name, "\n      ", e.message.split("\n")[0]);
  }
};
const answers = (status, code) => (globalThis.fetch = async () => new Response(JSON.stringify({ detail: { code } }), { status }));
/** The error of a request, and how often the page asked whether the session is over. */
const refused = async (endpoint, over) => {
  let asked = 0;
  onAccessRefused(async () => (asked++, over));
  const err = await apiRequest(endpoint).then(() => null, (e) => e);
  onAccessRefused(null);
  return { status: err.status, code: err.code, asked };
};

await check("'no access' because the session is over is reported as an ended session", async () => {
  answers(403, "notebook_forbidden");
  assert.deepEqual(await refused("/chat/messages/nb_1", true), { status: 401, code: "session_expired", asked: 1 });
  answers(401, "login_required");
  assert.deepEqual(await refused("/notebooks", true), { status: 401, code: "session_expired", asked: 1 });
});
await check("a real 'no access' stays what it is", async () => {
  answers(403, "notebook_forbidden");
  assert.deepEqual(await refused("/chat/messages/nb_1", false), { status: 403, code: "notebook_forbidden", asked: 1 });
});
await check("a wrong password, a limit or a busy server asks nothing", async () => {
  for (const [status, code] of [[401, "invalid_credentials"], [403, "guest_document_limit"], [403, "admin_required"], [500, "internal_error"]]) {
    answers(status, code);
    assert.deepEqual(await refused("/auth/login-json", true), { status, code, asked: 0 });
  }
});
await check("the request that answers the question does not ask it again", async () => {
  answers(401, "session_expired");
  assert.equal((await refused("/auth/me", true)).asked, 0);
});

console.log(failed ? `\n${failed} FAILED` : "\nall passed");
process.exit(failed ? 1 : 0);
