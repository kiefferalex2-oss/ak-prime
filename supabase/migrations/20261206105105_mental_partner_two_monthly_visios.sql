alter table public.stripe_live_checkout_orders
  add column if not exists partner_monthly_visios integer
  check (partner_monthly_visios is null or (
    partner_monthly_visios=2 and offer_code='mental_sportif'
    and monthly_cents=10000 and payment_mode='monthly'
  ));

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
      exists (
        select 1 from public.stripe_live_checkout_orders o
        where o.client_id=c.id and o.status='provisioned' and o.paid_at is not null
          and o.partner_monthly_visios=2
      ) as has_partner_visio_quota,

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
      when me.current_pole='Mental' and me.current_offer='Sportif' and me.has_partner_visio_quota then 'month'
      when me.current_pole='Mental' and lower(btrim(me.current_offer)) in ('particulier','sportif') then 'week'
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
      when me.current_pole='Mental' and me.current_offer='Sportif' and me.has_partner_visio_quota then 2
      when me.current_pole='Mental' and lower(btrim(me.current_offer)) in ('particulier','sportif') then 1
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
