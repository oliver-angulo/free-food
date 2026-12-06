// Subscribe, confirm and unsubscribe for the Vanderbilt Free Food digest.
//
//   POST /subs                         {"email": "..."}  -> stores a pending signup
//   GET  /subs/confirm?token=...       -> marks it active, redirects to the site
//   GET  /subs/unsubscribe?token=...   -> unsubscribes, redirects to the site
//   POST /subs/unsubscribe?token=...   -> one-click unsubscribe (RFC 8058)
//   POST /subs/dispatch?job=daily      -> starts the 7 AM GitHub job (called by pg_cron)
//
// GitHub's own cron is unreliable on small repos (runs hours late or not
// at all), so Supabase starts the GitHub Actions jobs instead, using the
// GITHUB_TOKEN secret (fine-grained, Actions read/write on this repo only).
//
// The confirmation email itself is sent by the GitHub Actions job, which
// holds the Gmail credentials; this function never sends mail.
import { createClient } from "npm:@supabase/supabase-js@2";

const SITE = "https://vandy-free-food.vercel.app";
const ALLOWED_ORIGINS = ["https://vandy-free-food.vercel.app", "https://oliver-angulo.github.io"];
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const UUID_RE = /^[0-9a-f-]{36}$/i;
const MAX_PENDING_PER_HOUR = 50;
const REPO = "oliver-angulo/free-food";
const WORKFLOWS: Record<string, string> = { daily: "daily.yml", confirmations: "confirmations.yml" };

let cors: Record<string, string> = {
  "Access-Control-Allow-Origin": ALLOWED_ORIGINS[0],
  "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
  "Access-Control-Allow-Headers": "content-type, authorization, apikey, x-client-info",
};

const db = createClient(
  Deno.env.get("SUPABASE_URL")!,
  Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!,
  { auth: { persistSession: false } },
);

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...cors, "Content-Type": "application/json" } });

const redirect = (page: string) => new Response(null, { status: 303, headers: { Location: `${SITE}/${page}` } });

async function subscribe(req: Request): Promise<Response> {
  let body: { email?: string; website?: string };
  try {
    body = await req.json();
  } catch {
    return json({ error: "Send JSON like {\"email\": \"you@gmail.com\"}" }, 400);
  }
  if (body.website) return json({ ok: true }); // honeypot field filled in: a bot
  const email = (body.email ?? "").trim().toLowerCase();
  if (!EMAIL_RE.test(email) || email.length > 254) return json({ error: "That doesn't look like an email address." }, 400);

  const hourAgo = new Date(Date.now() - 3600_000).toISOString();
  const { count } = await db.from("subscribers").select("id", { count: "exact", head: true })
    .eq("status", "pending").gte("created_at", hourAgo);
  if ((count ?? 0) >= MAX_PENDING_PER_HOUR) return json({ error: "Too many signups right now. Try again in an hour." }, 429);

  const { data: existing } = await db.from("subscribers").select("status, confirm_sent_at").eq("email", email).maybeSingle();

  if (!existing) {
    const { error } = await db.from("subscribers").insert({ email });
    if (error) return json({ error: "Could not save that. Try again." }, 500);
  } else if (existing.status === "unsubscribed") {
    await db.from("subscribers").update({
      status: "pending", token: crypto.randomUUID(), created_at: new Date().toISOString(),
      confirm_sent_at: null, confirmed_at: null, unsubscribed_at: null,
    }).eq("email", email);
  } else if (existing.status === "pending" && existing.confirm_sent_at && existing.confirm_sent_at < hourAgo) {
    // Lost the first confirmation email: allow one resend per hour.
    await db.from("subscribers").update({ confirm_sent_at: null }).eq("email", email);
  }
  // Start the confirmation email job now instead of waiting for a schedule.
  await dispatch("confirmations", 10).catch((e) => console.error(e));
  // Same answer whether new, pending or already active, so the form
  // doesn't reveal who is subscribed.
  return json({ ok: true });
}

function centralNow(): { date: string; hour: number } {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", { timeZone: "America/Chicago", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", hourCycle: "h23" })
      .formatToParts(new Date()).map((p) => [p.type, p.value]),
  );
  return { date: `${parts.year}-${parts.month}-${parts.day}`, hour: Number(parts.hour) };
}

// Start a GitHub Actions workflow. Throttled per job so the endpoint
// can't be used to hammer GitHub.
async function dispatch(job: string, minGapSeconds: number): Promise<boolean> {
  const token = Deno.env.get("GITHUB_TOKEN");
  if (!token || !WORKFLOWS[job]) return false;
  const since = new Date(Date.now() - minGapSeconds * 1000).toISOString();
  const { count } = await db.from("dispatch_log").select("id", { count: "exact", head: true })
    .eq("job", job).eq("ok", true).gte("at", since);
  if ((count ?? 0) > 0) return true; // a run was started moments ago; it will pick this up
  const resp = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOWS[job]}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "vandy-free-food",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  await db.from("dispatch_log").insert({ job, ok: resp.ok });
  if (!resp.ok) console.error("dispatch failed", job, resp.status, await resp.text());
  return resp.ok;
}

async function dispatchDaily(): Promise<Response> {
  const { date, hour } = centralNow();
  if (hour !== 7) return json({ skipped: "not 7 AM Central" });
  const { data } = await db.from("digest_runs").select("day").eq("day", date).maybeSingle();
  if (data) return json({ skipped: "already sent today" });
  return json({ started: await dispatch("daily", 1800) });
}

async function confirm(token: string): Promise<Response> {
  if (!UUID_RE.test(token)) return redirect("oops.html");
  const { data } = await db.from("subscribers")
    .update({ status: "active", confirmed_at: new Date().toISOString() })
    .eq("token", token).eq("status", "pending").select("id");
  if (data && data.length) return redirect("confirmed.html");
  const { data: row } = await db.from("subscribers").select("status").eq("token", token).maybeSingle();
  return redirect(row?.status === "active" ? "confirmed.html" : "oops.html");
}

async function unsubscribe(token: string): Promise<boolean> {
  if (!UUID_RE.test(token)) return false;
  const { data } = await db.from("subscribers")
    .update({ status: "unsubscribed", unsubscribed_at: new Date().toISOString() })
    .eq("token", token).neq("status", "unsubscribed").select("id");
  if (data && data.length) return true;
  const { data: row } = await db.from("subscribers").select("status").eq("token", token).maybeSingle();
  return row?.status === "unsubscribed";
}

Deno.serve(async (req) => {
  const origin = req.headers.get("origin") ?? "";
  cors = { ...cors, "Access-Control-Allow-Origin": ALLOWED_ORIGINS.includes(origin) ? origin : ALLOWED_ORIGINS[0], Vary: "Origin" };
  if (req.method === "OPTIONS") return new Response(null, { headers: cors });
  const url = new URL(req.url);
  const path = url.pathname.replace(/^.*\/subs/, "") || "/";
  const token = url.searchParams.get("token") ?? "";

  if (path === "/" && req.method === "POST") return subscribe(req);
  if (path === "/confirm" && req.method === "GET") return confirm(token);
  if (path === "/dispatch" && req.method === "POST" && url.searchParams.get("job") === "daily") return dispatchDaily();
  if (path === "/unsubscribe") {
    const ok = await unsubscribe(token);
    if (req.method === "POST") return new Response(ok ? "Unsubscribed" : "Unknown token", { status: ok ? 200 : 404 });
    return redirect(ok ? "unsubscribed.html" : "oops.html");
  }
  return json({ error: "Not found" }, 404);
});
