import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowDownUp, History, ReceiptText, ShieldCheck, Users, Wallet } from "lucide-react";
import { useApi } from "../hooks/useApi";
import { useGroups } from "../hooks/useGroups";
import FinancialWorkspace, { actionClass, cardClass, fieldClass, mutedClass, WorkspaceSkeleton } from "../components/layout/FinancialWorkspace";

type Snapshot = { amount?: string; description?: string; status?: string };
type Entry = {
  id: number; operation: string; entity_kind: string; entity_id: number; occurred_at: string;
  before?: Snapshot | null; after?: Snapshot | null;
};
type Finding = { code: string; entity_kind: string; entity_id: number; resolved_at: string | null };
type Summary = { report: { checked_at: string } | null; findings: Finding[] };
type Load = { key: string } & ({ events: Entry[]; summary: Summary } | { error: string });
const pageSize = 25;
const readable = (value: string) => value.replace(/[._]/g, " ");

function Report({ groupId, currency, members, owner }: { groupId: number; currency: string; owner: boolean; members: { user_id: number; full_name?: string | null }[] }) {
  const { request } = useApi();
  const [cursors, setCursors] = useState([0]);
  const cursor = cursors[cursors.length - 1];
  const [revision, setRevision] = useState(0);
  const [filter, setFilter] = useState("");
  const [loaded, setLoaded] = useState<Load>();
  const key = cursor + ":" + revision;

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    const path = "/groups/" + groupId;
    const timer = window.setTimeout(() => {
      controller.abort();
      setLoaded({ key, error: "Financial history took too long to load." });
    }, 20_000);
    Promise.all([
      request<Entry[]>(path + (owner ? "/financial-audit?newest_first=true&" : "/financial-activity?") + "limit=" + (pageSize + 1) + (cursor ? "&before_id=" + cursor : ""), options),
      owner ? request<Summary>(path + "/financial-reconciliation?limit=100", options) : Promise.resolve({ report: null, findings: [] }),
    ]).then(([events, summary]) => {
      if (!options.signal.aborted) setLoaded({ key, events, summary });
    }).catch((error: unknown) => {
      if (!options.signal.aborted) setLoaded({ key, error: error instanceof Error ? error.message : "Unable to load financial history." });
    }).finally(() => window.clearTimeout(timer));
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [cursor, groupId, key, request, owner]);

  useEffect(() => {
    function refresh() {
      setCursors([0]);
      setRevision(value => value + 1);
    }
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, []);

  if (loaded?.key !== key) return <WorkspaceSkeleton label="Loading financial history" />;
  if ("error" in loaded) return <section className={cardClass + " space-y-3"}>
    <p role="alert">{loaded.error}</p>
    <button type="button" className={actionClass} onClick={() => setRevision(value => value + 1)}>Retry</button>
  </section>;
  const { summary } = loaded;
  const events = loaded.events.slice(0, pageSize);
  const eventTypes = [...new Set(events.map(event => event.entity_kind))].sort();
  const visible = events.filter(event => !filter || event.entity_kind === filter);
  const openFindings = summary.findings.filter(item => !item.resolved_at).length;
  return (
    <>
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
      {[
        ["Events on this page", events.length],
        ["Event types on this page", eventTypes.length],
        ...(owner ? [["Open findings shown", summary.report ? openFindings : "Not checked"]] : []),
      ].map(([label, value], index) => <div key={label} className={cardClass + (index === 2 ? " col-span-2 sm:col-span-1" : "")}>
        <dt className={mutedClass}>{label}</dt>
        <dd className="mt-1 text-xl font-bold tabular-nums">{value}</dd>
      </div>)}
    </dl>
    <div className={"grid items-start gap-5 " + (owner ? "xl:grid-cols-[minmax(0,1.8fr)_minmax(0,1fr)]" : "")}>
      <section aria-labelledby="history" className={cardClass + " space-y-4"}>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div><h2 id="history" className="text-lg font-bold">{owner ? "Audit history" : "Member activity"}</h2>
            <p className={mutedClass}>Recorded changes to this group's ledger, newest first.</p>
            <button type="button" className="text-sm font-semibold underline" onClick={() => { setCursors([0]); setRevision(value => value + 1); }}>Refresh history</button></div>
          {events.length > 0 && <label className="w-full text-sm font-semibold sm:w-48">
            Event type
            <select className={"mt-1 " + fieldClass} value={filter} onChange={event => setFilter(event.target.value)}>
              <option value="">All types on this page</option>
              {eventTypes.map(kind => <option key={kind} value={kind}>{readable(kind)}</option>)}
            </select>
          </label>}
        </div>
        {visible.length === 0 && <p className={"rounded-xl bg-[#f7f9f6] p-5 dark:bg-[#232b25] " + mutedClass}>
          {events.length ? "No entries match this filter." : "No audit entries on this page."}
        </p>}
        <ol className="relative before:absolute before:inset-y-7 before:left-[17px] before:w-px before:bg-[#dce7db] dark:before:bg-[#35483b]">{visible.map(event => {
          const snapshot = event.after ?? event.before;
          const opening = event.operation === "opening_state";
          const member = event.entity_kind === "member" || event.operation === "group.member_added"
            ? members.find(entry => entry.user_id === event.entity_id)?.full_name : null;
          const Icon = event.entity_kind === "expense" ? ReceiptText : event.entity_kind === "member" ? Users : event.entity_kind.startsWith("payment") ? Wallet : ArrowDownUp;
          return <li key={event.id} className="relative flex items-start gap-3 py-2">
            <span className="mt-2 grid size-9 shrink-0 place-items-center rounded-xl bg-[#e3efe5] text-[#325f3f] dark:bg-[#304236] dark:text-[#a4d5af]"><Icon size={16} aria-hidden="true" /></span>
            <div className="flex min-w-0 flex-1 flex-wrap items-start justify-between gap-x-3 gap-y-2 rounded-xl border border-[#e2e8df] bg-[#f7f9f6] p-3 dark:border-[#35483b] dark:bg-[#232b25]">
            <div className="min-w-0 flex-1 basis-40">
              <p className="break-words font-semibold first-letter:uppercase">{opening ? "Opening ledger snapshot" : readable(event.operation)}</p>
              {opening && <p className={mutedClass}>Recorded when audit history began.</p>}
              {snapshot?.description && <p className={"break-words " + mutedClass}>{snapshot.description}</p>}
              <p className={"mt-1 break-words " + mutedClass}>{member || (readable(event.entity_kind) + " #" + event.entity_id)} <span aria-hidden="true">/</span> <time dateTime={event.occurred_at}>{new Date(event.occurred_at).toLocaleString()}</time></p>
              {(event.before?.amount || event.before?.status || event.after?.status) && <details className="mt-2 text-sm">
                <summary className="cursor-pointer font-semibold">Event details</summary>
                <dl className={"mt-2 space-y-1 " + mutedClass}>
                  {event.before?.amount && <div><dt>Previous amount</dt><dd>{event.before.amount} {currency}</dd></div>}
                  {event.before?.status && <div><dt>Previous status</dt><dd>{readable(event.before.status)}</dd></div>}
                  {event.after?.status && <div><dt>Recorded status</dt><dd>{readable(event.after.status)}</dd></div>}
                </dl>
              </details>}
            </div>
            {typeof snapshot?.amount === "string" && <span className="break-words rounded-lg bg-white px-2 py-1 text-sm font-semibold tabular-nums dark:bg-[#304236]">{snapshot.amount} {currency}</span>}
            </div>
          </li>;
        })}</ol>
        <div className="flex flex-wrap gap-3">
          {cursors.length > 1 && <button type="button" className={actionClass} onClick={() => { setFilter(""); setCursors(cursors.slice(0, -1)); }}>Previous page</button>}
          {loaded.events.length > pageSize && <button type="button" className={actionClass} onClick={() => { setFilter(""); setCursors([...cursors, events[events.length - 1].id]); }}>Next page</button>}
        </div>
      </section>
      {owner && <section aria-labelledby="reconciliation" className={cardClass + " space-y-3 text-sm"}>
        <h2 id="reconciliation" className="flex items-center gap-2 text-lg font-bold"><ShieldCheck size={20} aria-hidden="true" /> Reconciliation</h2>
        <p className={mutedClass}>{summary.report ? "Last checked " + new Date(summary.report.checked_at).toLocaleString() : "Reconciliation has not run for this group."}</p>
        {summary.report && summary.findings.length === 0 && <p>No findings recorded.</p>}
        <ul className="space-y-2">{summary.findings.map(item => <li className="rounded-xl bg-[#f7f9f6] p-3 dark:bg-[#232b25]" key={[item.code, item.entity_kind, item.entity_id].join(":")}>
          <p className="break-words font-semibold">{readable(item.code)}</p>
          <p className={mutedClass}>{item.entity_kind} #{item.entity_id} / {item.resolved_at ? "Resolved" : "Open"}</p>
        </li>)}</ul>
        {summary.findings.length === 100 && <p>Showing the first 100 findings.</p>}
      </section>}
    </div>
    </>
  );
}

export default function FinancialAuditPage() {
  const { groups, currentUserId, error, isLoading, reload } = useGroups();
  const [selected, select] = useState("");
  const group = groups.find(candidate => String(candidate.id) === selected);
  const owner = Boolean(group?.members.some(member => member.user_id === currentUserId && member.role === "owner"));
  return (
    <FinancialWorkspace title="Financial history" description="Review group expenses and payments you participate in. Owners can also review audit and reconciliation reports." icon={<History size={23} />}>
      {isLoading ? <WorkspaceSkeleton label="Loading groups" /> : error ? <section className={cardClass + " space-y-3"}>
        <p role="alert">{error}</p><button type="button" className={actionClass} onClick={reload}>Retry</button>
      </section> : groups.length ? <section className={cardClass + " flex flex-wrap items-end justify-between gap-4"}>
        <div><h2 className="text-lg font-bold">Group history</h2><p className={mutedClass}>Choose a group to view the activity available to your role.</p></div>
        <label className="block w-full space-y-1 text-sm font-semibold sm:w-64"><span>Group</span>
        <select className={"block max-w-lg " + fieldClass} value={group ? selected : ""} onChange={event => select(event.target.value)}>
          <option value="">Select a group</option>
          {groups.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </label></section> : <section className={cardClass + " space-y-2"}>
        <p>Join or create a group to view financial history.</p>
        <Link className="text-sm font-semibold underline" to="/groups">View groups</Link>
      </section>}
      {group && !isLoading && !error && <Report key={group.id + ":" + owner} owner={owner} groupId={group.id} currency={group.currency} members={group.members} />}
      {!group && !isLoading && !error && groups.length > 0 && <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.8fr)_minmax(0,1fr)]">
        <section className={cardClass + " space-y-4"}>
          <h2 className="text-lg font-bold">Audit history</h2>
          <div className="flex items-start gap-3 rounded-xl border border-dashed border-[#dce7db] bg-[#f7f9f6] p-4 dark:border-[#35483b] dark:bg-[#232b25]">
            <History size={20} className="mt-0.5 shrink-0 text-[#4a7856] dark:text-[#a4d5af]" aria-hidden="true" />
            <div><p className="font-semibold">Select a group to view activity</p><p className={"mt-1 " + mutedClass}>Review expense changes, payment confirmations and other ledger events. Filter by event type after the entries load.</p></div>
          </div>
        </section>
        <section className={cardClass + " space-y-2"}>
          <h2 className="flex items-center gap-2 text-lg font-bold"><ShieldCheck size={20} aria-hidden="true" /> Reconciliation</h2>
          <p className={mutedClass}>A group’s report shows when the ledger was last checked and which findings are open or resolved.</p>
        </section>
      </div>}
    </FinancialWorkspace>
  );
}
