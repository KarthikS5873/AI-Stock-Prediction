import { withSupabase } from "@supabase/server";

const headers = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers":
    "authorization, apikey, content-type, x-client-info",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

const summary = withSupabase({ auth: "user" }, async (request, ctx) => {
  if (request.method !== "POST") return new Response(null, { status: 405 });
  if (!ctx.userClaims?.id) return new Response(null, { status: 401 });
  const body = await request.json().catch(() => null);
  if (
    typeof body?.portfolioId !== "string" ||
    !/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(body.portfolioId)
  ) {
    return Response.json({ error: "Expected portfolioId" }, { status: 400 });
  }

  const { data: book, error } = await ctx.supabase.from("portfolios")
    .select("id").eq("id", body.portfolioId).eq(
      "investor_id",
      ctx.userClaims.id,
    ).maybeSingle();
  if (error) {
    return Response.json({ error: "Portfolio unavailable" }, { status: 503 });
  }
  if (!book) {
    return Response.json({ error: "Portfolio not found" }, { status: 404 });
  }

  const { data, count, error: readError } = await ctx.supabase.from(
    "portfolio_holdings",
  )
    .select("symbol,quantity,cost", { count: "exact" }).eq(
      "portfolio_id",
      book.id,
    );
  if (readError || !data || data.length !== count) {
    return Response.json({ error: "Incomplete holdings" }, { status: 503 });
  }
  const positions = data.map((row) => ({
    symbol: row.symbol,
    basis: row.quantity * row.cost,
  })).sort((a, b) => b.basis - a.basis);
  const basis = positions.reduce((total, row) => total + row.basis, 0);
  return Response.json({
    count,
    basis,
    largest: positions[0]?.symbol ?? null,
    shareOfCost: basis ? positions[0].basis / basis : null,
  });
});

export default {
  async fetch(request: Request) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers });
    }
    const response = await summary(request);
    const result = new Response(response.body, response);
    for (const [key, value] of Object.entries(headers)) {
      result.headers.set(key, value);
    }
    result.headers.set("Cache-Control", "no-store");
    return result;
  },
};
