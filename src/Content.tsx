import { Ideas } from "./Ideas";
import { useState } from "react";
import {
  Plus,
  CalendarDays,
  Copy,
  Clock3,
  FilePenLine,
  Trash2,
  CheckCheck,
  Search,
  CalendarX,
  ChevronLeft,
  ChevronRight,
  ArrowUpRight,
  History as HistoryIcon,
  Sparkles,
  Inbox,
} from "lucide-react";
import { Button, Badge, Modal, Icon, In, Ig } from "./components/ui";
import {
  action,
  api,
  me,
  wk,
  date,
  local,
  nav,
  utc,
  canEdit,
  editable,
  type Account,
  type Post,
} from "./lib";
import { History, Generate } from "./Editor";
import { Landscape } from "./Landscape";
export type Data = { posts: Post[]; accounts: Account[] };
export function Title({
  text,
  children,
}: {
  text: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="row between page-title wrap">
      <h1>{text}</h1>
      <div className="row wrap">{children}</div>
    </div>
  );
}
export function Create() {
  return canEdit() ? (
    <Button onClick={() => nav("editor")}>
      <Plus />
      Creează postare
    </Button>
  ) : null;
}
export function Empty({
  text,
  children,
}: {
  text: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="empty">
      <Inbox />
      <p>{text}</p>
      {children}
    </div>
  );
}
export const drafts = (p: Post) => ["DRAFT", "CANCELLED"].includes(p.status);
export const upcoming = (p: Post) => !drafts(p) && p.status !== "PUBLISHED";
export const ready = (p: Post) => p.status === "SCHEDULED";
const themes = [
  ["Drafturi", FilePenLine, "drafts", drafts],
  ["Programate", Clock3, "scheduled", ready],
  ["Publicate", CheckCheck, "published", (p: Post) => p.status === "PUBLISHED"],
] as const;
function Summary({ posts }: { posts: Post[] }) {
  return (
    <div className="summary">
      {themes.map(([label, Sym, url, filter]) => (
        <button key={url} className="card row" onClick={() => nav(url)}>
          <span className={"tile " + url}>
            <Sym />
          </span>
          <div>
            <small>{label}</small>
            <strong>{posts.filter(filter).length}</strong>
          </div>
          <ArrowUpRight className="ml-auto muted" />
        </button>
      ))}
    </div>
  );
}
function Rows({ posts, accounts }: Data) {
  const [selected, select] = useState<Post>(),
    [mode, open] = useState("");
  function ask(p: Post, mode: string) {
    select(p);
    open(mode);
  }
  async function confirm() {
    if (!selected) return;
    const p = selected;
    const ok = await action(
      () =>
        mode === "delete"
          ? api("/v1/posts/" + p.id + "?revision=" + p.revision, "DELETE")
          : api("/v1/posts/" + p.id + "/cancel", "POST", {
              revision: p.revision,
            }),
      mode === "delete"
        ? "Draft șters"
        : "Programare anulată. Postarea este în Drafturi.",
    );
    if (ok) open("");
  }
  return (
    <>
      {posts.map((p) => (
        <article key={p.id} className="postrow row wrap">
          <button
            className="row postlink"
            onClick={() => nav("editor/" + p.id)}
          >
            {p.platform === "instagram" ? <Ig /> : <In />}
            <div className="min-w-0">
              <b>{p.body.trim() || p.media[0]?.name || "Draft fără text"}</b>
              <small>
                {accounts.find((a) => a.id === p.account)?.name || "Fără cont"}{" "}
                · {date(p.published || p.scheduled || p.updated)}
                {p.generated ? " · AI" : ""}
              </small>
            </div>
          </button>
          <Badge post={p} />
          <div className="row tight">
            <Icon title="Istoric" onClick={() => ask(p, "history")}>
              <HistoryIcon />
            </Icon>
            {canEdit() && (
              <>
                <Icon
                  title="Duplică"
                  onClick={() =>
                    action(async () => {
                      const copy = await api(
                        "/v1/posts/" + p.id + "/duplicate",
                        "POST",
                      );
                      nav("editor/" + copy.id);
                    }, "Copie salvată în Drafturi")
                  }
                >
                  <Copy />
                </Icon>
                {ready(p) ? (
                  <Icon
                    title="Anulează programarea"
                    onClick={() => ask(p, "cancel")}
                  >
                    <CalendarX />
                  </Icon>
                ) : editable(p) ? (
                  <Icon title="Șterge" onClick={() => ask(p, "delete")}>
                    <Trash2 />
                  </Icon>
                ) : null}
              </>
            )}
            {p.url && (
              <a
                href={p.url}
                target="_blank"
                rel="noreferrer"
                aria-label={
                  p.platform === "instagram"
                    ? "Vezi pe Instagram"
                    : "Vezi pe LinkedIn"
                }
              >
                <ArrowUpRight />
              </a>
            )}
          </div>
          {p.error && <p className="error w-full">{p.error}</p>}
        </article>
      ))}
      {selected && mode === "history" && (
        <History id={selected.id} close={() => open("")} />
      )}
      {selected && ["delete", "cancel"].includes(mode) && (
        <Modal
          title={
            mode === "delete"
              ? "Ștergi definitiv draftul?"
              : "Anulezi programarea?"
          }
          close={() => open("")}
        >
          <p>{selected.body.slice(0, 200)}</p>
          <Button variant="destructive" onClick={confirm}>
            {mode === "delete" ? "Șterge draftul" : "Anulează programarea"}
          </Button>
        </Modal>
      )}
    </>
  );
}
export function Dashboard({ posts, accounts }: Data) {
  const [ai, open] = useState(false);
  const next = posts
    .filter(ready)
    .sort((a, b) => a.scheduled.localeCompare(b.scheduled))
    .slice(0, 4);
  const name = me.name.split(" ")[0];
  return (
    <>
      <Title text="Dashboard">
        <span className="muted row capitalize">
          <CalendarDays />
          {date(Date.now(), { weekday: "long", day: "numeric", month: "long" })}
        </span>
      </Title>
      <div className="welcome card">
        <div className="banner-art">
          <Landscape banner />
        </div>
        <div className="relative stack">
          <h2>Bună, {name}!</h2>
          <p>
            {next.length
              ? "Următoarea postare este programată pe " +
                date(next[0].scheduled) +
                "."
              : "Ce vrei să împărtășești astăzi?"}
          </p>
          <div className="row wrap">
            <Create />
            {canEdit() && (
              <Button variant="outline" onClick={() => open(true)}>
                <Sparkles />
                Generează cu AI
              </Button>
            )}
          </div>
        </div>
      </div>
      <Summary posts={posts} />
      {!accounts.some((a) => a.active) && (
        <div className="card row wrap padded mb-5">
          <In />
          <Ig />
          <div className="grow">
            <h3>Conectează un cont social</h3>
            <small>Publică și programează pe LinkedIn sau Instagram.</small>
          </div>
          <Button variant="outline" onClick={() => nav("accounts")}>
            Conturi conectate
            <ChevronRight />
          </Button>
        </div>
      )}
      <div className="card mb-5">
        <div className="row padded between">
          <h3>Activitate recentă</h3>
          <a href="#/all" className="link">
            Toate postările
          </a>
        </div>
        {posts.length ? (
          <Rows posts={posts.slice(0, 5)} accounts={accounts} />
        ) : (
          <Empty text="Aici vei găsi postările tale.">
            {canEdit() && (
              <a className="link" href="#/editor">
                Scrie primul draft
              </a>
            )}
          </Empty>
        )}
      </div>
      <div className="card">
        <div className="row padded between">
          <h3>Urmează în calendar</h3>
          <a className="link" href="#/calendar">
            Deschide calendarul
          </a>
        </div>
        {next.length ? (
          <Rows posts={next} accounts={accounts} />
        ) : (
          <p className="muted padded">Nu ai postări programate.</p>
        )}
      </div>
      {ai && <Generate close={() => open(false)} />}
    </>
  );
}
export function PostList({
  posts,
  accounts,
  page,
  title,
}: Data & { page: string; title: string }) {
  const [term, set] = useState(""),
    [ai, open] = useState(false);
  const list = posts
    .filter(
      (p) =>
        page === "all" ||
        (page === "drafts" && drafts(p)) ||
        (page === "scheduled" && upcoming(p)) ||
        (page === "published" && p.status === "PUBLISHED"),
    )
    .filter((p) => p.body.toLowerCase().includes(term.toLowerCase()));
  if (page === "scheduled")
    list.sort((a, b) => (a.scheduled || "").localeCompare(b.scheduled || ""));
  return (
    <>
      <Title text={title}>
        {page === "drafts" && canEdit() && <Ideas posts={posts} />}
        {canEdit() && (
          <Button variant="outline" onClick={() => open(true)}>
            <Sparkles />
            Generează cu AI
          </Button>
        )}
        <Create />
      </Title>
      <div className="card">
        <div className="padded row between">
          <div className="field search">
            <Search />
            <input
              placeholder="Caută în postări…"
              value={term}
              onChange={(e) => set(e.target.value)}
            />
          </div>
          <span className="muted">
            {list.length} {list.length === 1 ? "postare" : "postări"}
          </span>
        </div>
        {list.length ? (
          <Rows posts={list} accounts={accounts} />
        ) : (
          <Empty
            text={term ? "Niciun rezultat." : "Nu ai postări în această listă."}
          />
        )}
      </div>
      {ai && <Generate close={() => open(false)} />}
    </>
  );
}
const day = 86400000;
export function Calendar({ posts }: { posts: Post[] }) {
  const today = local(Date.now()).slice(0, 10);
  const base = Date.parse(today + "T12:00Z");
  const [anchor, set] = useState(base),
    [week, toggle] = useState(false),
    [pending, move] = useState<{ p: Post; t: string }>();
  const at = new Date(anchor),
    first = week
      ? anchor
      : Date.UTC(at.getUTCFullYear(), at.getUTCMonth(), 1, 12);
  const start = first - ((new Date(first).getUTCDay() + 6) % 7) * day;
  function step(v: number) {
    set(
      week
        ? anchor + v * 7 * day
        : Date.UTC(at.getUTCFullYear(), at.getUTCMonth() + v, 1, 12),
    );
  }
  const cells = Array.from({ length: week ? 7 : 42 }, (_, i) =>
    new Date(start + i * day).toISOString().slice(0, 10),
  );
  return (
    <>
      <Title text="Calendar">
        <Create />
      </Title>
      <div className="row between wrap mb-4">
        <div className="row">
          <Icon title="Anterior" onClick={() => step(-1)}>
            <ChevronLeft />
          </Icon>
          <h3 className="capitalize">
            {week
              ? date(start, { day: "numeric", month: "short" }) +
                " – " +
                date(start + 6 * day, {
                  day: "numeric",
                  month: "short",
                  year: "numeric",
                })
              : date(anchor, { month: "long", year: "numeric" })}
          </h3>
          <Icon title="Următor" onClick={() => step(1)}>
            <ChevronRight />
          </Icon>
          <Button variant="outline" size="sm" onClick={() => set(base)}>
            Azi
          </Button>
        </div>
        <div className="tabs">
          <button
            className={!week ? "chosen" : ""}
            onClick={() => toggle(false)}
          >
            Lună
          </button>
          <button className={week ? "chosen" : ""} onClick={() => toggle(true)}>
            Săptămână
          </button>
        </div>
      </div>
      <div className="card overflow-auto">
        <div className={"calendar " + (week ? "week" : "")}>
          {wk.map((d) => (
            <b key={d}>{d}</b>
          ))}
          {cells.map((d) => (
            <div
              key={d}
              className={
                "day " +
                (!week && Number(d.slice(5, 7)) !== at.getUTCMonth() + 1
                  ? "other"
                  : "")
              }
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const p = posts.find(
                  (p) =>
                    p.id === e.dataTransfer.getData("text/plain") && ready(p),
                );
                if (p && canEdit())
                  move({ p, t: d + local(p.scheduled).slice(10) });
              }}
            >
              <span className={today === d ? "today" : ""}>
                {Number(d.slice(-2))}
              </span>
              {posts
                .filter(
                  (p) =>
                    (ready(p) || p.status === "PUBLISHED") &&
                    local(p.published || p.scheduled).startsWith(d),
                )
                .map((p) => (
                  <button
                    onClick={() => nav("editor/" + p.id)}
                    key={p.id}
                    draggable={ready(p) && canEdit()}
                    onDragStart={(e) =>
                      e.dataTransfer.setData("text/plain", p.id)
                    }
                    className={p.status}
                    title={
                      (p.platform === "instagram"
                        ? "Instagram · "
                        : "LinkedIn · ") + p.body
                    }
                  >
                    {local(p.published || p.scheduled).slice(-5)}{" "}
                    {p.platform === "instagram" ? "IG · " : ""}
                    {p.body || "Media"}
                  </button>
                ))}
            </div>
          ))}
        </div>
      </div>
      <small className="block mt-4">
        {me.timezone} · Mută o programare pe altă zi sau deschide postarea
        pentru a schimba ora.
      </small>
      {pending && (
        <Modal title="Reprogramezi postarea?" close={() => move(undefined)}>
          <p>
            {pending.t.replace("T", " ")} · {me.timezone}
          </p>
          <Button
            onClick={() =>
              action(async () => {
                await api("/v1/posts/" + pending.p.id + "/schedule", "POST", {
                  revision: pending.p.revision,
                  when: utc(pending.t),
                });
                move(undefined);
              }, "Postare reprogramată")
            }
          >
            Confirmă mutarea
          </Button>
        </Modal>
      )}
    </>
  );
}
export function Stats({ posts, accounts }: Data) {
  const end = Date.parse(local(Date.now()).slice(0, 10) + "T12:00Z");
  const weeks = Array.from({ length: 7 }, (_, i) => {
    const t = end - (6 - i) * day;
    return {
      label: date(t, { weekday: "short", day: "numeric" }),
      value: posts.filter(
        (p) =>
          p.published &&
          local(p.published).slice(0, 10) === local(t).slice(0, 10),
      ).length,
    };
  });
  const max = Math.max(1, ...weeks.map((w) => w.value));
  return (
    <>
      <Title text="Statistici" />
      <Summary posts={posts} />
      <div className="card padded stack">
        <h3>Publicări confirmate în ultimele 7 zile</h3>
        <div className="chart">
          {weeks.map((w) => (
            <div key={w.label}>
              <b>{w.value}</b>
              <span style={{ height: (w.value / max) * 130 + 2 }} />
              <small>{w.label}</small>
            </div>
          ))}
        </div>
        <small>
          Date din acest spațiu · {accounts.filter((a) => a.active).length}{" "}
          conturi active · {posts.filter((p) => p.generated).length} texte
          generate cu AI
        </small>
      </div>
    </>
  );
}
