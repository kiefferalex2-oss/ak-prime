-- Le coach (ou une opération d'administration) peut valider un questionnaire initial
-- à la place du client, par ex. quand l'envoi du client a été bloqué (date invalide).
-- Les trois confirmations restent obligatoires ; les contrôles « titulaire du compte »
-- et « date de début » ne s'appliquent qu'au client lui-même.
create or replace function private.validate_initial_questionnaire_acknowledgment()
 returns trigger
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare
 v_date_text text;
 v_date date;
 v_today date := (now() at time zone 'Europe/Paris')::date;
 v_staff boolean := (auth.uid() is null and current_user in ('postgres','supabase_admin','service_role'))
                    or coalesce(private.is_coach(),false);
begin
 if new.questionnaire_version <> 2
    or new.questionnaire_type not like '%__%'
    or new.status <> 'submitted'
 then
   return new;
 end if;
 if (new.answers->>'ak_cgv_ack') is distinct from 'true'
    or (new.answers->>'ak_privacy_ack') is distinct from 'true'
    or (new.answers->>'ak_health_ack') is distinct from 'true'
 then
   raise exception 'Les trois confirmations du questionnaire doivent être cochées.'
   using errcode='22023';
 end if;
 if v_staff then
   if tg_op='INSERT' or old.status is distinct from 'submitted' then
     new.submitted_at:=coalesce(new.submitted_at,now());
   end if;
   return new;
 end if;
 if auth.uid() is null or not exists(
    select 1 from public.clients c
    where c.id=new.client_id and c.auth_user_id=auth.uid()
 ) then
   raise exception 'Validation réservée au titulaire du compte client.'
   using errcode='42501';
 end if;
 v_date_text := nullif(btrim(new.answers->>'preferred_start_date'),'');
 if v_date_text is null or v_date_text !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' then
   raise exception 'Choisis une date de début souhaitée valide dans ton questionnaire.'
   using errcode='22023';
 end if;
 begin
   v_date:=v_date_text::date;
 exception when datetime_field_overflow or invalid_datetime_format then
   raise exception 'La date de début souhaitée est invalide.'
   using errcode='22023';
 end;
 if v_date < v_today or v_date > v_today + 120 then
   raise exception 'Choisis une date de début entre aujourd''hui et les 120 prochains jours.'
   using errcode='22023';
 end if;
 new.submitted_at:=now();
 return new;
end;
$function$;
