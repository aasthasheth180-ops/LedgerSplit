import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { useGroups } from "../hooks/useGroups";

type Event = { id: number; operation: string; entity_kind: string; entity_id: number; occurred_at: string };
type Finding = { code: string; entity_kind: string; entity_id: number; resolved_at: string | null };
type Summary = { report: { checked_at: string } | null; findings: Finding[] };
const pageSize = 25;

function Report({ groupId }: { groupId: number }) {
  const { request } = useApi();
  const [cursors, setCursors] = useState([0]);
  const cursor = cursors[cursors.length - 1];
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<{ events: Event[]; summary: Summary; cursor: number; revision: number }>();
  const [failure, setFailure] = useState<{ message: string; cursor: number; revision: number }>();

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    const path = `/groups/${groupId}`;
    Promise.all([
      request<Event[]>(`${path}/financial-audit?limit=${pageSize}&after_id=${cursor}`, options),
      request<Summary>(`${path}/financial-reconciliation?limit=100`, options),
    ]).then(([events, summary]) => {
      if (!options.signal.aborted) setResult({ events, summary, cursor, revision });
    }).catch((error: unknown) => {
      if (!options.signal.aborted) {
        setFailure({ message: error instanceof Error ? error.message : "Unable to load financial history.", cursor, revision });
      }
    });
    return () => controller.abort();
  }, [cursor, groupId, request, revision]);

  if (failure?.cursor === cursor && failure.revision === revision) {
    return <section>
      <p role="alert">{failure.message}</p>
      <button type="button" className="underline" onClick={() => setRevision((value) => value + 1)}>Retry</button>
    </section>;
  }
  if (result?.cursor !== cursor || result.revision !== revision) return <p role="status">Loading financial history</p>;
  const { events, summary } = result;
  return (
    <>
      <section aria-labelledby="reconciliation" className="rounded-xl border border-current p-4">
        <h2 id="reconciliation" className="font-semibold">Reconciliation</h2>
        <p>{summary.report ? `Last checked ${new Date(summary.report.checked_at).toLocaleString()}` : "Reconciliation has not run for this group."}</p>
        {summary.report && summary.findings.length === 0 && <p>No findings recorded.</p>}
        <ul>{summary.findings.map((item) => (
          <li key={`${item.code}:${item.entity_kind}:${item.entity_id}`}>
            {item.code.replaceAll("_", " ")} · {item.entity_kind} {item.entity_id} · {item.resolved_at ? "Resolved" : "Open"}
          </li>
        ))}</ul>
        {summary.findings.length === 100 && <p>Showing the first 100 findings.</p>}
      </section>
      <section aria-labelledby="history">
        <h2 id="history" className="font-semibold">Audit history</h2>
        {events.length === 0 && <p>No audit entries on this page.</p>}
        <ol className="divide-y">{events.map((event) => <li key={event.id} className="py-3">
          <p>{event.operation.replaceAll("_", " ")} · {event.entity_kind} {event.entity_id}</p>
          <time dateTime={event.occurred_at}>{new Date(event.occurred_at).toLocaleString()}</time>
        </li>)}</ol>
        <div className="flex flex-wrap gap-4">
          {cursors.length > 1 && <button type="button" className="underline" onClick={() => setCursors(cursors.slice(0, -1))}>Previous page</button>}
          {events.length === pageSize && <button type="button" className="underline" onClick={() => setCursors([...cursors, events[events.length - 1].id])}>Next page</button>}
        </div>
      </section>
    </>
  );
}

export default function FinancialAuditPage() {
  const { groups, currentUserId, error, isLoading, reload } = useGroups();
  const [selected, select] = useState("");
  const owned = groups.filter((group) =>
    group.members.some((member) => member.user_id === currentUserId && member.role === "owner"),
  );
  const group = owned.find((candidate) => String(candidate.id) === selected);
  return (
    <main className="mx-auto max-w-4xl space-y-5 px-4 py-8">
      <Link className="underline" to="/groups">Back to groups</Link>
      <h1 className="text-2xl font-bold">Financial history</h1>
      {isLoading ? <p role="status">Loading groups</p> : error ? <div>
        <p role="alert">{error}</p><button type="button" className="underline" onClick={reload}>Retry</button>
      </div> : owned.length ? (
        <label className="block space-y-1">
          <span>Group</span>
          <select className="block w-full rounded-lg border bg-transparent px-3 py-2" value={group ? selected : ""} onChange={(event) => select(event.target.value)}>
            <option value="">Select a group</option>
            {owned.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>
      ) : <p>Financial history is available for groups you own.</p>}
      {group && <Report key={group.id} groupId={group.id} />}
    </main>
  );
}
