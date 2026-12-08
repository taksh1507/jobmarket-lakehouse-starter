import { Component, type ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { ArrowUp, ArrowDown, Download, ArrowUpDown } from "lucide-react";
import { useState } from "react";
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  flexRender,
  type ColumnDef,
  type SortingState,
} from "@tanstack/react-table";
import { csv, download, pct } from "../utils/format";
export function Badge({
  children,
  tone = "green",
}: {
  children: ReactNode;
  tone?: string;
}) {
  return <span className={`badge ${tone}`}>{children}</span>;
}
export function Panel({
  title,
  subtitle,
  icon: Icon,
  action,
  children,
  className = "",
}: {
  title: string;
  subtitle?: string;
  icon: LucideIcon;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-heading">
        <Icon className="panel-icon" size={25} strokeWidth={1.8} />
        <div>
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {action && <div className="panel-action">{action}</div>}
      </div>
      {children}
    </section>
  );
}
export function Empty({
  children = "No data is available for this selection.",
}: {
  children?: ReactNode;
}) {
  return <div className="empty">{children}</div>;
}
export function Delta({
  value,
  suffix = "vs. previous 7 days",
}: {
  value: number | null;
  suffix?: string;
}) {
  return value === null ? (
    <span className="muted">Prior period unavailable</span>
  ) : (
    <span className={`delta ${value < 0 ? "negative" : ""}`}>
      {value < 0 ? <ArrowDown size={12} /> : <ArrowUp size={12} />}{" "}
      {value > 0 ? "+" : ""}
      {pct(value)} <span>{suffix}</span>
    </span>
  );
}
export function Status({ status }: { status: string }) {
  const good = ["HEALTHY", "FRESH", "PASS", "READY", "OPERATIONAL"].includes(
    status.toUpperCase(),
  );
  const bad = ["CRITICAL", "FAILED", "STALE", "FAIL"].includes(
    status.toUpperCase(),
  );
  return (
    <Badge tone={good ? "green" : bad ? "red" : "amber"}>
      <span className="status-dot" />
      {status.toLowerCase().replaceAll("_", " ")}
    </Badge>
  );
}
export function DataTable<T extends object>({
  rows,
  columns,
  name = "data",
  pageSize = 10,
}: {
  rows: T[];
  columns: ColumnDef<T, unknown>[];
  name?: string;
  pageSize?: number;
}) {
  const [sorting, setSorting] = useState<SortingState>([]);
  const [page, setPage] = useState(0);
  const table = useReactTable({
    data: rows,
    columns,
    state: { sorting },
    onSortingChange: (updater) => {
      setSorting(updater);
      setPage(0);
    },
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });
  const sorted = table.getRowModel().rows;
  const pages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const current = Math.min(page, pages - 1);
  return (
    <>
      <div className="table-tools">
        <span>{rows.length} records</span>
        <button
          onClick={() =>
            download(
              `${name}.csv`,
              csv(sorted.map((r) => r.original) as Record<string, unknown>[]),
            )
          }
        >
          <Download size={14} />
          Export CSV
        </button>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            {table.getHeaderGroups().map((g) => (
              <tr key={g.id}>
                {g.headers.map((h) => (
                  <th
                    key={h.id}
                    aria-sort={
                      h.column.getIsSorted() === "asc"
                        ? "ascending"
                        : h.column.getIsSorted() === "desc"
                          ? "descending"
                          : "none"
                    }
                  >
                    <button onClick={h.column.getToggleSortingHandler()}>
                      {flexRender(h.column.columnDef.header, h.getContext())}
                      <ArrowUpDown size={11} />
                    </button>
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {sorted
              .slice(current * pageSize, (current + 1) * pageSize)
              .map((row) => (
                <tr key={row.id}>
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id}>
                      {flexRender(
                        cell.column.columnDef.cell,
                        cell.getContext(),
                      )}
                    </td>
                  ))}
                </tr>
              ))}
          </tbody>
        </table>
        {!rows.length && <Empty />}
      </div>
      {pages > 1 && (
        <div className="pagination">
          <button disabled={!current} onClick={() => setPage(current - 1)}>
            Previous
          </button>
          <span>
            {current + 1} / {pages}
          </span>
          <button
            disabled={current + 1 >= pages}
            onClick={() => setPage(current + 1)}
          >
            Next
          </button>
        </div>
      )}
    </>
  );
}
export class ErrorBoundary extends Component<
  { children: ReactNode },
  { error: boolean }
> {
  state = { error: false };
  static getDerivedStateFromError() {
    return { error: true };
  }
  render() {
    return this.state.error ? (
      <main className="error-page">
        <h1>Unable to display this view</h1>
        <p>Please reload the dashboard to recover.</p>
        <button onClick={() => location.reload()}>Reload</button>
      </main>
    ) : (
      this.props.children
    );
  }
}
