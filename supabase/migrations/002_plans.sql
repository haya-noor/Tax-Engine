-- The free trial and plans (backend/trial.py). Run once in Supabase after 001:
-- SQL Editor > New query > paste > Run. Safe to run again.
--
-- The trial counts from installed_at (already in 001; a reinstall keeps it).
-- To give one business more time:  update accounts set trial_ends_at = '2027-06-30' where account_id = 'acct_...';
-- To mark one as paying:           update accounts set plan = 'paid' where account_id = 'acct_...';

alter table public.accounts
    add column if not exists plan text not null default 'trial',
    add column if not exists trial_ends_at timestamptz;

alter table public.accounts drop constraint if exists accounts_plan_check;
alter table public.accounts add constraint accounts_plan_check check (plan in ('trial', 'paid', 'free'));
