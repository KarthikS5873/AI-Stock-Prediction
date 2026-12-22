import { PGlite } from "@electric-sql/pglite";
import fs from "node:fs";
import assert from "node:assert/strict";
const db = new PGlite();
const sql = (path) =>
  fs.readFileSync(new URL("../supabase/" + path, import.meta.url), "utf8");
const migration = sql("migrations/20261222060438_deploy_folio_tables.sql");
await db.exec(`create role anon;
create role authenticated;
create schema auth;
create schema storage;
grant usage on schema auth, storage to authenticated;
create table auth.users (id uuid primary key);
create function auth.uid() returns uuid language sql stable as
 $$select current_setting('test.investor')::uuid$$;
create table storage.objects (name text, bucket_id text);
alter table storage.objects enable row level security;
grant select, insert, delete on storage.objects to authenticated;
create function storage.foldername(text) returns text[] language sql immutable as
 $$select string_to_array($1, '/')$$;
create publication supabase_realtime;`);
await db.exec(sql("migrations/20261222060043_verify_folio_connection.sql"));
await db.exec("begin; insert into public.todos values ('unexpected row');");
await assert.rejects(db.exec(migration), /Verification table changed/);
await db.exec("rollback;");
await db.exec("begin;" + migration + "commit;");
const tables = (
  await db.query(`
  select tablename, rowsecurity,
    has_any_column_privilege('anon', format('public.%I', tablename), 'SELECT') as anonymous,
    exists (
      select 1 from (values ('anon'), ('authenticated')) as roles(client)
      where has_any_column_privilege(client, format('public.%I', tablename), 'INSERT,UPDATE')
         or has_table_privilege(client, format('public.%I', tablename), 'DELETE,TRUNCATE')
    ) as writable
  from pg_tables where schemaname = 'public'`)
).rows;
assert.equal(tables.length, 13);
assert.ok(
  tables.every(
    (t) =>
      t.tablename !== "todos" && t.rowsecurity && !t.anonymous && !t.writable,
  ),
);
assert.equal(
  (
    await db.query(
      "select count(*) as n from pg_policies where schemaname='public'",
    )
  ).rows[0].n,
  8,
);
assert.equal(
  (await db.query("select count(*) as n from pg_publication_tables")).rows[0].n,
  0,
);
assert.equal(
  (
    await db.query(
      "select count(*) as n from pg_policies where schemaname='storage'",
    )
  ).rows[0].n,
  0,
);
console.log("Verified guarded test-table removal and RLS on 13 tables");
await db.exec(`insert into auth.users values(gen_random_uuid()),(gen_random_uuid());
insert into investor_profiles (id,name,email,created_at) select id,'Test',id::text,now() from auth.users;
insert into portfolios(id,name,investor_id,created_at) select gen_random_uuid(),'Test',id,now() from auth.users;
insert into portfolio_holdings(id,symbol,quantity,cost,portfolio_id,created_at) select gen_random_uuid(),'A',1,1,id,now() from portfolios;
insert into portfolio_transactions(id,action,symbol,quantity,cost,portfolio_id,created_at) select gen_random_uuid(),'buy','A',1,1,id,now() from portfolios;
insert into prediction_logs(id,symbol,result,investor_id,created_at) select gen_random_uuid(),'A','{}',id,now() from auth.users;
insert into risk_profiles(id,score,category,investor_id,created_at) select gen_random_uuid(),1,'Test',id,now() from auth.users;
insert into risk_questionnaire_responses(id,risk_id,answers,investor_id,created_at) select gen_random_uuid(),id,'[]',investor_id,now() from risk_profiles;
insert into watchlists(id,symbol,investor_id,created_at) select gen_random_uuid(),'A',id,now() from auth.users;`);
const people = (
  await db.query("select investor_id as id, id as portfolio_id from portfolios")
).rows;
assert.equal(people.length, 2);
for (const user of people) {
  await db.exec("set role authenticated; set test.investor='" + user.id + "';");
  // Query each table directly so no joined table can mask a missing policy.
  for (const [table, column, owner] of [
    ["investor_profiles", "id", user.id],
    ["portfolios", "investor_id", user.id],
    ["portfolio_holdings", "portfolio_id", user.portfolio_id],
    ["portfolio_transactions", "portfolio_id", user.portfolio_id],
    ["prediction_logs", "investor_id", user.id],
    ["risk_profiles", "investor_id", user.id],
    ["risk_questionnaire_responses", "investor_id", user.id],
    ["watchlists", "investor_id", user.id],
  ]) {
    const result = await db.query(`select ${column} from public.${table}`);
    assert.deepEqual(result.rows, [{ [column]: owner }], table);
  }
  await assert.rejects(
    db.exec("select password_hash from investor_profiles"),
    /permission denied/,
  );
  for (const table of [
    "local_sessions",
    "market_data",
    "model_registry",
    "mutual_fund_data",
    "news_data",
  ]) {
    await assert.rejects(
      db.exec(`select * from public.${table}`),
      /permission denied/,
    );
  }
  await db.exec("reset role");
}
await db.exec("set role anon");
await assert.rejects(
  db.exec("select * from portfolio_holdings"),
  /permission denied/,
);
await db.exec("reset role");
console.log("Two-owner checks passed on all eight investor tables");

await db.exec(
  sql("migrations/20261222101122_enable_portfolio_realtime_and_storage.sql"),
);
await db.exec(
  `insert into storage.objects select id::text||'/test.pdf','portfolio-documents' from auth.users;`,
);
assert.deepEqual(
  (
    await db.query(
      "select tablename from pg_publication_tables where pubname='supabase_realtime' and schemaname='public' order by tablename",
    )
  ).rows.map((r) => r.tablename),
  ["portfolio_transactions", "portfolios", "prediction_logs", "risk_profiles"],
);
for (const user of people) {
  await db.exec("set role authenticated; set test.investor='" + user.id + "';");
  assert.deepEqual((await db.query("select name from storage.objects")).rows, [
    { name: user.id + "/test.pdf" },
  ]);
  await assert.rejects(
    db.exec(
      "insert into storage.objects values ('other/test.pdf','portfolio-documents')",
    ),
  );
  await db.exec(
    "insert into storage.objects values ('" +
      user.id +
      "/face.jpg','investor-avatars')",
  );
  assert.equal(
    (
      await db.query(
        "delete from storage.objects where bucket_id='investor-avatars' returning name",
      )
    ).rows.length,
    1,
  );
  assert.equal(
    (
      await db.query(
        "delete from storage.objects where name <> $1 returning name",
        [user.id + "/test.pdf"],
      )
    ).rows.length,
    0,
  );
  await db.exec("reset role");
}
console.log("Realtime publication and private Storage policy checks passed");
await db.close();
