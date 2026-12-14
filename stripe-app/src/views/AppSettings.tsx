// The app's settings page in the Stripe Dashboard: which states to collect sales tax in,
// recent invoices Tax Engine couldn't tax (with the reason, so the business can fix them),
// and how much of the free trial is left (backend/trial.py).
// It reads and saves the setting on the Tax Engine server (backend/settings_api.py).
// Every request is signed with fetchStripeSignature(), so the server knows it really
// comes from this Stripe account.

import {useEffect, useState} from 'react';
import {Banner, Box, Checkbox, SettingsView} from '@stripe/ui-extension-sdk/ui';
import type {ExtensionContextValue} from '@stripe/ui-extension-sdk/context';
import {fetchStripeSignature} from '@stripe/ui-extension-sdk/utils';

const BACKEND = 'https://tax-engine-titu.vercel.app/settings';

// Older servers don't send state_names; newer ones name every state they support.
const STATE_NAMES: Record<string, string> = {
  WA: 'Washington',
};

type Plan = {
  status: 'trial' | 'trial_ended' | 'paid' | 'free';
  taxing: boolean;
  trial_ends?: string; // YYYY-MM-DD
  days_left?: number;
};
type Problem = {invoice: string; number: string; status: string; customer: string; problem: string};
type Settings = {
  collect_in: string[];
  supported_states: string[];
  state_names?: Record<string, string>;
  plan?: Plan;
  problems?: Problem[];
  problems_error?: string;
};

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
  'September', 'October', 'November', 'December'];

// "2027-03-03" -> "March 3, 2027" (no Date object, so the viewer's time zone can't shift the day)
const longDate = (iso: string) => {
  const [year, month, day] = iso.split('-').map(Number);
  return `${MONTHS[month - 1]} ${day}, ${year}`;
};

const PlanBanner = ({plan}: {plan?: Plan}) => {
  if (!plan || plan.status === 'paid' || plan.status === 'free') {
    return null;
  }
  const ends = plan.trial_ends ? longDate(plan.trial_ends) : '';
  if (plan.status === 'trial') {
    const left = plan.days_left === undefined ? '' : `: ${plan.days_left} day${plan.days_left === 1 ? '' : 's'} left`;
    return (
      <Banner
        type="default"
        title={`Free trial${left}`}
        description={`Tax Engine is free${ends ? ` until ${ends}` : ' for your first 3 months'}. We'll tell you about paid plans before your trial ends.`}
      />
    );
  }
  return plan.taxing ? (
    <Banner
      type="caution"
      title="Your free trial has ended"
      description={`Your trial ended${ends ? ` on ${ends}` : ''}. Tax Engine still adds tax to your invoices for now; paid plans are coming soon.`}
    />
  ) : (
    <Banner
      type="critical"
      title="Your free trial has ended"
      description={`Your trial ended${ends ? ` on ${ends}` : ''}. Tax Engine no longer adds sales tax to your invoices.`}
    />
  );
};

async function post(path: string, body: object, signature: string): Promise<Settings> {
  const response = await fetch(`${BACKEND}/${path}`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'Stripe-Signature': signature},
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || `HTTP ${response.status}`);
  }
  return data;
}

const AppSettings = ({userContext, environment}: ExtensionContextValue) => {
  const [supported, setSupported] = useState<string[]>([]);
  const [collectIn, setCollectIn] = useState<string[]>([]);
  const [names, setNames] = useState<Record<string, string>>(STATE_NAMES);
  const [loaded, setLoaded] = useState(false);
  const [status, setStatus] = useState('');
  const [problem, setProblem] = useState('');
  const [invoiceProblems, setInvoiceProblems] = useState<Problem[]>([]);
  const [problemsError, setProblemsError] = useState('');
  const [plan, setPlan] = useState<Plan | undefined>();

  const ids = {user_id: userContext?.id, account_id: userContext?.account.id};

  useEffect(() => {
    (async () => {
      try {
        // The server checks the signature of {livemode, user_id, account_id}.
        const payload = {livemode: environment?.mode === 'live'};
        const settings = await post('get', {...payload, ...ids}, await fetchStripeSignature(payload));
        setSupported(settings.supported_states);
        setCollectIn(settings.collect_in);
        setNames({...STATE_NAMES, ...(settings.state_names || {})});
        setInvoiceProblems(settings.problems || []);
        setProblemsError(settings.problems_error || '');
        setPlan(settings.plan);
        setLoaded(true);
      } catch (e) {
        setProblem(`Could not load the settings: ${(e as Error).message}`);
      }
    })();
  }, []);

  const toggle = (state: string, on: boolean) =>
    setCollectIn((current) => (on ? [...current, state] : current.filter((s) => s !== state)));

  const save = async () => {
    setStatus('Saving...');
    try {
      // Signed payload is {collect_in, user_id, account_id}, in that order.
      const payload = {collect_in: collectIn};
      const settings = await post('save', {...payload, ...ids}, await fetchStripeSignature(payload));
      setCollectIn(settings.collect_in);
      setStatus('Saved');
    } catch (e) {
      setStatus(`Not saved: ${(e as Error).message}`);
    }
  };

  return (
    <SettingsView onSave={save} statusMessage={status}>
      <Box css={{stack: 'y', gap: 'medium'}}>
        <Box>
          Tax Engine adds sales tax to your draft invoices automatically, using each customer's
          address and each product's tax category. Choose the states where you are registered to
          collect sales tax. Invoices for other states get no tax.
        </Box>
        <Banner
          type="default"
          title="Set your product categories"
          description="Tax Engine taxes each product by its Stripe tax category (Product catalog, Edit product, Product tax category). Products without one are taxed as general goods, so give food, clothing, software and digital products their own category."
        />
        {problem && <Banner type="critical" title="Something went wrong" description={problem} />}
        {loaded && <PlanBanner plan={plan} />}
        {loaded &&
          supported.map((state) => (
            <Checkbox
              key={state}
              name={state}
              label={`Collect sales tax in ${names[state] || state}`}
              checked={collectIn.includes(state)}
              onChange={(e) => toggle(state, e.target.checked)}
            />
          ))}
        <Box css={{font: 'caption', color: 'secondary'}}>
          More states are coming. Tax rates come from each state's Department of Revenue.
        </Box>
        {loaded && (
          <Box css={{stack: 'y', gap: 'small'}}>
            <Box css={{font: 'heading'}}>Invoices without tax</Box>
            {problemsError && <Banner type="caution" title="Could not check your invoices" description={problemsError} />}
            {!problemsError && invoiceProblems.length === 0 && (
              <Box css={{color: 'secondary'}}>None. Tax Engine has taxed all your recent invoices.</Box>
            )}
            {invoiceProblems.map((p) => (
              <Banner
                key={p.invoice}
                type={p.status === 'draft' ? 'caution' : 'critical'}
                title={`${p.number || p.invoice}${p.customer ? ` (${p.customer})` : ''}: ${p.status}`}
                description={
                  p.status === 'draft'
                    ? p.problem
                    : `${p.problem} This invoice was finalized without tax.`
                }
              />
            ))}
          </Box>
        )}
      </Box>
    </SettingsView>
  );
};

export default AppSettings;
