-- 1) Remplacez VOTRE_EMAIL (2 fois). 2) Exécutez tout.
create or replace function public.connexion_eleve(p_matricule text)
returns jsonb language sql security definer set search_path = public as $$
  with e as (select (to_jsonb(value) #>> '{}')::jsonb s from parametres where key = 'etat_gestion_notes')
  select jsonb_build_object(
    'students', jsonb_build_object(k.key, jsonb_build_array(a.val)),
    'quiz_config', e.s->'quiz_config', 'quiz_profiles', e.s->'quiz_profiles',
    'quiz_multi_config', (select (to_jsonb(value) #>> '{}')::jsonb from parametres where key = 'quiz_multi_config_v1'))
  from e, jsonb_each(e.s->'students') k, jsonb_array_elements(k.value) a(val)
  where upper(trim(a.val->>'matricule')) = upper(trim(p_matricule))
  limit 1
$$;
grant execute on function public.connexion_eleve to anon, authenticated;

create table if not exists public.sauvegardes (
  id bigserial primary key, cree_le timestamptz default now(), contenu text);

create or replace function public.garder_copie() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if old.key = 'etat_gestion_notes' and not exists
     (select 1 from sauvegardes where cree_le > now() - interval '1 hour') then
    insert into sauvegardes(contenu) values (to_jsonb(old.value) #>> '{}');
  end if;
  return new;
end $$;
drop trigger if exists copie_auto on public.parametres;
create trigger copie_auto before update on public.parametres
for each row execute function public.garder_copie();

do $$
declare t text; p record;
begin
  foreach t in array array['parametres','classes','cahier_de_texte','sauvegardes'] loop
    for p in select policyname from pg_policies where schemaname='public' and tablename=t loop
      execute format('drop policy %I on public.%I', p.policyname, t);
    end loop;
    execute format('alter table public.%I enable row level security', t);
    execute format('create policy prof on public.%I for all to authenticated
      using (auth.jwt()->>''email'' = ''mohamedelyaagoubi2013@gmail.com'')
      with check (auth.jwt()->>''email'' = ''mohamedelyaagoubi2013@gmail.com'')', t);
  end loop;
end $$;
