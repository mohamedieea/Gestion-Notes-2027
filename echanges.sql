-- À exécuter une fois : Supabase > SQL Editor. Désactivez aussi les inscriptions publiques (Authentication).
create table if not exists devoirs (
  id uuid primary key default gen_random_uuid(), titre text not null, consigne text default '',
  classes text[] not null, chemin text, limite date, cree timestamptz default now());
create table if not exists reclamations (
  id uuid primary key default gen_random_uuid(), matricule text not null, nom text, classe text,
  message text not null, reponse text, cree timestamptz default now());
create table if not exists rendus (
  id uuid primary key default gen_random_uuid(), devoir_id uuid references devoirs on delete set null,
  matricule text not null, nom text, classe text, chemin text not null, fichier text, cree timestamptz default now());

alter table devoirs enable row level security;
alter table reclamations enable row level security;
alter table rendus enable row level security;
drop policy if exists prof on devoirs; create policy prof on devoirs for all to authenticated using (true) with check (true);
drop policy if exists prof on reclamations; create policy prof on reclamations for all to authenticated using (true) with check (true);
drop policy if exists prof on rendus; create policy prof on rendus for all to authenticated using (true) with check (true);

-- identifie l’élève côté serveur à partir de son code Massar
create or replace function qui_eleve(p_matricule text, out nom text, out classe text)
language plpgsql security definer set search_path = public as $$
declare r jsonb;
begin
  r := connexion_eleve(p_matricule => p_matricule)::jsonb;
  select e.value->>'nom', c.key into nom, classe
    from jsonb_each(r->'students') c, jsonb_array_elements(c.value) e
    where upper(e.value->>'matricule') = upper(trim(p_matricule)) limit 1;
  if classe is null then raise exception 'Code Massar inconnu'; end if;
end $$;
revoke all on function qui_eleve(text) from public, anon;

create or replace function eleve_echanges(p_matricule text) returns json
language plpgsql security definer set search_path = public as $$
declare e record;
begin
  select * into e from qui_eleve(p_matricule);
  return json_build_object(
    'devoirs', (select coalesce(json_agg(d order by d.cree desc), '[]') from devoirs d where e.classe = any(d.classes)),
    'reclamations', (select coalesce(json_agg(r order by r.cree desc), '[]') from reclamations r where upper(r.matricule) = upper(trim(p_matricule))));
end $$;

create or replace function eleve_reclamer(p_matricule text, p_message text) returns void
language plpgsql security definer set search_path = public as $$
declare e record;
begin
  select * into e from qui_eleve(p_matricule);
  if (select count(*) from reclamations where upper(matricule) = upper(trim(p_matricule)) and reponse is null) >= 3 then
    raise exception 'Vous avez déjà 3 réclamations en attente'; end if;
  insert into reclamations(matricule, nom, classe, message)
    values (upper(trim(p_matricule)), e.nom, e.classe, left(trim(p_message), 500));
end $$;

create or replace function eleve_rendre(p_matricule text, p_devoir uuid, p_chemin text, p_fichier text) returns void
language plpgsql security definer set search_path = public as $$
declare e record;
begin
  select * into e from qui_eleve(p_matricule);
  if not exists (select 1 from devoirs where id = p_devoir and e.classe = any(classes)) then raise exception 'Devoir introuvable'; end if;
  if (select count(*) from rendus where devoir_id = p_devoir and upper(matricule) = upper(trim(p_matricule))) >= 3 then
    raise exception 'Nombre maximum d’envois atteint'; end if;
  insert into rendus(devoir_id, matricule, nom, classe, chemin, fichier)
    values (p_devoir, upper(trim(p_matricule)), e.nom, e.classe, p_chemin, left(p_fichier, 120));
end $$;
grant execute on function eleve_echanges(text), eleve_reclamer(text, text), eleve_rendre(text, uuid, text, text) to anon, authenticated;

-- rendus : privés, 10 Mo maximum ; sujets : lisibles avec le lien
insert into storage.buckets (id, name, public, file_size_limit) values ('rendus', 'rendus', false, 10485760), ('sujets', 'sujets', true, 10485760)
  on conflict (id) do nothing;
drop policy if exists eleve_depot on storage.objects;
create policy eleve_depot on storage.objects for insert to anon
  with check (bucket_id = 'rendus' and lower(name) ~ '\.(jpg|jpeg|pptx|docx)$');
drop policy if exists prof_fichiers on storage.objects;
create policy prof_fichiers on storage.objects for all to authenticated
  using (bucket_id in ('rendus','sujets')) with check (bucket_id in ('rendus','sujets'));
