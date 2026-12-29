import React from 'react';
import { ArrowRight, CheckCircle2, Clock, Edit2, XCircle } from 'lucide-react';

interface ExchangeRequestSummaryProps {
  exchange: any;
  canEdit: boolean;
  onEdit: () => void;
}

const fmtDateTime = (iso?: string | null) => {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
};

const fmtDateOnly = (val?: string | null) => {
  if (!val) return 'Not specified';
  const d = new Date(val);
  if (Number.isNaN(d.getTime())) return val;
  return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'long', year: 'numeric' });
};

export const ExchangeRequestSummary: React.FC<ExchangeRequestSummaryProps> = ({
  exchange,
  canEdit,
  onEdit,
}) => {
  const isInternal = exchange.exchange_type === 'INTERNAL';
  const st = String(exchange.status || '');
  const lowSt = st.toLowerCase();
  const isCompleted = lowSt.includes('completed');
  const isRejected = lowSt.includes('rejected') || lowSt.includes('cancelled');

  // Plain English title
  const qty = exchange.quantity || 1;
  const plainTitle = isCompleted
    ? `${qty} ${exchange.equipment_name} moved`
    : `${qty} ${exchange.equipment_name}`;

  const fromLabel = isInternal
    ? exchange.sending_lab_name || 'Sending Lab'
    : [exchange.external_institution_name, exchange.external_department_or_lab].filter(Boolean).join(', ') || 'External Lab';
  const toLabel = isInternal
    ? exchange.receiving_lab_name || 'Receiving Lab'
    : `SMVITM (${exchange.our_hod_name || 'Our Lab'})`;

  // Derive plain status banner + "what happens next" + who needs to act
  let nextLine = '';
  let whoActs = '';
  if (isCompleted) {
    nextLine = 'The devices are in the new lab and checked. Nothing more to do.';
  } else if (isRejected) {
    const reason =
      exchange.principal_decision_message ||
      exchange.receiving_hod_remarks ||
      exchange.hod_recommendation ||
      'No reason was recorded.';
    nextLine = `Reason: ${reason}`;
  } else if (lowSt.includes('principal') && !lowSt.includes('approved')) {
    nextLine = 'Waiting for the Principal to approve or reject this request.';
    whoActs = 'Action needed by: Principal';
  } else if (exchange.assigned_instructor_name) {
    nextLine = `Assigned to ${exchange.assigned_instructor_name}. Waiting for physical move and check.`;
    whoActs = `Action needed by: ${exchange.assigned_instructor_name} (Lab Instructor)`;
  } else if (lowSt.includes('approved') || lowSt.includes('confirmed')) {
    nextLine = 'Approved! Waiting for the HOD to assign a Lab Instructor to coordinate the move.';
    whoActs = 'Action needed by: HOD';
  } else if (lowSt.includes('info')) {
    nextLine = 'More information was requested before this request can move forward.';
    whoActs = 'Action needed by: Requester / HOD';
  } else {
    nextLine = 'Waiting for the HOD to review this request and decide the next step.';
    whoActs = 'Action needed by: HOD';
  }

  // Pull real timestamps from history where available
  const hist: any[] = exchange.history || [];
  const findHist = (keywords: string[]) =>
    hist.find((h) => keywords.some((k) => String(h.action || h.new_status || '').toLowerCase().includes(k)));

  const sentHist = findHist(['created', 'submitted', 'new request']);
  const approvedHist = findHist(['approved by principal', 'accepted', 'confirmed']);
  const instructorHist = findHist(['instructor', 'forwarded to lab']);
  const completedHist = findHist(['completed', 'verified']);

  const sentDone = true;
  const approvedDone = Boolean(
    isCompleted ||
      exchange.principal_decision === 'Approved' ||
      exchange.receiving_hod_decision === 'Accepted' ||
      lowSt.includes('approved') ||
      lowSt.includes('confirmed') ||
      exchange.assigned_instructor_name
  );
  const instructorDone = Boolean(isCompleted || exchange.assigned_instructor_name);
  const movedDone = isCompleted;

  const steps = [
    {
      label: 'Request sent',
      done: sentDone,
      rejected: false,
      sub: [
        isInternal ? `${exchange.sender_hod_name || 'Sender HOD'}` : `${exchange.external_hod_name || 'External HOD'}`,
        fmtDateTime(sentHist?.created_at || exchange.created_at),
      ]
        .filter(Boolean)
        .join(' • '),
    },
    {
      label: isRejected && !approvedDone ? 'Request rejected' : 'Request approved',
      done: approvedDone,
      rejected: isRejected && !approvedDone,
      sub: approvedDone
        ? [
            exchange.principal_name || exchange.receiving_hod_name || exchange.our_hod_name || 'Authorized Approver',
            fmtDateTime(exchange.principal_decided_at || approvedHist?.created_at),
          ]
            .filter(Boolean)
            .join(' • ')
        : isRejected
        ? [
            exchange.principal_name || exchange.receiving_hod_name || exchange.our_hod_name || 'Reviewer',
            fmtDateTime(exchange.principal_decided_at || hist[hist.length - 1]?.created_at),
          ]
            .filter(Boolean)
            .join(' • ')
        : 'Pending review',
    },
    {
      label: 'Instructor assigned',
      done: instructorDone,
      rejected: false,
      sub: instructorDone
        ? [
            exchange.assigned_instructor_name || 'Lab Instructor',
            fmtDateTime(instructorHist?.created_at),
          ]
            .filter(Boolean)
            .join(' • ')
        : 'Waiting for assignment',
    },
    {
      label: 'Moved and checked',
      done: movedDone,
      rejected: false,
      sub: movedDone
        ? [
            exchange.instructor_notes || 'Exchange completed & verified',
            fmtDateTime(completedHist?.created_at || exchange.updated_at),
          ]
            .filter(Boolean)
            .join(' • ')
        : 'Not moved yet',
    },
  ];

  // Current active step index (first not done, when not completed/rejected)
  const currentStepIdx = !isCompleted && !isRejected ? steps.findIndex((s) => !s.done) : -1;

  const principalLabel = exchange.requires_principal_approval
    ? exchange.principal_decision === 'Approved'
      ? `Approved${exchange.principal_name ? ` by ${exchange.principal_name}` : ''}`
      : exchange.principal_decision === 'Rejected'
      ? `Rejected${exchange.principal_name ? ` by ${exchange.principal_name}` : ''}`
      : 'Required (waiting for Principal)'
    : 'Not needed for this request';

  return (
    <div className="p-4 sm:p-5 space-y-4 bg-[#091120] text-slate-100 border-b border-slate-800">
      {/* Top plain title */}
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="text-xl sm:text-2xl font-bold text-white leading-tight">{plainTitle}</h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Request <span className="font-mono text-slate-300">{exchange.request_number}</span>,{' '}
            {isInternal ? 'between labs in our college' : 'external institution exchange'}
          </p>
        </div>
        {canEdit && (
          <button
            type="button"
            onClick={onEdit}
            className="px-3 py-1.5 rounded-lg border border-slate-600 bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-100 flex items-center gap-1.5"
          >
            <Edit2 className="h-3.5 w-3.5" />
            <span>Edit Request</span>
          </button>
        )}
      </div>

      {/* Large status banner */}
      <div
        className={`rounded-xl border border-slate-700/80 bg-[#0d1629] p-4 border-l-4 ${
          isCompleted
            ? 'border-l-emerald-400'
            : isRejected
            ? 'border-l-rose-400'
            : 'border-l-amber-400'
        }`}
      >
        <div
          className={`text-lg font-extrabold flex items-center gap-2 ${
            isCompleted ? 'text-emerald-400' : isRejected ? 'text-rose-400' : 'text-amber-300'
          }`}
        >
          {isCompleted ? (
            <CheckCircle2 className="h-5 w-5 shrink-0" />
          ) : isRejected ? (
            <XCircle className="h-5 w-5 shrink-0" />
          ) : (
            <Clock className="h-5 w-5 shrink-0" />
          )}
          <span>{isCompleted ? 'Completed' : st}</span>
        </div>
        <p className="text-xs sm:text-sm text-slate-200 mt-1 leading-relaxed">{nextLine}</p>
        {whoActs && (
          <div className="inline-block mt-2 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/15 border border-amber-400/40 text-amber-300">
            {whoActs}
          </div>
        )}
      </div>

      {/* Moved from -> Moved to */}
      <div className="grid grid-cols-1 sm:grid-cols-[1fr_auto_1fr] items-center gap-2.5">
        <div className="bg-[#0d1629] border border-slate-700/80 rounded-xl p-3.5 text-center">
          <div className="text-[11px] text-slate-400">Moved from</div>
          <div className="text-sm sm:text-base font-bold text-white mt-0.5">{fromLabel}</div>
        </div>
        <div className="flex justify-center">
          <ArrowRight className="h-5 w-5 text-slate-300 rotate-90 sm:rotate-0" />
        </div>
        <div className="bg-[#0d1629] border border-slate-700/80 rounded-xl p-3.5 text-center">
          <div className="text-[11px] text-slate-400">Moved to</div>
          <div className="text-sm sm:text-base font-bold text-white mt-0.5">{toLabel}</div>
        </div>
      </div>

      {/* Two-column: Timeline + Simple Request Details */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
        {/* Step-by-step timeline */}
        <div className="bg-[#0d1629] border border-slate-700/80 rounded-xl p-4 space-y-3">
          <h4 className="text-sm font-bold text-white">What happened</h4>
          <div className="space-y-3">
            {steps.map((step, idx) => {
              const isCurrent = idx === currentStepIdx;
              return (
                <div key={step.label} className="flex items-start gap-3">
                  <div
                    className={`mt-0.5 h-6 w-6 rounded-full flex items-center justify-center shrink-0 border text-xs font-bold ${
                      step.done
                        ? 'bg-emerald-500/20 border-emerald-400 text-emerald-300'
                        : step.rejected
                        ? 'bg-rose-500/20 border-rose-400 text-rose-300'
                        : isCurrent
                        ? 'bg-amber-500/20 border-amber-400 text-amber-300'
                        : 'bg-slate-800 border-slate-600 text-slate-400'
                    }`}
                  >
                    {step.done ? '✓' : step.rejected ? '×' : idx + 1}
                  </div>
                  <div className="min-w-0 text-xs">
                    <div
                      className={`font-semibold ${
                        step.done
                          ? 'text-white'
                          : step.rejected
                          ? 'text-rose-300'
                          : isCurrent
                          ? 'text-amber-300'
                          : 'text-slate-400'
                      }`}
                    >
                      {step.label}
                      {isCurrent && (
                        <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-400/30">
                          Current step
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5 leading-snug">{step.sub}</div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Simple Request Details */}
        <div className="bg-[#0d1629] border border-slate-700/80 rounded-xl p-4 space-y-2.5 text-xs">
          <h4 className="text-sm font-bold text-white">Request details</h4>
          <div>
            <div className="text-[11px] text-slate-400">Why it was needed</div>
            <div className="text-slate-100 font-medium mt-0.5">{exchange.reason || 'Not provided'}</div>
          </div>
          <div>
            <div className="text-[11px] text-slate-400">Needed by</div>
            <div className="text-slate-100 font-medium mt-0.5">{fmtDateOnly(exchange.required_date)}</div>
          </div>
          {exchange.additional_message && (
            <div>
              <div className="text-[11px] text-slate-400">Request message</div>
              <div className="text-slate-100 font-medium mt-0.5 whitespace-pre-wrap">{exchange.additional_message}</div>
            </div>
          )}
          <div>
            <div className="text-[11px] text-slate-400">Instructions to lab instructor</div>
            <div className="text-slate-100 font-medium mt-0.5">
              {exchange.hod_instructions || 'None yet'}
            </div>
          </div>
          <div>
            <div className="text-[11px] text-slate-400">Principal approval</div>
            <div className="text-slate-100 font-medium mt-0.5">{principalLabel}</div>
          </div>
        </div>
      </div>
    </div>
  );
};
