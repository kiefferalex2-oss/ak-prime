alter policy sleep_diary_client_read on public.client_sleep_diary
using (
  exists (
    select 1
    from public.clients c
    where c.id = client_sleep_diary.client_id
      and c.auth_user_id = (select auth.uid())
      and c.portal_access_enabled
      and (
        (c.current_pole = 'Performance' and c.current_offer in ('P2', 'P3'))
        or (c.current_pole = 'Forme & Santé' and c.current_offer = 'Renforcé')
      )
  )
);
