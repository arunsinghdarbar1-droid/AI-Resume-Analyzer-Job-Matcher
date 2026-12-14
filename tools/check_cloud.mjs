// Offline contract test. A fresh in-memory database is the only target.
import { PGlite } from '@electric-sql/pglite';
import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';

const db = new PGlite();
const a = '00000000-0000-4000-8000-000000000001';
const b = '00000000-0000-4000-8000-000000000002';
let checks = 0;
async function expect(sql, expected) {
  const result = await db.query(sql);
  assert.deepEqual(result.rows, expected, sql);
  checks++;
}
async function denied(sql) {
  await assert.rejects(db.query(sql), {code: '42501'});
  checks++;
}
async function checkGrants() {
  for (const role of ['anon','authenticated']) {
    await expect(`select privilege_type from information_schema.role_table_grants
      where table_schema='public' and table_name='rolelens_vaults' and grantee='${role}'
      order by privilege_type`, (role==='anon'?[]:['DELETE','INSERT','SELECT','UPDATE']).map(privilege_type=>({privilege_type})));
  }
}
try {
  // Model a project with generous default table grants. Stub just the Auth identity.
  await db.exec(`
    create role anon;
    create role authenticated;
    create schema auth;
    create table auth.users (id uuid primary key);
    insert into auth.users values ('${a}'), ('${b}');
    create function auth.uid() returns uuid language sql stable as
      $$select current_setting('test.uid',true)::uuid$$;
    grant usage on schema auth to authenticated;
    alter default privileges in schema public grant all on tables to anon, authenticated;
  `);
  await db.exec(await readFile(new URL('../cloud.sql', import.meta.url), 'utf8'));
  await checkGrants();
  await db.exec('set role anon');
  await denied('select * from rolelens_vaults');
  await denied(`insert into rolelens_vaults values ('${a}','{}')`);
  await db.exec('reset role; set role authenticated');
  await expect('select * from rolelens_vaults', []);
  await denied(`insert into rolelens_vaults values ('${a}','{}')`);
  for (const id of [a, b]) {
    await db.exec(`set test.uid = '${id}'`);
    await expect(`insert into rolelens_vaults values ('${id}','{"data":"sample"}') returning owner`, [{owner:id}]);
    await expect(`insert into rolelens_vaults values ('${id}','{"data":"new"}')
      on conflict(owner) do update set vault=excluded.vault returning vault`, [{vault:{data:'new'}}]);
  }
  // Reapply the documented existing-table repair with both owners present.
  const readme = await readFile(new URL('../README.md', import.meta.url), 'utf8');
  const repair = readme.split('### Cloud database permissions')[1].split('```sql')[1].split('```')[0];
  await db.exec('reset role; grant all on rolelens_vaults to anon, authenticated, public');
  await db.exec(repair);
  await expect('select count(*)::int as n from rolelens_vaults', [{n:2}]);
  await db.exec('set role anon');
  await denied('select * from rolelens_vaults');
  await db.exec('reset role; set role authenticated');
  await expect('select owner from rolelens_vaults', [{owner:b}]);
  await expect(`update rolelens_vaults set vault='{}' where owner='${a}' returning owner`, []);
  await expect(`delete from rolelens_vaults where owner='${a}' returning owner`, []);
  await denied(`update rolelens_vaults set owner='${a}' where owner='${b}'`);
  await expect('delete from rolelens_vaults returning owner', [{owner:b}]);
  await db.exec('reset role');
  await expect('select owner,vault from rolelens_vaults', [{owner:a,vault:{data:'new'}}]);
  await db.exec(`delete from auth.users where id='${a}'`);
  await expect('select * from rolelens_vaults', []);
  await checkGrants();
  console.log(checks, 'offline PostgreSQL checks passed');
} finally {
  await db.close();
}
