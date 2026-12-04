CREATE OR REPLACE FUNCTION private.validate_offer_entry()
 RETURNS trigger
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog', 'public', 'private'
AS $function$
declare cp text;co text;allowed boolean:=false;
begin
 select current_pole,lower(coalesce(current_offer,'')) into cp,co from public.clients where id=new.client_id;
 if not found then raise exception 'Client not found' using errcode='22023';end if;
 allowed=(cp='Mental' and new.tool_type in ('mental_session','mental_homework','mental_practice')) or (cp='Performance' and co in ('p2','p3') and new.tool_type='macro_budget') or (cp='Forme & Santé' and co='renforcé' and new.tool_type='macro_budget');
 if not allowed and (tg_op='INSERT' or new.tool_type is distinct from old.tool_type or new.client_id is distinct from old.client_id) then raise exception 'Outil non inclus dans cette offre' using errcode='42501'; end if;
 if length(new.details::text)>12000 then raise exception 'Contenu trop volumineux' using errcode='22023';end if;
 if new.client_visible and not allowed and new.archived_at is null then raise exception 'Outil non autorisé à la publication' using errcode='42501';end if;
 if new.client_visible and new.tool_type='macro_budget' then
 if coalesce(jsonb_typeof(new.details->'kcal'),'') <> 'number' or coalesce(jsonb_typeof(new.details->'protein'),'') <> 'number' or coalesce(jsonb_typeof(new.details->'carbs'),'') <> 'number' or coalesce(jsonb_typeof(new.details->'fats'),'') <> 'number' then raise exception 'Calories, protéines, glucides et lipides numériques requis.' using errcode='22023';end if;
 if (new.details->>'kcal')::numeric <= 0 or (new.details->>'protein')::numeric <= 0 or (new.details->>'carbs')::numeric < 0 or (new.details->>'fats')::numeric < 0 then raise exception 'Budget macro : valeurs numériques invalides.' using errcode='22023';end if;
 end if;
 if tg_op='UPDATE' and (new.client_id<>old.client_id or new.created_by is distinct from old.created_by) then raise exception 'Liaison et auteur non modifiables' using errcode='42501';end if;
 new.updated_at=now();return new;end $function$;

alter policy akprime_macro_coach_insert on storage.objects
with check (
  bucket_id = 'akprime-macro-pdfs'
  and (select private.is_coach())
  and storage.filename(name) like '%.pdf'
  and exists (
    select 1
    from public.clients c
    where c.id::text = (storage.foldername(objects.name))[1]
      and (
        (c.current_pole = 'Performance' and c.current_offer in ('P2', 'P3'))
        or (c.current_pole = 'Forme & Santé' and c.current_offer = 'Renforcé')
      )
  )
);
