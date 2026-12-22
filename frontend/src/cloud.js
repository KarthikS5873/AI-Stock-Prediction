import { createClient } from "@supabase/supabase-js";

export let cloud = null;

export async function configureCloud() {
  const response = await fetch("/api/v1/health");
  if (!response.ok) throw new Error("The Folio API is unavailable.");
  const { auth, supabase_url } = await response.json();
  if (auth === "local") return;
  const url = import.meta.env.VITE_SUPABASE_URL;
  const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;
  if (auth !== "Supabase" || !key || !url || url !== supabase_url) {
    throw new Error(
      "Supabase configuration mismatch. Check the frontend and API project URLs.",
    );
  }
  cloud = createClient(url, key, { auth: { storage: window.sessionStorage } });
}

export async function cloudLogin(signup, credentials) {
  const { data, error } = signup
    ? await cloud.auth.signUp({
        ...credentials,
        options: { emailRedirectTo: location.origin },
      })
    : await cloud.auth.signInWithPassword(credentials);
  if (error) throw error;
  return data.session;
}

export function listenForChanges(userId) {
  if (!cloud || !userId) return;
  const channel = cloud.channel("folio-" + userId);
  for (const [table, path] of Object.entries({
    portfolios: "/portfolios",
    portfolio_transactions: "/portfolios/",
    risk_profiles: "/profile",
    prediction_logs: "/predictions",
  })) {
    // Transactions use the parent portfolio's SELECT policy. Other rows also filter by investor.
    const filter = { event: "INSERT", schema: "public", table };
    if (table !== "portfolio_transactions")
      filter.filter = "investor_id=eq." + userId;
    channel.on("postgres_changes", filter, ({ new: row }) => {
      const detail =
        table === "portfolio_transactions" ? path + row.portfolio_id : path;
      window.dispatchEvent(new CustomEvent("folio:refresh", { detail }));
    });
  }
  channel.subscribe();
  return () => {
    void cloud.removeChannel(channel);
  };
}
