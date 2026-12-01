-- 1) Les bilans hebdomadaires envoyés par un client génèrent une notification
--    coach 'checkin_submitted' (trigger coach_activity_checkin), mais ce type
--    n'était pas autorisé : l'envoi d'un bilan par un client échouait, tout comme
--    le changement de formule du compte TEST (qui restaure les bilans de démo).
alter table public.coach_activity_events
  drop constraint coach_activity_events_event_type_check;
alter table public.coach_activity_events
  add constraint coach_activity_events_event_type_check
  check (event_type = any (array[
    'questionnaire_submitted','visio_booked','visio_rescheduled','visio_cancelled',
    'sleep_submitted','renewal_submitted','checkin_submitted'
  ]));

do $$
declare d text;
begin
  -- 2) Archiver un outil déjà publié qui ne fait plus partie de la formule doit
  --    rester possible (seule la publication d'un outil non inclus est refusée).
  d:=replace(pg_get_functiondef('private.validate_offer_entry'::regproc),
    'if new.client_visible and not allowed then raise',
    'if new.client_visible and not allowed and new.archived_at is null then raise');
  execute d;

  -- 3) La remise à zéro du compte de démonstration s'exécute avec la session du
  --    client TEST : elle signale son passage pour ne pas buter sur les verrous
  --    prévus pour les vrais clients (questionnaire envoyé, champs coach).
  d:=replace(pg_get_functiondef('akp_demo_internal.apply_scenario(uuid,text,text)'::regprocedure),
    'AND c.is_test=true AND c.archived_at IS NULL) THEN RETURN; END IF;',
    'AND c.is_test=true AND c.archived_at IS NULL) THEN RETURN; END IF;'||chr(10)||
    'PERFORM set_config(''akp.demo_scenario'',''on'',true);');
  if d not like '%akp.demo_scenario%' then raise exception 'apply_scenario : motif introuvable'; end if;
  execute d;

  d:=replace(pg_get_functiondef('private.protect_client_submissions'::regproc),
    'if private.is_coach() or auth.uid() is null then return new;end if;',
    'if private.is_coach() or auth.uid() is null then return new;end if;'||chr(10)||
    ' -- Remise à zéro du compte de démonstration (comptes TEST uniquement).'||chr(10)||
    ' if current_setting(''akp.demo_scenario'',true)=''on'' then return new;end if;');
  if d not like '%akp.demo_scenario%' then raise exception 'protect_client_submissions : motif introuvable'; end if;
  execute d;
end $$;
