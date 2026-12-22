import { PGlite } from "@electric-sql/pglite";
import fs from "node:fs";
import assert from "node:assert/strict";
const db = new PGlite();
const migration = fs.readFileSync(
  new URL(
    "../supabase/drafts/20261222054136_folio_investor_workspace.sql",
    import.meta.url,
  ),
  "utf8",
);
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
await db.exec("begin;" + migration + "commit;");
await db.exec(`insert into auth.users values(gen_random_uuid()),(gen_random_uuid());
insert into investor_profiles (id,name,email,created_at) select id,'Test',id::text,now() from auth.users;
insert into portfolios(id,name,investor_id,created_at) select gen_random_uuid(),'Test',id,now() from auth.users;
insert into portfolio_holdings(id,symbol,quantity,cost,portfolio_id,created_at) select gen_random_uuid(),'A',1,1,id,now() from portfolios;
insert into storage.objects select id::text||'/test.pdf','portfolio-documents' from auth.users;`);
const people = (await db.query("select id from auth.users")).rows;
assert.equal(
  (await db.query("select count(*) as n from pg_publication_tables")).rows[0].n,
  4,
);
for (const user of people) {
  await db.exec("set role authenticated; set test.investor='" + user.id + "';");
  const positions = (
    await db.query(
      "select p.investor_id from portfolios p join portfolio_holdings h on p.id=h.portfolio_id",
    )
  ).rows;
  assert.deepEqual(positions, [{ investor_id: user.id }]);
  assert.deepEqual((await db.query("select name from storage.objects")).rows, [
    { name: user.id + "/test.pdf" },
  ]);
  await assert.rejects(db.exec("select password_hash from investor_profiles"));
  await assert.rejects(db.exec("select * from local_sessions"));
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
  await db.exec("reset role");
}
await db.exec("set role anon");
await assert.rejects(db.exec("select * from portfolio_holdings"));
console.log("Migration and two-owner RLS checks passed");
await db.close();
