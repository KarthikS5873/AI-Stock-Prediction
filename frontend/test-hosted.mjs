// Opt-in live smoke test. Run only with approval, outside Vite and CI.
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { createClient } from "@supabase/supabase-js";

const url = "https://liwrajbaozogckunvdjd.supabase.co";
const api = "http://127.0.0.1:8000/api/v1";
const { SUPABASE_SECRET_KEY: secret, SUPABASE_PUBLISHABLE_KEY: key } =
  process.env;
if (
  process.argv[2] !== "--temporary-account" ||
  process.env.SUPABASE_URL !== url ||
  !secret?.startsWith("sb_secret_") ||
  !key?.startsWith("sb_publishable_")
) {
  throw new Error(
    "Expected explicit test flag and private test configuration.",
  );
}
const health = await (
  await fetch(api + "/health", { redirect: "error" })
).json();
assert.equal(health.database, "postgresql");
assert.equal(health.supabase_url, url);
assert.equal(health.auth, "Supabase");
const options = {
  auth: {
    autoRefreshToken: false,
    persistSession: false,
    detectSessionInUrl: false,
  },
};
const admin = createClient(url, secret, options);
const client = createClient(url, key, options);
const nonce = randomUUID();
const credentials = {
  email: "folio-check-" + nonce + "@example.com",
  password: randomUUID() + "A1!",
};
function checked(result, operation) {
  if (result.error)
    throw new Error(
      operation +
        " failed (" +
        (result.status ?? result.error.status ?? "request") +
        ")",
    );
  return result.data;
}
const { user } = checked(
  await admin.auth.admin.createUser({ ...credentials, email_confirm: true }),
  "Create temporary user",
);
const bucket = client.storage.from("portfolio-documents");
const path = user.id + "/" + nonce + ".csv";
let uploaded = false;
try {
  const { session } = checked(
    await client.auth.signInWithPassword(credentials),
    "Sign in",
  );
  assert.ok(session.user.id === user.id);
  async function request(route, body) {
    const response = await fetch(api + route, {
      method: body ? "POST" : "GET",
      headers: {
        Authorization: "Bearer " + session.access_token,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
      redirect: "error",
      signal: AbortSignal.timeout(60000),
    });
    assert.ok(response.ok, route + " status " + response.status);
    return response.json();
  }
  await request("/profile");
  console.log("Confirmed Supabase sign-in and FastAPI profile");
  let received;
  const channel = client
    .channel("check-" + nonce)
    .on(
      "postgres_changes",
      {
        event: "INSERT",
        schema: "public",
        table: "portfolios",
        filter: "investor_id=eq." + user.id,
      },
      ({ new: row }) => {
        if (row.name === nonce) received = row.id;
      },
    );
  await new Promise((resolve, reject) => {
    const timeout = setTimeout(
      () => reject(new Error("Realtime connection timeout")),
      25000,
    );
    channel.subscribe((status) => {
      if (status === "SUBSCRIBED") {
        clearTimeout(timeout);
        resolve();
      }
    });
  });
  const book = await request("/portfolios", { name: nonce });
  for (let attempt = 0; !received && attempt < 80; attempt++)
    await new Promise((resolve) => setTimeout(resolve, 250));
  assert.ok(
    received && received === book.id,
    "Expected portfolio change event",
  );
  const summary = checked(
    await client.functions.invoke("portfolio-summary", {
      body: { portfolioId: book.id },
    }),
    "Edge Function",
  );
  assert.deepEqual(summary, {
    count: 0,
    basis: 0,
    largest: null,
    shareOfCost: null,
  });
  console.log("Confirmed portfolio INSERT event and signed-in Edge Function");
  const csv = "check\n" + nonce + "\n";
  checked(
    await bucket.upload(path, csv, { contentType: "text/csv" }),
    "Private upload",
  );
  uploaded = true;
  assert.ok(
    (await checked(await bucket.download(path), "Private download").text()) ===
      csv,
  );
  const publicResponse = await fetch(
    url + "/storage/v1/object/public/portfolio-documents/" + path,
  );
  assert.ok(!publicResponse.ok);
  console.log("Confirmed private file round trip and public denial");
  for (const pooled of [false, true]) {
    const batch = await request("/predictions/batch", {
      symbols: ["TCS", "INFY"],
      pooled,
    });
    assert.ok(
      batch.results.length === 2 &&
        batch.results.every((r) => Number.isFinite(r.returns.Ensemble)),
      "Check provider freshness and trained model coverage",
    );
  }
  console.log("Confirmed individual and pooled forecasts for two stocks");
} finally {
  try {
    if (uploaded)
      checked(
        await admin.storage.from("portfolio-documents").remove([path]),
        "Remove test upload",
      );
  } finally {
    try {
      checked(
        await admin.auth.admin.deleteUser(user.id),
        "Delete temporary user and dependent records",
      );
      console.log("Removed temporary user");
    } finally {
      await client.removeAllChannels();
    }
  }
}
