// "Refund with tax" panel on an invoice in the Stripe Dashboard.
// Stripe's own credit note screen can't credit part of a line together with its
// share of Tax Engine's tax; this panel asks the Tax Engine server to do it
// (backend/refund_api.py). Every request is signed with fetchStripeSignature().

import {useEffect, useState} from 'react';
import {Banner, Box, Button, ContextView, Select, TextField} from '@stripe/ui-extension-sdk/ui';
import type {ExtensionContextValue} from '@stripe/ui-extension-sdk/context';
import {fetchStripeSignature} from '@stripe/ui-extension-sdk/utils';

const BACKEND = 'https://tax-engine-titu.vercel.app/refund';

const REASONS: Record<string, string> = {
  product_unsatisfactory: 'Product unsatisfactory',
  order_change: 'Order change',
  duplicate: 'Duplicate',
  fraudulent: 'Fraudulent',
};

const SETTLE: Record<string, string> = {
  refund: 'Refund to the payment method',
  credit: "Add to the customer's credit balance",
  outside: 'Refunded outside Stripe',
};

type Line = {id: string; description: string; amount: number; tax: number};
type Lines = {status: string; currency: string; lines: Line[]};
type Created = {credit_note: string; amount: number; tax: number; total: number};

async function post<T>(path: string, body: object, signature: string): Promise<T> {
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

const money = (cents: number) => `$${(cents / 100).toFixed(2)}`;

// The same share the server uses: tax x amount / line amount, rounded to the cent.
const taxShare = (line: Line, cents: number) => (line.amount ? Math.round((line.tax * cents) / line.amount) : 0);

const RefundWithTax = ({userContext, environment}: ExtensionContextValue) => {
  const invoiceId = environment?.objectContext?.id || '';
  const livemode = environment?.mode === 'live';
  const ids = {user_id: userContext?.id, account_id: userContext?.account.id};

  const [data, setData] = useState<Lines | null>(null);
  const [lineId, setLineId] = useState('');
  const [amount, setAmount] = useState('');
  const [reason, setReason] = useState('product_unsatisfactory');
  const [settle, setSettle] = useState('refund');
  const [problem, setProblem] = useState('');
  const [done, setDone] = useState<Created | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        // Signed payload is {invoice_id, livemode, user_id, account_id}, in that order.
        const payload = {invoice_id: invoiceId, livemode};
        const reply = await post<Lines>('lines', {...payload, ...ids}, await fetchStripeSignature(payload));
        setData(reply);
        setLineId(reply.lines[0]?.id || '');
      } catch (e) {
        setProblem(`Could not load the invoice: ${(e as Error).message}`);
      }
    })();
  }, [invoiceId]);

  const line = data?.lines.find((l) => l.id === lineId);
  const cents = Math.round(parseFloat(amount || '0') * 100);
  const tax = line && cents > 0 ? taxShare(line, cents) : 0;
  const refundable = data && (data.status === 'open' || data.status === 'paid');

  const submit = async () => {
    setBusy(true);
    setProblem('');
    try {
      // Signed payload: invoice_id, line_id, amount, reason, settle, livemode, then user_id and account_id.
      const payload = {invoice_id: invoiceId, line_id: lineId, amount: cents, reason, settle, livemode};
      setDone(await post<Created>('create', {...payload, ...ids}, await fetchStripeSignature(payload)));
    } catch (e) {
      setProblem((e as Error).message);
    }
    setBusy(false);
  };

  return (
    <ContextView title="Refund with tax">
      <Box css={{stack: 'y', gap: 'medium'}}>
        <Box>Credit part of a line and give back its share of sales tax, split by state and city.</Box>
        {problem && <Banner type="critical" title="Not refunded" description={problem} />}
        {done && (
          <Banner
            type="default"
            title="Credit note issued"
            description={`${money(done.amount)} + ${money(done.tax)} tax = ${money(done.total)} (${done.credit_note})`}
          />
        )}
        {data && !refundable && <Box>Only finalized invoices (open or paid) can be refunded.</Box>}
        {data && refundable && (
          <>
            <Select label="Line" value={lineId} onChange={(e) => setLineId(e.target.value)}>
              {data.lines.map((l) => (
                <option key={l.id} value={l.id}>
                  {`${l.description || l.id}: ${money(l.amount)} + ${money(l.tax)} tax`}
                </option>
              ))}
            </Select>
            <TextField
              label="Amount to credit, before tax ($)"
              placeholder="50.00"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
            <Select label="Reason" value={reason} onChange={(e) => setReason(e.target.value)}>
              {Object.entries(REASONS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
            {data.status === 'paid' && (
              <Select label="Where the money goes" value={settle} onChange={(e) => setSettle(e.target.value)}>
                {Object.entries(SETTLE).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </Select>
            )}
            {cents > 0 && line && (
              <Box css={{font: 'caption'}}>{`${money(cents)} + ${money(tax)} tax = ${money(cents + tax)}`}</Box>
            )}
            <Button type="primary" disabled={busy || cents <= 0 || !line} onPress={submit}>
              {busy ? 'Issuing...' : 'Issue credit note'}
            </Button>
          </>
        )}
      </Box>
    </ContextView>
  );
};

export default RefundWithTax;
