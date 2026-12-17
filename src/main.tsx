import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import { QueryClientProvider, useQuery } from "@tanstack/react-query";
import {
  LayoutDashboard,
  CalendarDays,
  FilePenLine,
  Clock3,
  CheckCheck,
  Link2,
  ChartNoAxesCombined,
  Workflow,
  CodeXml,
  Settings2,
  Plus,
  Menu,
  X,
  ChevronsUpDown,
  PanelLeft,
  ChevronRight,
  LogOut,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import { Auth, Theme, isLegal, Legal } from "./Auth";
import {
  api,
  query,
  action,
  me,
  useList,
  identify,
  nav,
  useRoute,
  canEdit,
  type Me,
  type Post,
  type Account,
} from "./lib";
import {
  Brand,
  Button,
  Icon,
  Avatar,
  Toaster,
  Loading,
  Modal,
} from "./components/ui";
import { Editor } from "./Editor";
import {
  Accounts,
  Automations,
  Integrations,
  Settings,
  NewSpace,
} from "./Settings";
import {
  Calendar,
  Dashboard,
  PostList,
  Stats,
  drafts,
  upcoming,
} from "./Content";
const items = [
  ["dashboard", "Dashboard", LayoutDashboard],
  ["calendar", "Calendar", CalendarDays],
  ["drafts", "Drafturi", FilePenLine],
  ["scheduled", "Programate", Clock3],
  ["published", "Publicate", CheckCheck],
  ["accounts", "Conturi conectate", Link2],
  ["stats", "Statistici", ChartNoAxesCombined],
  ["automation", "Automatizări", Workflow],
  ["api", "API & Integrări", CodeXml],
  ["settings", "Setări", Settings2],
] as const;
function App() {
  const [path, id] = useRoute();
  const auth = useQuery({
    queryKey: ["/me"],
    queryFn: () => api<Me>("/me"),
    enabled: !isLegal(path),
  });
  if (isLegal(path)) return <Legal page={path} />;
  if (auth.isPending) return <Loading />;
  if (auth.isError)
    return (auth.error as any).status === 401 ? <Auth /> : <Problem />;
  identify(auth.data);
  return <Workspace page={path || "dashboard"} id={id} />;
}
function Problem() {
  return (
    <div className="empty">
      <p>Nu am putut încărca datele.</p>
      <Button onClick={() => location.reload()}>Reîncearcă</Button>
    </div>
  );
}
function Workspace({ page, id }: { page: string; id?: string }) {
  const [menu, toggle] = useState(false),
    [spaces, open] = useState(false),
    [newSpace, add] = useState(false);
  const workspace = me.workspaces.find((w) => w.id === me.workspace)!;
  const a = useList<Account[]>("/v1/accounts");
  const p = useList<Post[]>(
    "/v1/posts",
    true,
    page === "editor" ? undefined : 8000,
  );
  const posts = p.data || [],
    accounts = a.data || [];
  const title =
    items.find((i) => i[0] === page)?.[1] ||
    (page === "all"
      ? "Toate postările"
      : page === "editor"
        ? "Editor"
        : "Dashboard");
  const post = posts.find((p) => p.id === id);
  function view() {
    if (p.isPending || a.isPending) return <Loading />;
    if (p.isError || a.isError) return <Problem />;
    switch (page) {
      case "editor":
        return id && !post ? (
          <p>Postarea nu este disponibilă.</p>
        ) : (
          <Editor key={id || "new"} post={post} accounts={accounts} />
        );
      case "accounts":
        return <Accounts accounts={accounts} />;
      case "calendar":
        return <Calendar posts={posts} />;
      case "stats":
        return <Stats posts={posts} accounts={accounts} />;
      case "api":
        return <Integrations />;
      case "settings":
        return <Settings />;
      case "automation":
        return <Automations />;
      case "drafts":
      case "scheduled":
      case "published":
      case "all":
        return (
          <PostList
            key={page}
            posts={posts}
            accounts={accounts}
            page={page}
            title={title}
          />
        );
      default:
        return <Dashboard posts={posts} accounts={accounts} />;
    }
  }
  return (
    <div className={"shell " + (menu ? "expanded" : "")}>
      {menu && (
        <button
          className="shade"
          aria-label="Închide meniul"
          onClick={() => toggle(false)}
        />
      )}
      <aside>
        <div className="row between">
          <Brand />
          <Icon
            title="Închide meniul"
            className="hamburger"
            onClick={() => toggle(false)}
          >
            <X />
          </Icon>
        </div>
        <button className="space row" onClick={() => open(true)}>
          <span className="ws-logo">{workspace.name[0].toUpperCase()}</span>
          <strong className="truncate">{workspace.name}</strong>
          <ChevronsUpDown className="ml-auto" />
        </button>
        {canEdit() && (
          <Button
            onClick={() => {
              toggle(false);
              nav("editor");
            }}
          >
            <Plus />
            Creează postare
          </Button>
        )}
        <nav>
          {items.map(([key, label, Sym], i) => {
            const count =
              key === "drafts"
                ? posts.filter(drafts).length
                : key === "scheduled"
                  ? posts.filter(upcoming).length
                  : 0;
            return (
              <React.Fragment key={key}>
                {(i === 5 || i === 9) && <hr />}
                <a
                  className={"row " + (key === page ? "active" : "")}
                  href={"#/" + key}
                  onClick={() => toggle(false)}
                >
                  <Sym />
                  {label}
                  {!!count && <small className="ml-auto">{count}</small>}
                </a>
              </React.Fragment>
            );
          })}
        </nav>
        <div className="profile row">
          <a
            href="#/settings"
            className="row min-w-0 grow"
            onClick={() => toggle(false)}
          >
            <Avatar name={me.name} />
            <div className="min-w-0">
              <strong className="block truncate">{me.name}</strong>
              <small>{me.role}</small>
            </div>
          </a>
          <Icon
            title="Ieși din cont"
            onClick={() =>
              action(async () => {
                await api("/auth/logout", "POST");
                location.href = "/";
                location.reload();
              })
            }
          >
            <LogOut />
          </Icon>
        </div>
      </aside>
      <main className="work">
        <div className="toolbar row between">
          <div className="row min-w-0">
            <Icon
              className="hamburger"
              title="Meniu"
              onClick={() => toggle(true)}
            >
              <Menu />
            </Icon>
            <PanelLeft className="wide" />
            <span className="truncate">{workspace.name}</span>
            <ChevronRight size={14} />
            <b>{title}</b>
          </div>
          <Theme />
        </div>
        <div className="page">{view()}</div>
      </main>
      {spaces && (
        <Modal title="Spații de lucru" close={() => open(false)}>
          {me.workspaces.map((w) => (
            <Button
              variant="outline"
              className="justify-between"
              key={w.id}
              disabled={w.id === me.workspace}
              onClick={() =>
                action(async () => {
                  await api("/workspaces/" + w.id + "/switch", "POST");
                  history.replaceState(null, "", "/#/dashboard");
                  location.reload();
                })
              }
            >
              {w.name}
              <small>{w.role}</small>
            </Button>
          ))}
          <Button
            onClick={() => {
              open(false);
              add(true);
            }}
          >
            <Plus />
            Spațiu nou
          </Button>
        </Modal>
      )}
      {newSpace && <NewSpace close={() => add(false)} />}
    </div>
  );
}
if (localStorage.theme === "dark")
  document.documentElement.classList.add("dark");
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={query}>
    <Toaster />
    <App />
  </QueryClientProvider>,
);
