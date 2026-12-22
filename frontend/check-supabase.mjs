// Read only. Use public credentials and do not print investor data.
import { createClient } from "@supabase/supabase-js";
const [table, column] = process.argv.slice(2);
if (![table, column].every((v) => v && /^[a-z_][a-z0-9_]*$/i.test(v))) {
  throw new Error("Specify a table and a single column.");
}
const client = createClient(
  process.env.VITE_SUPABASE_URL,
  process.env.VITE_SUPABASE_PUBLISHABLE_KEY,
  {
    auth: {
      persistSession: false,
      autoRefreshToken: false,
      detectSessionInUrl: false,
    },
  },
);
const { data, error, status } = await client
  .from(table)
  .select(column)
  .limit(3);
if (error) {
  console.error(
    "Read failed",
    status,
    error.code || "request error",
    error.message,
  );
  process.exitCode = 1;
} else {
  console.log("Read succeeded", table, data.length, "visible rows");
  if (table === "todos" && column === "title")
    console.log(
      "Folio check row present",
      data.some((r) => r.title === "Folio connection verified"),
    );
}
