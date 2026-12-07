import assert from "node:assert/strict";
import { createHttpClient, extractApiErrorDetail } from "../src/services/api/http.ts";
import { createAuthApi, createAdminStatsApi, createAdminUsersApi } from "../src/services/api/domains.ts";
import { AsyncListController } from "../src/composables/useAsyncList.ts";
import {
  parseSafeCoordinate,
  validateLatLonPair,
  normalizeOptionalString,
  createDeepSnapshot,
  isSnapshotDirty,
} from "../src/utils/adminValidators.ts";

async function runTests() {
  console.log("--- RUNNING WEB ADMIN SOLID TEST SUITE (REQ-128) ---");

  // 1. DIP HttpClient: happy path, 204 No Content, S1 invalid path, S6 HTTP 422/500
  const calls: string[] = [];
  const fakeFetch: typeof fetch = async (input) => {
    const url = String(input);
    calls.push(url);
    if (url.endsWith("/204")) {
      return new Response(null, { status: 204 });
    }
    if (url.endsWith("/fail-422")) {
      return new Response(JSON.stringify({ detail: [{ msg: "field required" }] }), {
        status: 422,
        headers: { "Content-Type": "application/json" },
      });
    }
    if (url.endsWith("/auth/admin/login")) {
      return new Response(
        JSON.stringify({ role: "admin", session_id: "tok_123", data: { id: 1, email: "a@b.vn" } }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }
    return new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };

  const client = createHttpClient({ baseUrl: "http://mock.local/api/v1/", fetchImpl: fakeFetch });
  const okRes = await client.request<{ ok: boolean }>("/ping");
  assert.equal(okRes.ok, true);
  assert.equal(calls[0], "http://mock.local/api/v1/ping");

  const emptyRes = await client.request<Record<string, unknown>>("/204");
  assert.deepEqual(emptyRes, {});

  // S1: invalid path rejected before network call
  await assert.rejects(() => client.request("no-leading-slash"), /Invalid API path/);

  // S6: FastAPI validation array parsed cleanly
  await assert.rejects(() => client.request("/fail-422"), /field required/);
  assert.equal(extractApiErrorDetail({ detail: { message: "Custom err" } }, "fb"), "Custom err");
  assert.equal(extractApiErrorDetail(null, "fallback"), "fallback");

  // 2. ISP Domain APIs (AuthApi, AdminStatsApi, AdminUsersApi)
  const authApi = createAuthApi(client);
  const loginRes = await authApi.loginAdmin({ email: "a@b.vn", password: "pw" });
  assert.equal(loginRes.session_id, "tok_123");
  assert.equal(loginRes.access_token, "tok_123");

  const statsApi = createAdminStatsApi(client);
  assert.ok(typeof statsApi.getAdminStats === "function");
  const usersApi = createAdminUsersApi(client);
  assert.ok(typeof usersApi.updateUserStatus === "function");
  console.log("✓ DIP HttpClient & ISP Domain APIs passed");

  // 3. S7 Race-condition guard in AsyncListController
  let resolveFirst!: (val: string[]) => void;
  let resolveSecond!: (val: string[]) => void;
  let callNum = 0;
  const controller = new AsyncListController<string, string>(() => {
    callNum += 1;
    if (callNum === 1) {
      return new Promise((r) => {
        resolveFirst = r;
      });
    }
    return new Promise((r) => {
      resolveSecond = r;
    });
  });

  const p1 = controller.load("old-filter");
  const p2 = controller.load("new-filter");
  resolveSecond(["fresh-item"]);
  assert.equal(await p2, true);
  assert.deepEqual(controller.state.items, ["fresh-item"]);

  // Stale first response must be discarded without overwriting state
  resolveFirst(["stale-item"]);
  assert.equal(await p1, false);
  assert.deepEqual(controller.state.items, ["fresh-item"]);

  // S6: Error in fetcher preserves previous items and sets error message
  const failingCtrl = new AsyncListController<string, void>(async () => {
    throw new Error("Network down");
  });
  assert.equal(await failingCtrl.load(), false);
  assert.equal(failingCtrl.state.error, "Network down");
  assert.equal(failingCtrl.state.loading, false);
  console.log("✓ AsyncListController S6/S7 race-condition & error isolation passed");

  // 4. Pure adminValidators (S1/S2/S5)
  assert.equal(parseSafeCoordinate(""), null);
  assert.equal(parseSafeCoordinate("-"), null);
  assert.equal(parseSafeCoordinate(NaN), null);
  assert.equal(parseSafeCoordinate(true), null);
  assert.equal(parseSafeCoordinate("21.005"), 21.005);

  assert.equal(validateLatLonPair(21.005, 105.932).valid, true);
  assert.equal(validateLatLonPair(91, 105.932).valid, false);
  assert.equal(validateLatLonPair(21.005, -181).valid, false);
  assert.equal(validateLatLonPair("-", "105.932").valid, false);

  assert.equal(normalizeOptionalString("   "), null);
  assert.equal(normalizeOptionalString(null), null);
  assert.equal(normalizeOptionalString("  Phở  "), "Phở");

  // S5: Deep snapshot isolates mutations
  const original = { name: "Quán A", tags: ["nóng"] };
  const snap = createDeepSnapshot(original);
  original.tags.push("cay");
  assert.equal(isSnapshotDirty(snap, original), true);
  console.log("✓ adminValidators S1/S2/S5 passed");

  console.log("All Web Admin SOLID tests PASSED 100%!");
}

runTests().catch((err) => {
  console.error(err);
  process.exit(1);
});
