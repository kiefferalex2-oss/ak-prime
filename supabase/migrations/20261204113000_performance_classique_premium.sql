-- Preserve existing orders and subscriptions while switching the Performance catalog.

CREATE OR REPLACE FUNCTION private.ak_client_reminder_dispatch()
 RETURNS void
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare
 v_now timestamp;
 v_day date;
 v_hour int;
 v_is_friday boolean;
 v_sender text;
 v_site text;
 v_key text;
 v_row record;
 v_reply record;
 v_email text;
 v_subject text;
 v_title text;
 v_body text;
 v_html text;
 v_request bigint;
 v_complete boolean;
begin
 select now() at time zone 'Europe/Paris' into v_now;
 v_day:=v_now::date;
 v_hour:=extract(hour from v_now)::int;
 v_is_friday:=extract(isodow from v_day)=5;
 select from_address,site_url into v_sender,v_site from private.notification_mail_settings
  where singleton=true and enabled=true;
 if v_sender is null then return;end if;
 select decrypted_secret into v_key from vault.decrypted_secrets
  where name='akprime_resend_api_key' order by created_at desc limit 1;
 if v_key is null or left(v_key,3)<>'re_' then return;end if;

 for v_reply in
  select d.client_id,d.kind,d.due_date,d.attempts,r.status_code,r.timed_out,r.error_msg
  from private.ak_client_reminder_delivery d join net._http_response r on r.id=d.request_id
  where d.status='sending' limit 200
 loop
  if v_reply.status_code between 200 and 299 and not coalesce(v_reply.timed_out,false) then
    update private.ak_client_reminder_delivery set status='sent',
      accepted_by_provider_at=now(),last_error=null
    where client_id=v_reply.client_id and kind=v_reply.kind and due_date=v_reply.due_date;
  else
    update private.ak_client_reminder_delivery
     set status=case when attempts>=3 then 'failed' else 'pending' end,
     next_attempt_at=now()+interval '10 minutes',request_id=null,
     last_error=left(coalesce(v_reply.error_msg,'HTTP '||v_reply.status_code::text),180)
    where client_id=v_reply.client_id and kind=v_reply.kind and due_date=v_reply.due_date;
  end if;
 end loop;
 update private.ak_client_reminder_delivery d
 set status=case when attempts>=3 then 'failed' else 'pending' end,
  request_id=null,next_attempt_at=now()+interval '10 minutes',
  last_error='Réponse fournisseur absente'
 where status='sending' and last_attempt_at<now()-interval '10 minutes'
  and not exists(select 1 from net._http_response r where r.id=d.request_id);

 -- Créer les rappels seulement à partir de 20h, jamais pour des dossiers
 -- non activés, en pause, futurs ou archivés.
 if v_hour=20 then
   insert into private.ak_client_reminder_delivery(client_id,kind,due_date)
   select c.id,'sleep',v_day from public.clients c
   where c.status='active' and c.portal_access_enabled and c.archived_at is null
    and c.start_date is not null and c.start_date<=v_day
    and c.current_pole='Performance' and c.current_offer in ('P2','P3')
    and c.auth_user_id is not null
    and c.email~* '^[^[:space:]@]+@[^[:space:]@]+[.][^[:space:]@]+$'
    and c.email not ilike '%@example.com'
    and not exists(select 1 from public.client_sleep_diary s
       where s.client_id=c.id and s.sleep_date=v_day)
   on conflict do nothing;
   if v_is_friday then
     insert into private.ak_client_reminder_delivery(client_id,kind,due_date)
     select c.id,'weekly',v_day from public.clients c
     where c.status='active' and c.portal_access_enabled and c.archived_at is null
       and c.start_date is not null and c.start_date<=v_day
       and c.auth_user_id is not null
       and c.email~* '^[^[:space:]@]+@[^[:space:]@]+[.][^[:space:]@]+$'
    and c.email not ilike '%@example.com'
       and not exists(select 1 from public.checkins w
         where w.client_id=c.id and w.week_date=v_day)
     on conflict do nothing;
   end if;
 end if;
 -- Les jobs en attente sont annulés si le client remplit l'échéance,
 -- se met en pause, quitte l'offre ou n'est plus actif.
 for v_row in
   select d.client_id,d.kind,d.due_date,d.attempts,c.email,c.first_name
   from private.ak_client_reminder_delivery d
   join public.clients c on c.id=d.client_id
   where d.status='pending' and d.next_attempt_at<=now()
    and d.due_date=v_day
   order by d.created_at limit 35 for update of d skip locked
 loop
   v_complete:=v_row.kind='sleep' and exists(select 1 from public.client_sleep_diary s
     where s.client_id=v_row.client_id and s.sleep_date=v_row.due_date)
     or v_row.kind='weekly' and exists(select 1 from public.checkins k
     where k.client_id=v_row.client_id and k.week_date=v_row.due_date);
   if v_complete or not exists(
     select 1 from public.clients c where c.id=v_row.client_id
      and c.status='active' and c.portal_access_enabled and c.archived_at is null
      and c.start_date<=v_row.due_date
      and (v_row.kind='weekly' or (c.current_pole='Performance' and c.current_offer in ('P2','P3')))
   ) then
     update private.ak_client_reminder_delivery set status='cancelled'
      where client_id=v_row.client_id and kind=v_row.kind and due_date=v_row.due_date;
     continue;
   end if;
   v_subject:=case when v_row.kind='sleep'
    then 'AK PRIME — Ton agenda de sommeil est à compléter'
    else 'AK PRIME — Ton bilan hebdomadaire t’attend' end;
   v_title:=case when v_row.kind='sleep'
    then 'Ta nuit du '||to_char(v_row.due_date,'DD/MM/YYYY')||' n’est pas enregistrée'
    else 'Ton bilan de la semaine reste à remplir' end;
   v_body:=case when v_row.kind='sleep'
    then 'Prends quelques minutes pour renseigner la durée, la qualité et les réveils de ta dernière nuit. Cela permet de mieux suivre ta récupération.'
    else 'Partage ton ressenti de la semaine, les séances manquées et tes éventuelles difficultés pour préparer les ajustements de ton coach.' end;
   v_html:=private.notification_mail_html(v_subject,jsonb_build_array(
      jsonb_build_object('title',v_title,'kind',case when v_row.kind='sleep' then 'sleep_reminder' else 'weekly_due' end)
     ),coalesce(v_site,'https://akprime.fr')||case when v_row.kind='sleep' then '/?client_section=suivi' else '/?client_section=checkin' end,
     v_row.first_name);



   begin
     select net.http_post(
      url:='https://api.resend.com/emails',
      headers:=jsonb_build_object('Authorization','Bearer '||v_key,
       'Content-Type','application/json',
       'Idempotency-Key','akp-'||v_row.kind||'-'||v_row.client_id::text||'-'||v_row.due_date::text),
      body:=jsonb_build_object('from',v_sender,'to',jsonb_build_array(v_row.email),
       'subject',v_subject,'html',v_html,
       'text','Bonjour '||coalesce(v_row.first_name,'')||E',\n\n'||
       v_body||E'\n\nMon espace AK PRIME : '||
       coalesce(v_site,'https://akprime.fr')||case when v_row.kind='sleep' then '/?client_section=suivi' else '/?client_section=checkin' end),
      timeout_milliseconds:=10000
     ) into v_request;
     update private.ak_client_reminder_delivery
       set status='sending',request_id=v_request,last_attempt_at=now(),
       attempts=attempts+1,last_error=null
     where client_id=v_row.client_id and kind=v_row.kind and due_date=v_row.due_date;
   exception when others then
     update private.ak_client_reminder_delivery
       set status=case when attempts>=3 then 'failed' else 'pending' end,
       attempts=attempts+1,next_attempt_at=now()+interval '10 minutes',
       last_error=left(sqlerrm,180)
     where client_id=v_row.client_id and kind=v_row.kind and due_date=v_row.due_date;
   end;
 end loop;
end;
$function$;

CREATE OR REPLACE FUNCTION private.ak_sleep_entry_allowed(p_client uuid, p_date date)
 RETURNS boolean
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO ''
AS $function$
select exists(
 select 1 from public.clients c
 where c.id=p_client and c.auth_user_id=auth.uid()
   and c.archived_at is null and c.portal_access_enabled
   and c.status='active'
   and c.start_date is not null
   and c.start_date <= (now() at time zone 'Europe/Paris')::date
   and p_date >= c.start_date
   and p_date <= (now() at time zone 'Europe/Paris')::date
   and c.current_pole='Performance' and c.current_offer in ('P2','P3')
);
$function$;

CREATE OR REPLACE FUNCTION private.current_client_booking_policy()
 RETURNS TABLE(client_id uuid, coach_id uuid, duration_minutes integer, quota_period text, quota_count integer, offer_label text)
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO 'public', 'private'
AS $function$

  with me as (

    select
      c.id as client_id,
      c.current_offer,
      c.current_pole,

      case
        when c.current_pole = 'Mental' then 45
        else 30
      end as duration_minutes

    from public.clients c

    where c.auth_user_id = auth.uid()
      and c.portal_access_enabled = true

    limit 1
  ),

  assigned as (

    select a.coach_user_id

    from public.coach_client_assignments a

    join me
      on me.client_id = a.client_id

    where a.active = true

    order by a.created_at asc

    limit 1
  ),

  fallback as (

    select p.id

    from public.profiles p

    where p.role = 'owner'

    order by p.created_at asc

    limit 1
  )

  select

    me.client_id,

    coalesce(
      (select coach_user_id from assigned),
      (select id from fallback)
    ) as coach_id,

    me.duration_minutes,

    case
      when me.current_pole='Performance' and me.current_offer='P1' then 'fortnight'
      when me.current_pole='Performance' and me.current_offer in ('P2','P3') then 'week'

      when (
        lower(coalesce(me.current_offer,'')) like '%mental%'
        and (
          lower(coalesce(me.current_offer,'')) like '%p1%'
          or lower(coalesce(me.current_offer,'')) like '%p2%'
          or lower(coalesce(me.current_offer,'')) like '%p3%'
          or lower(coalesce(me.current_offer,'')) like '%standard%'
          or lower(coalesce(me.current_offer,'')) like '%renforc%'
          or lower(coalesce(me.current_offer,'')) like '%forme%'
        )
      )
      then 'month'

      when lower(coalesce(me.current_offer,'')) like '%mental%'
      then 'week'

      when lower(coalesce(me.current_offer,'')) like '%p3%'
      then 'week'

      else 'month'

    end as quota_period,

    case
      when me.current_pole='Performance' and me.current_offer in ('P1','P2','P3') then 1

      when (
        lower(coalesce(me.current_offer,'')) like '%mental%'
        and (
          lower(coalesce(me.current_offer,'')) like '%p1%'
          or lower(coalesce(me.current_offer,'')) like '%p2%'
          or lower(coalesce(me.current_offer,'')) like '%p3%'
          or lower(coalesce(me.current_offer,'')) like '%standard%'
          or lower(coalesce(me.current_offer,'')) like '%renforc%'
          or lower(coalesce(me.current_offer,'')) like '%forme%'
        )
      )
      then 4

      when lower(coalesce(me.current_offer,'')) like '%mental%'
      then 1

      when lower(coalesce(me.current_offer,'')) like '%p3%'
      then 1

      when lower(coalesce(me.current_offer,'')) like '%p2%'
      then 2

      when lower(coalesce(me.current_offer,'')) like '%renforc%'
      then 2

      when lower(coalesce(me.current_offer,'')) like '%p1%'
      then 1

      when lower(coalesce(me.current_offer,'')) like '%standard%'
      then 1

      else 1

    end as quota_count,

    coalesce(me.current_offer,'') as offer_label

  from me;

$function$;

CREATE OR REPLACE FUNCTION private.may_download_published_macro(p_path text)
 RETURNS boolean
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO 'pg_catalog', 'public', 'private'
AS $function$
 select exists(
   select 1 from public.client_offer_entries e
   join public.clients c on c.id=e.client_id
   where e.details->>'pdf_path'=p_path
     and e.client_visible and e.archived_at is null
     and e.tool_type='macro_budget'
     and ((c.current_pole='Performance' and c.current_offer in ('P2','P3'))
       or (c.current_pole='Forme & Santé' and c.current_offer='Renforcé'))
     and c.archived_at is null
     and c.portal_access_enabled
     and c.auth_user_id=auth.uid()
 );
$function$;

CREATE OR REPLACE FUNCTION public.my_published_macro_budget()
 RETURNS jsonb
 LANGUAGE plpgsql
 STABLE SECURITY DEFINER
 SET search_path TO 'pg_catalog', 'public', 'private'
AS $function$
declare result jsonb;
begin
 if auth.uid() is null then return null; end if;
 select jsonb_build_object(
  'title',e.title,'entry_date',e.entry_date,
  'kcal',e.details->'kcal','protein',e.details->'protein',
  'carbs',e.details->'carbs','fats',e.details->'fats',
  'notes',e.details->>'notes',
  'food_guidance',e.details->>'food_guidance',
  'meal_timing',e.details->>'meal_timing',
  'hydration',e.details->>'hydration',
  'pdf_path',e.details->>'pdf_path')
 into result
 from public.client_offer_entries e
 join public.clients c on c.id=e.client_id
 where c.auth_user_id=auth.uid() and c.portal_access_enabled
   and c.archived_at is null
   and ((c.current_pole='Performance' and c.current_offer in ('P2','P3'))
     or (c.current_pole='Forme & Santé' and c.current_offer='Renforcé'))
   and e.tool_type='macro_budget' and e.client_visible
   and e.archived_at is null
   and (e.details->>'kcal') ~ '^[0-9]+([.][0-9]+)?$'
   and (e.details->>'protein') ~ '^[0-9]+([.][0-9]+)?$'
   and (e.details->>'carbs') ~ '^[0-9]+([.][0-9]+)?$'
   and (e.details->>'fats') ~ '^[0-9]+([.][0-9]+)?$'
 order by e.entry_date desc,e.created_at desc limit 1;
 return result;
end;
$function$;

CREATE OR REPLACE FUNCTION public.provision_stripe_live_client(p_order_id uuid, p_auth_user_id uuid)
 RETURNS uuid
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare o public.stripe_live_checkout_orders%rowtype; c public.offer_catalog%rowtype;
v_client uuid; v_email text; v_first text;v_last text;v_start date;v_end date;
begin
 if coalesce(auth.jwt()->>'role','')<>'service_role' then raise exception 'Service role required' using errcode='42501';end if;
 select * into o from public.stripe_live_checkout_orders where id=p_order_id for update;
 if o.id is null or o.status not in ('paid','provisioned') or o.paid_at is null or o.stripe_session_id not like 'cs_live_%' then raise exception 'Payment not confirmed';end if;
 if o.stripe_amount_paid_cents is distinct from (case when o.payment_mode='monthly' then o.monthly_cents else o.total_cents end) then raise exception 'Payment amount mismatch';end if;
 if o.client_id is not null then return o.client_id;end if;
 select lower(email) into v_email from auth.users where id=p_auth_user_id;
 if v_email is null or v_email<>lower(o.email) then raise exception 'Account identity mismatch';end if;
 if exists(select 1 from public.clients where auth_user_id=p_auth_user_id or lower(email)=v_email) then raise exception 'Existing client requires coach review';end if;
 select * into c from public.offer_catalog where code=o.offer_code and (active=true or code='performance_p3');
 if c.code is null then raise exception 'Offer unavailable';end if;
 v_first:=split_part(btrim(o.full_name),' ',1);
 v_last:=coalesce(nullif(btrim(substring(btrim(o.full_name) from length(v_first)+2)),''),'-');
 v_start:=coalesce(o.requested_start_date,(o.paid_at at time zone 'Europe/Paris')::date+14);
 v_end:=(v_start+make_interval(months=>o.commitment_months))::date;
 insert into public.clients(auth_user_id,first_name,last_name,email,current_pole,current_offer,status,start_date,
 engagement_end_date,initial_commitment_months,payment_status,portal_access_enabled,is_test)
 values(p_auth_user_id,v_first,v_last,v_email,c.pole,c.offer_name,'onboarding',v_start,v_end,
 o.commitment_months,'Stripe — paiement confirmé',true,false) returning id into v_client;
 insert into public.client_workspace(client_id) values(v_client);
 insert into public.onboarding(client_id,current_step) values(v_client,'questionnaire');
 insert into public.enrollments(client_id,pole,offer,commitment_months,start_date,end_date,payment_mode,status)
 values(v_client,c.pole,c.offer_name,o.commitment_months,v_start,v_end,o.payment_mode,'active');
 update public.stripe_live_checkout_orders
 set status='provisioned',client_id=v_client,auth_user_id=p_auth_user_id,updated_at=now() where id=p_order_id;
 return v_client;
end;
$function$;

CREATE OR REPLACE FUNCTION public.book_my_appointment(p_starts_at timestamp with time zone)
 RETURNS uuid
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public', 'private'
AS $function$
declare
  cc record;
  appt_id uuid;
  local_date date;
  slot_ok boolean;
  used_count integer;
begin

  if exists(select 1 from public.clients p where p.auth_user_id=auth.uid()
    and p.archived_at is null and p.status='paused') then
    raise exception 'Ton accompagnement est en pause : contacte ton coach pour reprendre les réservations.';
  end if;
  select * into cc from private.current_client_booking_policy();

  if cc.client_id is null or cc.coach_id is null then
    raise exception 'Dossier client ou coach introuvable';
  end if;

  if p_starts_at is null or p_starts_at < now()+interval '24 hours' then
    raise exception 'La réservation doit être effectuée au moins 24 heures avant le début de la visio.';
  end if;
  local_date := (p_starts_at at time zone 'Europe/Paris')::date;

  perform pg_advisory_xact_lock(hashtext(cc.client_id::text));
  perform pg_advisory_xact_lock(hashtext(cc.coach_id::text));

  select count(*)
  into used_count
  from public.appointments mine
  where mine.client_id=cc.client_id
    and private.appointment_counts_for_quota(mine.status)
    and mine.appointment_type is distinct from 'Visio initiale'
    and (
      (cc.quota_period='fortnight' and abs((mine.starts_at at time zone 'Europe/Paris')::date - (p_starts_at at time zone 'Europe/Paris')::date) < 14)
      or
      (cc.quota_period='week' and date_trunc('week',mine.starts_at at time zone 'Europe/Paris')=date_trunc('week',p_starts_at at time zone 'Europe/Paris'))
      or
      (cc.quota_period='month' and date_trunc('month',mine.starts_at at time zone 'Europe/Paris')=date_trunc('month',p_starts_at at time zone 'Europe/Paris'))
    );

  if used_count>=cc.quota_count then
    if cc.quota_period='fortnight' then
      raise exception 'Ton offre autorise une visio toutes les deux semaines.';
    elsif cc.quota_period='week' then
      raise exception 'Ton offre autorise % visio(s) par semaine. Ton quota est déjà utilisé pour cette semaine.',cc.quota_count;
    else
      raise exception 'Ton offre autorise % visio(s) par mois. Ton quota est déjà utilisé pour ce mois.',cc.quota_count;
    end if;
  end if;

  select exists(
    select 1 from public.get_my_available_slots(local_date,local_date) s
    where s.starts_at=p_starts_at
  ) into slot_ok;

  if not slot_ok then raise exception 'Ce créneau n’est plus disponible'; end if;

  insert into public.appointments(client_id,coach_user_id,starts_at,duration_minutes,appointment_type,status)
  values(cc.client_id,cc.coach_id,p_starts_at,cc.duration_minutes,'Visio','scheduled')
  returning id into appt_id;

  insert into public.appointment_events(appointment_id,client_id,event_type,new_starts_at,detail)
  values(appt_id,cc.client_id,'booked',p_starts_at,'Visio réservée par le client.');

  update public.onboarding
  set visio_scheduled_at=coalesce(visio_scheduled_at,p_starts_at),updated_at=now()
  where client_id=cc.client_id and current_step='visio';

  return appt_id;
exception when unique_violation then
  raise exception 'Ce créneau vient d’être réservé par un autre client';
end;
$function$;

CREATE OR REPLACE FUNCTION public.get_my_available_slots(p_from date, p_to date)
 RETURNS TABLE(starts_at timestamp with time zone, ends_at timestamp with time zone)
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO 'public', 'private'
AS $function$
with cc as (
  select * from private.current_client_booking_policy()
),
days as (
  select d::date slot_date from generate_series(p_from::timestamp,p_to::timestamp,interval '1 day') d
),
date_mode as (
  select days.slot_date,
    exists(select 1 from public.availability_date_windows dw,cc where dw.coach_user_id=cc.coach_id and dw.availability_date=days.slot_date) has_date_override
  from days
),
windows as (
  select cc.client_id,cc.coach_id,cc.duration_minutes,cc.quota_period,cc.quota_count,
         dw.availability_date slot_date,dw.start_time,dw.end_time
  from cc
  join public.availability_date_windows dw on dw.coach_user_id=cc.coach_id
  where dw.availability_date between p_from and p_to
  union all
  select cc.client_id,cc.coach_id,cc.duration_minutes,cc.quota_period,cc.quota_count,
         days.slot_date,aw.start_time,aw.end_time
  from cc
  cross join days
  join date_mode dm on dm.slot_date=days.slot_date and dm.has_date_override=false
  join public.availability_windows aw
    on aw.coach_user_id=cc.coach_id and aw.active=true
   and aw.weekday=extract(isodow from days.slot_date)::integer
),
candidates as (
  select w.client_id,w.coach_id,w.duration_minutes,w.quota_period,w.quota_count,
         gs starts_at,gs+(w.duration_minutes*interval '1 minute') ends_at
  from windows w
  cross join lateral generate_series(
    (w.slot_date+w.start_time) at time zone 'Europe/Paris',
    ((w.slot_date+w.end_time) at time zone 'Europe/Paris')-(w.duration_minutes*interval '1 minute'),
    interval '30 minutes'
  ) gs
)
select c.starts_at,c.ends_at
from candidates c
where c.starts_at>=now()+interval '24 hours'
  and (
    select count(*) from public.appointments mine
    where mine.client_id=c.client_id
      and private.appointment_counts_for_quota(mine.status)
      and mine.appointment_type is distinct from 'Visio initiale'
      and (
        (c.quota_period='fortnight' and abs((mine.starts_at at time zone 'Europe/Paris')::date - (c.starts_at at time zone 'Europe/Paris')::date) < 14)
        or
        (c.quota_period='week' and date_trunc('week',mine.starts_at at time zone 'Europe/Paris')=date_trunc('week',c.starts_at at time zone 'Europe/Paris'))
        or
        (c.quota_period='month' and date_trunc('month',mine.starts_at at time zone 'Europe/Paris')=date_trunc('month',c.starts_at at time zone 'Europe/Paris'))
      )
  )<c.quota_count
  and not exists(
    select 1 from public.availability_exceptions e
    where e.coach_user_id=c.coach_id and e.kind='unavailable'
      and (c.starts_at at time zone 'Europe/Paris')::date between e.exception_date and e.end_date
      and (
        (e.start_time is null and e.end_time is null)
        or ((c.starts_at at time zone 'Europe/Paris')::time<e.end_time and (c.ends_at at time zone 'Europe/Paris')::time>e.start_time)
      )
  )
  and not exists(
    select 1 from public.akp_discovery_bookings b
    where b.coach_user_id=c.coach_id and b.status='scheduled'
      and b.starts_at<c.ends_at
      and (b.starts_at+(b.duration_minutes*interval '1 minute'))>c.starts_at
  )
  and not exists(
    select 1 from public.appointments a
    where a.coach_user_id=c.coach_id and a.status in ('scheduled','confirmed')
      and a.starts_at<c.ends_at
      and (a.starts_at+(a.duration_minutes*interval '1 minute'))>c.starts_at
  )
order by c.starts_at;
$function$;

CREATE OR REPLACE FUNCTION public.get_my_reschedule_slots(p_appointment_id uuid, p_from date, p_to date)
 RETURNS TABLE(starts_at timestamp with time zone, ends_at timestamp with time zone)
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO 'public', 'private'
AS $function$
with cc as (
  select * from private.current_client_booking_policy()
),
target as (
  select a.*
  from public.appointments a
  join cc on cc.client_id=a.client_id
  where a.id=p_appointment_id
    and a.status in ('scheduled','confirmed')
    and a.starts_at>now()+interval '24 hours'
),
days as (
  select d::date slot_date from generate_series(p_from::timestamp,p_to::timestamp,interval '1 day') d
),
date_mode as (
  select days.slot_date,
    exists(select 1 from public.availability_date_windows dw,cc where dw.coach_user_id=cc.coach_id and dw.availability_date=days.slot_date) has_date_override
  from days
),
windows as (
  select cc.client_id,cc.coach_id,cc.duration_minutes,cc.quota_period,cc.quota_count,
         dw.availability_date slot_date,dw.start_time,dw.end_time
  from cc
  join target on true
  join public.availability_date_windows dw on dw.coach_user_id=cc.coach_id
  where dw.availability_date between p_from and p_to
  union all
  select cc.client_id,cc.coach_id,cc.duration_minutes,cc.quota_period,cc.quota_count,
         days.slot_date,aw.start_time,aw.end_time
  from cc
  join target on true
  cross join days
  join date_mode dm on dm.slot_date=days.slot_date and dm.has_date_override=false
  join public.availability_windows aw
    on aw.coach_user_id=cc.coach_id and aw.active=true
   and aw.weekday=extract(isodow from days.slot_date)::integer
),
candidates as (
  select w.client_id,w.coach_id,w.duration_minutes,w.quota_period,w.quota_count,
         gs starts_at,gs+(w.duration_minutes*interval '1 minute') ends_at
  from windows w
  cross join lateral generate_series(
    (w.slot_date+w.start_time) at time zone 'Europe/Paris',
    ((w.slot_date+w.end_time) at time zone 'Europe/Paris')-(w.duration_minutes*interval '1 minute'),
    interval '30 minutes'
  ) gs
)
select c.starts_at,c.ends_at
from candidates c
where c.starts_at>=now()+interval '24 hours'
  and ((select t.appointment_type from target t limit 1) = 'Visio initiale' or (
    select count(*) from public.appointments mine
    where mine.client_id=c.client_id
      and mine.id<>p_appointment_id
      and private.appointment_counts_for_quota(mine.status)
      and mine.appointment_type is distinct from 'Visio initiale'
      and (
        (c.quota_period='fortnight' and abs((mine.starts_at at time zone 'Europe/Paris')::date - (c.starts_at at time zone 'Europe/Paris')::date) < 14)
        or
        (c.quota_period='week' and date_trunc('week',mine.starts_at at time zone 'Europe/Paris')=date_trunc('week',c.starts_at at time zone 'Europe/Paris'))
        or
        (c.quota_period='month' and date_trunc('month',mine.starts_at at time zone 'Europe/Paris')=date_trunc('month',c.starts_at at time zone 'Europe/Paris'))
      )
  )<c.quota_count)
  and not exists(
    select 1 from public.availability_exceptions e
    where e.coach_user_id=c.coach_id and e.kind='unavailable'
      and (c.starts_at at time zone 'Europe/Paris')::date between e.exception_date and e.end_date
      and (
        (e.start_time is null and e.end_time is null)
        or ((c.starts_at at time zone 'Europe/Paris')::time<e.end_time and (c.ends_at at time zone 'Europe/Paris')::time>e.start_time)
      )
  )
  and not exists(
    select 1 from public.akp_discovery_bookings b
    where b.coach_user_id=c.coach_id and b.status='scheduled'
      and b.starts_at<c.ends_at
      and (b.starts_at+(b.duration_minutes*interval '1 minute'))>c.starts_at
  )
  and not exists(
    select 1 from public.appointments a
    where a.coach_user_id=c.coach_id
      and a.id<>p_appointment_id
      and a.status in ('scheduled','confirmed')
      and a.starts_at<c.ends_at
      and (a.starts_at+(a.duration_minutes*interval '1 minute'))>c.starts_at
  )
order by c.starts_at;
$function$;

update public.offer_catalog
set base_monthly_cents=19900, updated_at=now()
where code='performance_p2' and base_monthly_cents<>19900;

update public.offer_catalog
set active=false, updated_at=now()
where code='performance_p3' and active=true;
